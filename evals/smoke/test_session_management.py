"""Smoke tests for slash-command session controls and multi-slot working memory."""
from __future__ import annotations

import json
import queue
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from core import sessions
from core.handler import HarnessHandler
from core.llm_client import FakeResponse
from tools import working_memory_tools


class _ScriptedClient:
    def __init__(self, content: str):
        self._content = content
        self.backend = type("Backend", (), {"history": [], "model": "scripted", "extra_sys_prompt": ""})()
        self.last_tools = ""

    def chat(self, messages, tools=None):
        self.backend.history.extend(messages)
        yield self._content
        return FakeResponse(content=self._content)


class _RuntimeStub:
    def __init__(self):
        self.task_dir = None
        self.spawned: list[tuple] = []

    def spawn_subagent(self, name, text, llm_no=0, verbose=False):
        self.spawned.append((name, text))
        # Simulate completed subagent by writing output.txt synchronously.
        task_dir = Path(tempfile.mkdtemp(prefix=f"sub_{name}_"))
        (task_dir / "output.txt").write_text("subagent_done\n", encoding="utf-8")
        return task_dir


class SessionPersistenceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._patcher = patch.object(sessions, "SESSIONS_DIR", Path(self._tmp.name))
        self._patcher.start()

    def tearDown(self):
        self._patcher.stop()
        self._tmp.cleanup()

    def test_save_and_load_roundtrip(self):
        path = sessions.save_session(
            "smoke-1",
            ["[USER] hello", "[Agent T1] greet"],
            {"key_info": "remember X", "current_file": "foo.py"},
        )
        self.assertTrue(path.exists())
        listed = sessions.list_sessions()
        self.assertEqual(listed[0]["name"], "smoke-1")
        loaded = sessions.load_session("smoke-1")
        self.assertEqual(len(loaded["history"]), 2)
        self.assertEqual(loaded["working"]["key_info"], "remember X")
        self.assertEqual(loaded["working"]["current_file"], "foo.py")

    def test_load_missing_raises(self):
        with self.assertRaises(FileNotFoundError):
            sessions.load_session("does-not-exist")

    def test_normalize_strips_unsafe_chars(self):
        path = sessions.save_session("../weird name!", [], {})
        self.assertNotIn("..", path.name)
        self.assertTrue(path.exists())

    def test_rewind(self):
        history = ["a", "b", "c", "d"]
        self.assertEqual(sessions.rewind(history, 2), ["a", "b"])
        self.assertEqual(sessions.rewind(history, 0), history)
        self.assertEqual(sessions.rewind(history, 99), [])

    def test_compact_uses_client(self):
        client = _ScriptedClient("digest about auth refactor")
        out = sessions.compact_history(client, ["t1", "t2"], hint="focus auth")
        self.assertIn("digest about auth refactor", out)
        self.assertTrue(client.backend.history)

    def test_compact_empty_history(self):
        client = _ScriptedClient("ignored")
        self.assertEqual(sessions.compact_history(client, []), "")


class MultiSlotWorkingTests(unittest.TestCase):
    def test_arbitrary_slot(self):
        handler = HarnessHandler(_RuntimeStub(), history=[])
        gen = working_memory_tools.update_checkpoint(
            handler, {"key": "current_file", "value": "core/handler.py"}
        )
        outcome = _exhaust(gen)
        self.assertEqual(handler.working["current_file"], "core/handler.py")
        self.assertIn("current_file", outcome.data["slots"])

    def test_legacy_key_info_still_works(self):
        handler = HarnessHandler(_RuntimeStub(), history=[])
        gen = working_memory_tools.update_checkpoint(
            handler, {"key_info": "remember X", "related_sop": "foo.md"}
        )
        _exhaust(gen)
        self.assertEqual(handler.working["key_info"], "remember X")
        self.assertEqual(handler.working["related_sop"], "foo.md")

    def test_delete_slot(self):
        handler = HarnessHandler(_RuntimeStub(), history=[])
        handler.working["target"] = "alice"
        gen = working_memory_tools.update_checkpoint(handler, {"key": "target", "delete": True})
        _exhaust(gen)
        self.assertNotIn("target", handler.working)

    def test_anchor_renders_all_slots(self):
        handler = HarnessHandler(_RuntimeStub(), history=[])
        handler.working["key_info"] = "core slot"
        handler.working["current_file"] = "x.py"
        handler.working["_compact_advised"] = True  # internal — should not render
        anchor = handler._anchor(skip=False)
        self.assertIn("<key_info>core slot</key_info>", anchor)
        self.assertIn("<current_file>x.py</current_file>", anchor)
        self.assertNotIn("_compact_advised", anchor)


class SubagentToolTests(unittest.TestCase):
    def test_spawn_and_wait(self):
        runtime = _RuntimeStub()
        handler = HarnessHandler(runtime, history=[])
        gen = handler.do_spawn_subagent({"task": "summarize files", "wait": True, "timeout": 5}, response=None)
        outcome = _exhaust(gen)
        self.assertEqual(outcome.data["status"], "done")
        self.assertIn("subagent_done", outcome.data["output"])
        self.assertEqual(len(runtime.spawned), 1)

    def test_spawn_no_runtime(self):
        handler = HarnessHandler(None, history=[])
        gen = handler.do_spawn_subagent({"task": "x"}, response=None)
        outcome = _exhaust(gen)
        self.assertIn("error", outcome.data)

    def test_spawn_missing_task(self):
        handler = HarnessHandler(_RuntimeStub(), history=[])
        gen = handler.do_spawn_subagent({"task": "  "}, response=None)
        outcome = _exhaust(gen)
        self.assertIn("error", outcome.data)


class SlashCommandTests(unittest.TestCase):
    """Drive runtime._handle_slash directly without starting the queue loop."""

    def setUp(self):
        from core.runtime import Runtime  # late import — Runtime constructs MCP/clients

        self._tmp = tempfile.TemporaryDirectory()
        self._patcher = patch.object(sessions, "SESSIONS_DIR", Path(self._tmp.name))
        self._patcher.start()
        self.runtime = Runtime()
        self.runtime.client = _ScriptedClient("compacted digest")
        self.q: queue.Queue = queue.Queue()

    def tearDown(self):
        self._patcher.stop()
        self._tmp.cleanup()

    def _run(self, raw: str) -> str | None:
        result = self.runtime._handle_slash(raw, self.q)
        return result

    def _drain_done(self) -> str:
        item = self.q.get_nowait()
        return item.get("done", "")

    def test_help(self):
        self.assertIsNone(self._run("/help"))
        self.assertIn("/compact", self._drain_done())

    def test_clear_history(self):
        self.runtime.history = ["a", "b"]
        self.runtime._working_carryover = {"key_info": "x"}
        self.assertIsNone(self._run("/clear"))
        self.assertEqual(self.runtime.history, [])
        self.assertEqual(self.runtime._working_carryover, {})

    def test_clear_keep_working(self):
        self.runtime.history = ["a"]
        self.runtime._working_carryover = {"key_info": "keep"}
        self.assertIsNone(self._run("/clear --keep-working"))
        self.assertEqual(self.runtime.history, [])
        self.assertEqual(self.runtime._working_carryover, {"key_info": "keep"})

    def test_rewind(self):
        self.runtime.history = ["a", "b", "c"]
        self.assertIsNone(self._run("/rewind 2"))
        self.assertEqual(self.runtime.history, ["a"])

    def test_rewind_default_one(self):
        self.runtime.history = ["a", "b"]
        self.assertIsNone(self._run("/rewind"))
        self.assertEqual(self.runtime.history, ["a"])

    def test_compact_replaces_history(self):
        self.runtime.history = ["[USER] foo", "[Agent T1] did stuff"]
        self.assertIsNone(self._run("/compact focus on auth"))
        self.assertEqual(len(self.runtime.history), 1)
        self.assertIn("compacted digest", self.runtime.history[0].lower())

    def test_compact_empty(self):
        self.runtime.history = []
        self.assertIsNone(self._run("/compact"))
        self.assertEqual(self._drain_done(), "Nothing to compact.")

    def test_save_and_resume(self):
        self.runtime.history = ["[USER] hi"]
        self.runtime._working_carryover = {"key_info": "ctx"}
        self.assertIsNone(self._run("/save mysess"))
        self._drain_done()
        self.runtime.history = []
        self.runtime._working_carryover = {}
        self.assertIsNone(self._run("/resume mysess"))
        self.assertEqual(self.runtime.history, ["[USER] hi"])
        self.assertEqual(self.runtime._working_carryover, {"key_info": "ctx"})

    def test_resume_missing(self):
        self.assertIsNone(self._run("/resume nope"))
        self.assertIn("not found", self._drain_done().lower())

    def test_sessions_listing(self):
        self.runtime.history = ["x"]
        self._run("/save listme")
        self._drain_done()
        self._run("/sessions")
        out = self._drain_done()
        self.assertIn("listme", out)

    def test_working_dump(self):
        self.runtime._working_carryover = {"key_info": "abc"}
        self._run("/working")
        out = self._drain_done()
        self.assertIn("key_info", out)

    def test_unknown_passthrough(self):
        # Non-slash queries must pass through untouched
        self.assertEqual(self._run("hello world"), "hello world")
        # Unknown slash command falls through to the agent loop
        self.assertEqual(self._run("/notacommand"), "/notacommand")


class ArtifactTrackingTests(unittest.TestCase):
    def test_tool_after_callback_collects_paths(self):
        from core.agent_loop import StepOutcome

        handler = HarnessHandler(_RuntimeStub(), history=[])
        outcome = StepOutcome(data={"status": "success", "path": "/tmp/foo.pptx"})
        handler.tool_after_callback("generate_ppt", {}, None, outcome)
        self.assertEqual(handler.artifacts, ["/tmp/foo.pptx"])

    def test_tool_after_callback_skips_read_tools(self):
        from core.agent_loop import StepOutcome

        handler = HarnessHandler(_RuntimeStub(), history=[])
        outcome = StepOutcome(data={"path": "/some/file.md"})
        handler.tool_after_callback("file_read", {}, None, outcome)
        self.assertEqual(handler.artifacts, [])


class AutoCompactAdvisoryTests(unittest.TestCase):
    def test_threshold_advice_appended_once(self):
        import core.handler as handler_mod

        handler = HarnessHandler(_RuntimeStub(), history=[])
        handler.history_info = [f"line {i}" for i in range(handler_mod.AUTO_COMPACT_THRESHOLD)]
        tool_call = {"tool_name": "no_tool", "args": {}}
        # Simulate a non-exit turn to trigger turn_end_callback's advisory check.
        out1 = handler.turn_end_callback(
            response=type("R", (), {"content": "<summary>tick</summary>"})(),
            tool_calls=[tool_call],
            tool_results=[],
            turn=1,
            next_prompt="continue",
            exit_reason={},
        )
        self.assertIn("/compact", out1)
        self.assertTrue(handler.working["_compact_advised"])
        # Second time around: no duplicate advisory.
        out2 = handler.turn_end_callback(
            response=type("R", (), {"content": "<summary>tock</summary>"})(),
            tool_calls=[tool_call],
            tool_results=[],
            turn=2,
            next_prompt="continue",
            exit_reason={},
        )
        self.assertNotIn("/compact", out2)


def _exhaust(gen):
    """Run a generator-coroutine to completion and return the StepOutcome."""
    try:
        while True:
            next(gen)
    except StopIteration as exc:
        return exc.value


if __name__ == "__main__":
    unittest.main()
