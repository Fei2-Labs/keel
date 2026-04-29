"""Smoke tests for the harness loop and memory helpers."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from core.agent_loop import StepOutcome, agent_runner_loop
from core.handler import HarnessHandler
from core.llm_client import EchoBackend, FakeResponse, load_clients_from_env
from core.memory import append_episode, read_episodes, search_memory


class ToolFunction:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


class ToolCall:
    def __init__(self, name, arguments, tool_id="tool-1"):
        self.id = tool_id
        self.function = ToolFunction(name, arguments)


class ScriptedClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.backend = type("Backend", (), {"history": [], "model": "scripted", "extra_sys_prompt": ""})()
        self.last_tools = ""

    def chat(self, messages, tools=None):
        response = self.responses.pop(0)
        self.backend.history.extend(messages)
        yield response.content
        return response


class RuntimeStub:
    task_dir = None


class AgentLoopTests(unittest.TestCase):
    def test_direct_reply_exits(self):
        client = ScriptedClient([FakeResponse("done\n<summary>Finished.</summary>")])
        handler = HarnessHandler(RuntimeStub(), history=[])
        result = None
        for _ in agent_runner_loop(client, "system", "user", handler, [], max_turns=2, verbose=False):
            pass
        self.assertTrue(any("Finished" in entry for entry in handler.history_info))

    def test_working_checkpoint_tool(self):
        tool_call = ToolCall("update_working_checkpoint", '{"key_info": "remember this"}')
        client = ScriptedClient([FakeResponse("", tool_calls=[tool_call]), FakeResponse("done\n<summary>Finished.</summary>")])
        handler = HarnessHandler(RuntimeStub(), history=[])
        for _ in agent_runner_loop(client, "system", "user", handler, [{"function": {"name": "update_working_checkpoint"}}], max_turns=3, verbose=False):
            pass
        self.assertEqual(handler.working.get("key_info"), "remember this")


class MemoryTests(unittest.TestCase):
    def test_append_episode(self):
        append_episode("episode from test", kind="session")
        self.assertTrue(any(item["summary"].startswith("episode from test") for item in read_episodes(limit=5)))

    def test_search_memory(self):
        hits = search_memory("guardrails", max_hits=5)
        self.assertIsInstance(hits, list)


class ClientLoadingTests(unittest.TestCase):
    def test_load_clients_falls_back_to_echo_backend(self):
        clients = load_clients_from_env()
        self.assertTrue(clients)
        self.assertTrue(any(isinstance(client.backend, EchoBackend) for client in clients))


if __name__ == "__main__":
    unittest.main()
