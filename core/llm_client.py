"""Provider-backed LLM client abstraction and history helpers."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

import requests


@dataclass
class FakeToolFunction:
    name: str
    arguments: str


@dataclass
class FakeToolCall:
    id: str
    function: FakeToolFunction


@dataclass
class FakeResponse:
    content: str
    tool_calls: list[FakeToolCall] = field(default_factory=list)
    thinking: str = ""


class EchoBackend:
    model = "echo-backend"

    def __init__(self):
        self.history: list[dict] = []
        self.extra_sys_prompt = ""

    def create_response(self, messages, tools=None):
        user_message = messages[-1].get("content", "") if messages else ""
        return FakeResponse(content=f"Echo: {user_message}\n<summary>Responded without tool use.</summary>")


class AnthropicBackend:
    model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    def __init__(self, api_key: str, api_base: str | None = None):
        self.api_key = api_key
        self.api_base = (api_base or os.environ.get("ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/")
        self.history: list[dict] = []
        self.extra_sys_prompt = ""

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    def _normalize_messages(self, messages: list[dict]) -> tuple[str, list[dict]]:
        system_parts: list[str] = []
        normalized: list[dict] = []
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            if role == "system":
                if isinstance(content, str):
                    system_parts.append(content)
                elif isinstance(content, list):
                    system_parts.extend(block.get("text", "") for block in content if isinstance(block, dict) and block.get("type") == "text")
                continue
            if isinstance(content, str):
                content_blocks = [{"type": "text", "text": content}]
            else:
                content_blocks = content
            tool_results = message.get("tool_results") or []
            if tool_results:
                content_blocks = list(content_blocks)
                for tool_result in tool_results:
                    content_blocks.append({
                        "type": "tool_result",
                        "tool_use_id": tool_result.get("tool_use_id", ""),
                        "content": tool_result.get("content", ""),
                    })
            normalized.append({"role": role, "content": content_blocks})
        return "\n\n".join(part for part in system_parts if part), normalized

    def create_response(self, messages, tools=None):
        system_text, normalized_messages = self._normalize_messages(messages)
        payload = {
            "model": os.environ.get("ANTHROPIC_MODEL", self.model),
            "max_tokens": int(os.environ.get("ANTHROPIC_MAX_TOKENS", "4096")),
            "system": system_text,
            "messages": normalized_messages,
        }
        if tools:
            payload["tools"] = [tool["function"] for tool in tools if tool.get("type") == "function"]
        response = requests.post(f"{self.api_base}/v1/messages", headers=self._headers(), json=payload, timeout=300)
        response.raise_for_status()
        data = response.json()
        text_parts: list[str] = []
        tool_calls: list[FakeToolCall] = []
        thinking_parts: list[str] = []
        for block in data.get("content", []):
            block_type = block.get("type")
            if block_type == "text":
                text_parts.append(block.get("text", ""))
            elif block_type == "thinking":
                thinking_parts.append(block.get("thinking", ""))
            elif block_type == "tool_use":
                tool_calls.append(FakeToolCall(id=block.get("id", ""), function=FakeToolFunction(name=block.get("name", ""), arguments=json.dumps(block.get("input", {}), ensure_ascii=False))))
        return FakeResponse(content="".join(text_parts), tool_calls=tool_calls, thinking="".join(thinking_parts))


class OpenAIBackend:
    model = os.environ.get("OPENAI_MODEL", "gpt-4o")

    def __init__(self, api_key: str, api_base: str | None = None):
        self.api_key = api_key
        self.api_base = (api_base or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com").rstrip("/")
        self.history: list[dict] = []
        self.extra_sys_prompt = ""

    def create_response(self, messages, tools=None):
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload: dict = {
            "model": os.environ.get("OPENAI_MODEL", self.model),
            "max_tokens": int(os.environ.get("OPENAI_MAX_TOKENS", "4096")),
            "messages": messages,
        }
        if tools:
            payload["tools"] = tools
        resp = requests.post(f"{self.api_base}/v1/chat/completions", headers=headers, json=payload, timeout=300)
        resp.raise_for_status()
        choice = resp.json()["choices"][0]
        msg = choice.get("message", {})
        tool_calls: list[FakeToolCall] = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            tool_calls.append(FakeToolCall(id=tc.get("id", ""), function=FakeToolFunction(name=fn.get("name", ""), arguments=fn.get("arguments", "{}"))))
        return FakeResponse(content=msg.get("content") or "", tool_calls=tool_calls)


class KiroAcpBackend:
    """Kiro ACP backend — JSON-RPC over stdin/stdout of `kiro-cli acp`.

    Embeds tool schemas in the prompt so the LLM can emit <tool_call> blocks,
    which are parsed into FakeToolCall objects for the agent loop.
    Keeps a persistent ACP process + session across turns.
    """
    model = "kiro"

    def __init__(self, kiro_bin: str = "kiro-cli", kiro_model: str | None = None):
        self.kiro_bin = kiro_bin
        self.kiro_model = kiro_model
        self.history: list[dict] = []
        self.extra_sys_prompt = ""
        self._proc = None
        self._session_id = ""
        self._rpc_id = 0
        self._tools_prompt = ""

    def _ensure_session(self):
        import subprocess
        if self._proc and self._proc.poll() is None and self._session_id:
            return
        if self._proc:
            try:
                self._proc.stdin.close()
            except Exception:
                pass
            try:
                self._proc.kill()
            except Exception:
                pass
        args = [self.kiro_bin, "acp", "--trust-all-tools"]
        if self.kiro_model:
            args.extend(["--model", self.kiro_model])
        self._proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True,
        )
        self._rpc_id = 0
        self._send("initialize", {
            "protocolVersion": 1, "clientCapabilities": {},
            "clientInfo": {"name": "keel", "title": "Keel", "version": "0.1.0"},
        })
        result = self._send("session/new", {"cwd": os.getcwd(), "mcpServers": []})
        self._session_id = result.get("sessionId", "") if isinstance(result, dict) else ""

    def _send(self, method: str, params: dict) -> dict | None:
        self._rpc_id += 1
        target_id = self._rpc_id
        req = json.dumps({"jsonrpc": "2.0", "id": target_id, "method": method, "params": params})
        self._proc.stdin.write(req + "\n")
        self._proc.stdin.flush()
        import select
        deadline = __import__("time").time() + 120
        while __import__("time").time() < deadline:
            if select.select([self._proc.stdout], [], [], 0.5)[0]:
                line = self._proc.stdout.readline().strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if msg.get("id") == target_id:
                    if "error" in msg:
                        raise RuntimeError(msg["error"].get("message", "ACP error"))
                    return msg.get("result")
        return None

    def _drain_response(self, prompt_rpc_id: int) -> str:
        """Read chunks until the prompt RPC response arrives."""
        import select, time
        parts: list[str] = []
        deadline = time.time() + 120
        while time.time() < deadline:
            if select.select([self._proc.stdout], [], [], 2.0)[0]:
                line = self._proc.stdout.readline().strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                # RPC response = streaming is done
                if msg.get("id") == prompt_rpc_id:
                    break
                if "method" in msg and "id" not in msg:
                    update = msg.get("params", {}).get("update", msg.get("params", {}))
                    kind = update.get("sessionUpdate") or ""
                    if kind in ("agent_message_chunk", "AgentMessageChunk"):
                        text = update.get("content", {}).get("text", "")
                        if text:
                            parts.append(text)
        return "".join(parts)

    @staticmethod
    def _build_tools_prompt(tools: list[dict] | None) -> str:
        if not tools:
            return ""
        lines = ["\n## Available Tools\n",
                 "When you need to use a tool, output EXACTLY this format:\n",
                 "<tool_call>",
                 '{"name": "tool_name", "arguments": {"param": "value"}}',
                 "</tool_call>\n",
                 "You may output multiple tool_call blocks. Tools:\n"]
        for tool in tools:
            fn = tool.get("function", tool)
            name = fn.get("name", "")
            desc = fn.get("description", "")
            params = fn.get("parameters", {})
            required = params.get("required", [])
            props = params.get("properties", {})
            prop_strs = []
            for pname, pdef in props.items():
                req = " (required)" if pname in required else ""
                prop_strs.append(f"    {pname}: {pdef.get('type', 'string')}{req}")
            lines.append(f"### {name}\n{desc}")
            if prop_strs:
                lines.append("  Parameters:\n" + "\n".join(prop_strs))
            lines.append("")
        return "\n".join(lines)

    @staticmethod
    def _parse_tool_calls(text: str) -> tuple[str, list[FakeToolCall]]:
        calls: list[FakeToolCall] = []
        clean = text
        for match in re.finditer(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text, re.DOTALL):
            try:
                data = json.loads(match.group(1))
                name = data.get("name", "")
                args = data.get("arguments", {})
                if isinstance(args, str):
                    args = json.loads(args)
                calls.append(FakeToolCall(
                    id=f"tc_{len(calls)}",
                    function=FakeToolFunction(name=name, arguments=json.dumps(args, ensure_ascii=False)),
                ))
            except (json.JSONDecodeError, KeyError):
                continue
        if calls:
            clean = re.sub(r"<tool_call>\s*\{.*?\}\s*</tool_call>", "", text, flags=re.DOTALL).strip()
        return clean, calls

    def _build_prompt(self, messages: list[dict], tools: list[dict] | None = None) -> str:
        parts: list[str] = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if isinstance(content, list):
                content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
            if content:
                parts.append(f"[{role}]\n{content}")
        prompt = "\n\n".join(parts)
        tools_section = self._build_tools_prompt(tools)
        if tools_section:
            prompt = tools_section + "\n\n" + prompt
        return prompt

    def create_response(self, messages, tools=None):
        try:
            self._ensure_session()
            if not self._session_id:
                return FakeResponse(content="[Error] Kiro ACP session failed.")
            prompt = self._build_prompt(messages, tools)
            # Fire prompt RPC without waiting — chunks arrive before the response
            self._rpc_id += 1
            prompt_rpc_id = self._rpc_id
            req = json.dumps({"jsonrpc": "2.0", "id": prompt_rpc_id, "method": "session/prompt", "params": {
                "sessionId": self._session_id,
                "prompt": [{"type": "text", "text": prompt}],
            }})
            self._proc.stdin.write(req + "\n")
            self._proc.stdin.flush()
            text = self._drain_response(prompt_rpc_id)
        except Exception as exc:
            self._proc = None
            self._session_id = ""
            return FakeResponse(content=f"[Kiro ACP error: {exc}]")

        if not text:
            return FakeResponse(content="[Kiro ACP returned no output]")
        clean_text, tool_calls = self._parse_tool_calls(text)
        return FakeResponse(content=clean_text, tool_calls=tool_calls)


def _find_kiro_cli() -> str | None:
    import shutil
    kiro_bin = os.environ.get("KIRO_BIN", "kiro-cli")
    if shutil.which(kiro_bin):
        return kiro_bin
    for candidate in ("kiro-cli", "kiro"):
        if shutil.which(candidate):
            return candidate
    return None


class LLMClient:
    def __init__(self, backend=None):
        self.backend = backend or EchoBackend()
        self.last_tools = ""

    def chat(self, messages, tools=None):
        self.backend.history.extend(messages)
        response = self.backend.create_response(messages, tools=tools)
        if response.content:
            yield response.content
        return response


def compress_history_tags(messages, keep_recent=10, max_len=800, force=False):
    patterns = {tag: re.compile(rf"(<{tag}>)([\s\S]*?)(</{tag}>)") for tag in ("thinking", "think", "tool_use", "tool_result")}
    history_pattern = re.compile(r"<(history|key_info)>[\s\S]*?</\1>")

    def truncate_str(value):
        if isinstance(value, str) and len(value) > max_len:
            return value[: max_len // 2] + "\n...[Truncated]...\n" + value[-max_len // 2 :]
        return value

    def truncate(text):
        text = history_pattern.sub(lambda match: f"<{match.group(1)}>[...]</{match.group(1)}>", text)
        for pattern in patterns.values():
            text = pattern.sub(lambda match: match.group(1) + truncate_str(match.group(2)) + match.group(3), text)
        return text

    for index, message in enumerate(messages):
        if index >= len(messages) - keep_recent and not force:
            break
        content = message.get("content")
        if isinstance(content, str):
            message["content"] = truncate(content)
    return messages


def trim_messages_history(history, context_win):
    compress_history_tags(history)
    cost = sum(len(json.dumps(message, ensure_ascii=False)) for message in history)
    if cost <= context_win * 3:
        return history
    target = context_win * 3 * 0.6
    while len(history) > 5 and cost > target:
        history.pop(0)
        while history and history[0].get("role") != "user":
            history.pop(0)
        cost = sum(len(json.dumps(message, ensure_ascii=False)) for message in history)
    return history


def make_client_for_model(model_name: str) -> LLMClient | None:
    """Create a KiroAcpBackend client targeting a specific model, or None if kiro-cli is missing."""
    kiro_bin = _find_kiro_cli()
    if not kiro_bin:
        return None
    return LLMClient(KiroAcpBackend(kiro_bin, kiro_model=model_name))


def load_clients_from_env() -> list[LLMClient]:
    clients: list[LLMClient] = []
    kiro_bin = _find_kiro_cli()
    if kiro_bin:
        clients.append(LLMClient(KiroAcpBackend(kiro_bin, os.environ.get("KIRO_MODEL"))))
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    if anthropic_key:
        clients.append(LLMClient(AnthropicBackend(anthropic_key)))
    openai_key = os.environ.get("OPENAI_API_KEY")
    if openai_key:
        clients.append(LLMClient(OpenAIBackend(openai_key)))
    clients.append(LLMClient())
    return clients
