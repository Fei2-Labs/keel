"""Runtime container and CLI entrypoint."""
# TODO: split runtime.py into smaller modules (prompt-building, queue-loop, cli).
from __future__ import annotations

import argparse
import json
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path

from .agent_loop import agent_runner_loop
from .handler import HarnessHandler
from .llm_client import load_clients_from_env
from .memory import ROOT, append_episode, get_global_memory
from .mcp_client import McpManager
from .skills import skills_prompt_section
from .tools_registry import load_tools_schema, summarize_tools


SCRIPT_DIR = ROOT


def _read_if_exists(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _trellis_prompt_context() -> str:
    trellis = ROOT / ".trellis"
    if not trellis.exists():
        return ""
    parts: list[str] = []
    workflow = _read_if_exists(trellis / "workflow.md").strip()
    if workflow:
        parts.append("## Trellis Workflow\n" + workflow)
    for rel, title in [
        ("spec/frontend/index.md", "Trellis Frontend Spec"),
        ("spec/backend/index.md", "Trellis Backend Spec"),
        ("spec/guides/index.md", "Trellis Guides"),
    ]:
        body = _read_if_exists(trellis / rel).strip()
        if body:
            parts.append(f"## {title}\n{body}")
    return "\n\n".join(parts)


def get_system_prompt() -> str:
    system_md = _read_if_exists(ROOT / "steering" / "SYSTEM.md")
    constitution_md = _read_if_exists(ROOT / "steering" / "CONSTITUTION.md")
    agents_md = _read_if_exists(ROOT / "steering" / "AGENTS.md")
    trellis_md = _trellis_prompt_context()
    parts = [system_md.strip()]
    if constitution_md:
        parts.append("\n## Constitution\n" + constitution_md.strip())
    if agents_md:
        parts.append("\n## Repo Steering\n" + agents_md.strip())
    if trellis_md:
        parts.append("\n" + trellis_md)
    parts.append(get_global_memory())
    skills_section = skills_prompt_section()
    if skills_section:
        parts.append(skills_section)
    return "\n".join(parts)


class Runtime:
    def __init__(self):
        self.lock = threading.Lock()
        self.task_dir: Path | None = None
        self.history: list[str] = []
        self.task_queue: queue.Queue = queue.Queue()
        self.is_running = False
        self.stop_sig = False
        self.llm_no = 0
        self.inc_out = False
        self.handler: HarnessHandler | None = None
        self.verbose = True
        self.tools_schema = load_tools_schema()
        self.llm_clients = load_clients_from_env()
        self.client = self.llm_clients[0]
        self.mcp_manager = McpManager()
        self._init_mcp()

    def _init_mcp(self):
        try:
            self.mcp_manager.load_from_config()
            mcp_tools = self.mcp_manager.get_all_tools()
            if mcp_tools:
                self.tools_schema = self.tools_schema + mcp_tools
        except Exception:
            pass

    def next_llm(self, number: int = -1):
        number = (self.llm_no + 1 if number < 0 else number) % len(self.llm_clients)
        self.client = self.llm_clients[number]
        self.llm_no = number
        self.client.last_tools = ""

    def list_llms(self):
        return [(index, type(client.backend).__name__ + "/" + getattr(client.backend, "model", "unknown"), index == self.llm_no) for index, client in enumerate(self.llm_clients)]

    def put_task(self, query: str, source: str = "user", images=None) -> queue.Queue:
        output_queue: queue.Queue = queue.Queue()
        self.task_queue.put({"query": query, "source": source, "images": images or [], "output": output_queue})
        return output_queue

    def abort(self):
        if not self.is_running:
            return
        self.stop_sig = True
        if self.handler:
            self.handler.code_stop_signal.append(1)

    def _handle_slash(self, raw: str, output_queue: queue.Queue) -> str | None:
        if not raw.startswith("/"):
            return raw
        if raw.strip() == "/llms":
            output_queue.put({"done": json.dumps(self.list_llms(), ensure_ascii=False, indent=2), "source": "system"})
            return None
        if raw.strip() == "/tools":
            output_queue.put({"done": summarize_tools(self.tools_schema), "source": "system"})
            return None
        match = re.match(r"/llm\s+(\d+)", raw.strip())
        if match:
            self.next_llm(int(match.group(1)))
            output_queue.put({"done": f"Switched to LLM #{self.llm_no}", "source": "system"})
            return None
        return raw

    def run_forever(self):
        while True:
            task = self.task_queue.get()
            raw_query = self._handle_slash(task["query"], task["output"])
            if raw_query is None:
                self.task_queue.task_done()
                continue
            source = task["source"]
            output_queue = task["output"]
            self.is_running = True
            self.history.append(f"[USER] {raw_query.replace(chr(10), ' ')[:200]}")
            system_prompt = get_system_prompt() + getattr(self.client.backend, "extra_sys_prompt", "")
            handler = HarnessHandler(self, history=self.history, cwd=ROOT / "temp")
            if self.handler and "key_info" in self.handler.working:
                handler.working["key_info"] = self.handler.working["key_info"]
            self.handler = handler
            gen = agent_runner_loop(self.client, system_prompt, raw_query, handler, self.tools_schema, max_turns=70, verbose=self.verbose)
            full = ""
            last = 0
            try:
                for chunk in gen:
                    if self.stop_sig:
                        break
                    full += chunk
                    if len(full) - last > 50 or "LLM Running" in chunk:
                        output_queue.put({"next": full[last:] if self.inc_out else full, "source": source})
                        last = len(full)
                if self.inc_out and last < len(full):
                    output_queue.put({"next": full[last:], "source": source})
                output_queue.put({"done": full, "source": source})
                self.history = handler.history_info
                append_episode(full[:600], kind="session")
            except Exception as exc:
                output_queue.put({"done": full + f"\n```\n{type(exc).__name__}: {exc}\n```", "source": source})
            finally:
                self.is_running = False
                self.stop_sig = False
                self.task_queue.task_done()

    def spawn_subagent(self, name: str, input_text: str, llm_no: int = 0, verbose: bool = False) -> Path:
        task_dir = ROOT / "temp" / name
        task_dir.mkdir(parents=True, exist_ok=True)
        for path in task_dir.glob("output*.txt"):
            path.unlink()
        (task_dir / "input.txt").write_text(input_text, encoding="utf-8")
        command = [sys.executable, "-m", "core.runtime", "--task", name, "--llm_no", str(llm_no)]
        if verbose:
            command.append("--verbose")
        subprocess.Popen(command, cwd=str(ROOT), stdout=open(task_dir / "stdout.log", "w"), stderr=open(task_dir / "stderr.log", "w"))
        return task_dir


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", metavar="DIR", help="One-shot file-IO subagent task")
    parser.add_argument("--input", help="Initial prompt for --task mode")
    parser.add_argument("--llm_no", type=int, default=0)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--bg", action="store_true", help="Run in background; print PID and exit")
    args = parser.parse_args()

    if args.bg:
        command = [sys.executable, "-m", "core.runtime"] + [arg for arg in sys.argv[1:] if arg != "--bg"]
        task_dir = ROOT / "temp" / (args.task or "bg")
        task_dir.mkdir(parents=True, exist_ok=True)
        process = subprocess.Popen(command, cwd=str(ROOT), stdout=open(task_dir / "stdout.log", "w"), stderr=open(task_dir / "stderr.log", "w"))
        print(process.pid)
        sys.exit(0)

    runtime = Runtime()
    runtime.next_llm(args.llm_no)
    runtime.verbose = args.verbose
    threading.Thread(target=runtime.run_forever, daemon=True).start()

    if args.task:
        task_dir = ROOT / "temp" / args.task
        task_dir.mkdir(parents=True, exist_ok=True)
        runtime.task_dir = task_dir
        input_file = task_dir / "input.txt"
        if args.input:
            input_file.write_text(args.input, encoding="utf-8")
        raw = input_file.read_text(encoding="utf-8")
        output_queue = runtime.put_task(raw, source="task")
        while True:
            item = output_queue.get(timeout=600)
            if "next" in item:
                (task_dir / "output.txt").write_text(item["next"], encoding="utf-8")
            if "done" in item:
                (task_dir / "output.txt").write_text(item["done"], encoding="utf-8")
                break
        return

    while True:
        try:
            raw = input("> ").strip()
        except EOFError:
            break
        if not raw:
            continue
        output_queue = runtime.put_task(raw)
        item = output_queue.get()
        while "done" not in item:
            print(item.get("next", ""), end="")
            item = output_queue.get()
        print(item["done"])


if __name__ == "__main__":
    main()
