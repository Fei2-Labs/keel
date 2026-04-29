"""MCP client — connect to external MCP servers and expose their tools."""
from __future__ import annotations

import json
import subprocess
import select
import time
from pathlib import Path
from typing import Any

from core.config import load_config


def _mcp_config() -> list[dict]:
    cfg = load_config()
    return cfg.get("mcp_servers", [])


class McpConnection:
    """Persistent stdio connection to a single MCP server."""

    def __init__(self, name: str, command: list[str], env: dict | None = None):
        self.name = name
        self.command = command
        self.env = env
        self._proc: subprocess.Popen | None = None
        self._rpc_id = 0
        self.tools: list[dict] = []

    def connect(self) -> bool:
        import os
        merged_env = {**os.environ, **(self.env or {})}
        try:
            self._proc = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, env=merged_env,
            )
        except (FileNotFoundError, OSError):
            return False
        # Initialize
        result = self._send("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "keel", "version": "0.1.0"},
        })
        if not result:
            self.disconnect()
            return False
        # Send initialized notification
        self._notify("notifications/initialized", {})
        # List tools
        result = self._send("tools/list", {})
        if isinstance(result, dict):
            self.tools = result.get("tools", [])
        return True

    def disconnect(self):
        if self._proc:
            try:
                self._proc.stdin.close()
            except Exception:
                pass
            try:
                self._proc.kill()
            except Exception:
                pass
            self._proc = None

    def _notify(self, method: str, params: dict):
        if not self._proc or self._proc.poll() is not None:
            return
        msg = json.dumps({"jsonrpc": "2.0", "method": method, "params": params})
        self._proc.stdin.write(msg + "\n")
        self._proc.stdin.flush()

    def _send(self, method: str, params: dict, timeout_s: int = 15) -> dict | None:
        if not self._proc or self._proc.poll() is not None:
            return None
        self._rpc_id += 1
        tid = self._rpc_id
        msg = json.dumps({"jsonrpc": "2.0", "id": tid, "method": method, "params": params})
        self._proc.stdin.write(msg + "\n")
        self._proc.stdin.flush()
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if select.select([self._proc.stdout], [], [], 1.0)[0]:
                line = self._proc.stdout.readline().strip()
                if not line:
                    continue
                try:
                    resp = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if resp.get("id") == tid:
                    if "error" in resp:
                        return None
                    return resp.get("result")
        return None

    def call_tool(self, tool_name: str, arguments: dict) -> Any:
        result = self._send("tools/call", {
            "name": tool_name,
            "arguments": arguments,
        }, timeout_s=60)
        if result is None:
            return {"error": f"MCP tool {tool_name} failed"}
        content = result.get("content", [])
        texts = [c.get("text", "") for c in content if c.get("type") == "text"]
        return "\n".join(texts) if texts else result

    @property
    def alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None


class McpManager:
    """Manages all configured MCP server connections."""

    def __init__(self):
        self.connections: dict[str, McpConnection] = {}

    def load_from_config(self):
        for server in _mcp_config():
            name = server.get("name", "")
            command = server.get("command", [])
            if not name or not command:
                continue
            if name in self.connections and self.connections[name].alive:
                continue
            conn = McpConnection(name, command, server.get("env"))
            if conn.connect():
                self.connections[name] = conn

    def get_all_tools(self) -> list[dict]:
        """Return OpenAI-format tool schemas from all MCP servers."""
        tools: list[dict] = []
        for name, conn in self.connections.items():
            for tool in conn.tools:
                tools.append({
                    "type": "function",
                    "function": {
                        "name": f"mcp__{name}__{tool['name']}",
                        "description": f"[MCP:{name}] {tool.get('description', '')}",
                        "parameters": tool.get("inputSchema", {"type": "object", "properties": {}}),
                    },
                })
        return tools

    def call_tool(self, namespaced_name: str, arguments: dict) -> Any:
        """Call an MCP tool by its namespaced name (mcp__{server}__{tool})."""
        parts = namespaced_name.split("__", 2)
        if len(parts) != 3 or parts[0] != "mcp":
            return {"error": f"Invalid MCP tool name: {namespaced_name}"}
        server_name, tool_name = parts[1], parts[2]
        conn = self.connections.get(server_name)
        if not conn or not conn.alive:
            return {"error": f"MCP server {server_name} not connected"}
        return conn.call_tool(tool_name, arguments)

    def disconnect_all(self):
        for conn in self.connections.values():
            conn.disconnect()
        self.connections.clear()

    def list_servers(self) -> list[dict]:
        return [
            {"name": n, "tools": len(c.tools), "alive": c.alive}
            for n, c in self.connections.items()
        ]
