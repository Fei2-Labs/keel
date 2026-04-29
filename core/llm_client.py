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


def load_clients_from_env() -> list[LLMClient]:
    clients: list[LLMClient] = []
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    if anthropic_key:
        clients.append(LLMClient(AnthropicBackend(anthropic_key)))
    clients.append(LLMClient())
    return clients
