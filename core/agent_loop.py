"""Generic agent execution loop.

Adapted from the compact loop shape in GenericAgent and refined with the
clearer naming used in the second-brain reference runtime.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class StepOutcome:
    data: Any
    next_prompt: Optional[str] = None
    should_exit: bool = False


def _try_call_generator(func, *args, **kwargs):
    ret = func(*args, **kwargs)
    if hasattr(ret, "__iter__") and not isinstance(ret, (str, bytes, dict, list)):
        ret = yield from ret
    return ret


class BaseHandler:
    max_turns: int = 40
    current_turn: int = 0

    def __init__(self):
        self._done_hooks: list[str] = []

    def tool_before_callback(self, tool_name, args, response):
        return None

    def tool_after_callback(self, tool_name, args, response, ret):
        return None

    def turn_end_callback(self, response, tool_calls, tool_results, turn, next_prompt, exit_reason):
        return next_prompt

    def dispatch(self, tool_name, args, response, index=0):
        method_name = f"do_{tool_name}"
        if hasattr(self, method_name):
            args["_index"] = index
            yield from _try_call_generator(self.tool_before_callback, tool_name, args, response)
            ret = yield from _try_call_generator(getattr(self, method_name), args, response)
            yield from _try_call_generator(self.tool_after_callback, tool_name, args, response, ret)
            return ret
        if tool_name == "bad_json":
            return StepOutcome(None, next_prompt=args.get("msg", "bad_json"))
        yield f"Unknown tool: {tool_name}\n"
        return StepOutcome(None, next_prompt=f"Unknown tool {tool_name}")


def _json_default(value):
    return list(value) if isinstance(value, set) else str(value)


def _exhaust(gen):
    try:
        while True:
            next(gen)
    except StopIteration as exc:
        return exc.value


def _pretty_json(data):
    if isinstance(data, dict) and "script" in data:
        data = data.copy()
        data["script"] = data["script"].replace("; ", ";\n  ")
    return json.dumps(data, indent=2, ensure_ascii=False).replace("\\n", "\n")


def _clean_content(text: str) -> str:
    if not text:
        return ""

    def shrink_code(match):
        lines = match.group(0).split("\n")
        lang = lines[0].replace("```", "").strip()
        body = [line for line in lines[1:-1] if line.strip()]
        if len(body) <= 6:
            return match.group(0)
        preview = "\n".join(body[:5])
        return f"```{lang}\n{preview}\n  ... ({len(body)} lines)\n```"

    text = re.sub(r"```[\s\S]*?```", shrink_code, text)
    for pattern in [
        r"<file_content>[\s\S]*?</file_content>",
        r"<tool_(?:use|call)>[\s\S]*?</tool_(?:use|call)>",
        r"(\r?\n){3,}",
    ]:
        text = re.sub(pattern, "\n\n" if "\\n" in pattern else "", text)
    return text.strip()


def _compact_args(name, args):
    cleaned = {key: value for key, value in args.items() if key != "_index"}
    if "path" in cleaned:
        cleaned["path"] = os.path.basename(cleaned["path"])
    if name == "update_working_checkpoint":
        value = cleaned.get("key_info", "")
        return (value[:60] + "...") if len(value) > 60 else value
    if name == "ask_user":
        question = str(cleaned.get("question", ""))
        candidates = cleaned.get("candidates") or []
        if candidates:
            question += "\ncandidates:\n" + "\n".join(f"- {candidate}" for candidate in candidates)
        return question
    payload = json.dumps(cleaned, ensure_ascii=False)
    return (payload[:120] + "...") if len(payload) > 120 else payload


def agent_runner_loop(client, system_prompt, user_input, handler, tools_schema, max_turns=40, verbose=True, initial_user_content=None):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": initial_user_content or user_input},
    ]
    handler.max_turns = max_turns
    turn = 0
    response = None
    exit_reason = {}

    while turn < handler.max_turns:
        turn += 1
        md = "**" if verbose else ""
        yield f"{md}LLM Running (Turn {turn}) ...{md}\n\n"
        if turn % 10 == 0:
            client.last_tools = ""
        response_gen = client.chat(messages=messages, tools=tools_schema)
        if verbose:
            response = yield from response_gen
            yield "\n\n"
        else:
            response = _exhaust(response_gen)
            cleaned = _clean_content(getattr(response, "content", ""))
            if cleaned:
                yield cleaned + "\n"

        if not getattr(response, "tool_calls", None):
            tool_calls = [{"tool_name": "no_tool", "args": {}}]
        else:
            tool_calls = [
                {
                    "tool_name": tool_call.function.name,
                    "args": json.loads(tool_call.function.arguments),
                    "id": tool_call.id,
                }
                for tool_call in response.tool_calls
            ]

        tool_results = []
        next_prompts: set[str] = set()
        exit_reason = {}

        for index, tool_call in enumerate(tool_calls):
            tool_name = tool_call["tool_name"]
            args = tool_call["args"]
            tool_id = tool_call.get("id", "")
            if tool_name != "no_tool":
                if verbose:
                    yield f"🛠️ Tool: `{tool_name}`  📥 args:\n````text\n{_pretty_json(args)}\n````\n"
                else:
                    yield f"🛠️ {tool_name}({_compact_args(tool_name, args)})\n\n\n"

            handler.current_turn = turn
            gen = handler.dispatch(tool_name, args, response, index=index)
            try:
                first = next(gen)

                def proxy():
                    yield first
                    return (yield from gen)

                if verbose:
                    yield "`````\n"
                outcome = (yield from proxy()) if verbose else _exhaust(proxy())
                if verbose:
                    yield "`````\n"
            except StopIteration as exc:
                outcome = exc.value

            if outcome.should_exit:
                exit_reason = {"result": "EXITED", "data": outcome.data}
                break
            if not outcome.next_prompt:
                exit_reason = {"result": "CURRENT_TASK_DONE", "data": outcome.data}
                break
            if outcome.next_prompt.startswith("Unknown tool"):
                client.last_tools = ""
            if outcome.data is not None and tool_name != "no_tool":
                if isinstance(outcome.data, (dict, list)):
                    data_str = json.dumps(outcome.data, ensure_ascii=False, default=_json_default)
                else:
                    data_str = str(outcome.data)
                tool_results.append({"tool_use_id": tool_id, "content": data_str})
            next_prompts.add(outcome.next_prompt)

        if not next_prompts or exit_reason:
            if not handler._done_hooks or exit_reason.get("result") == "EXITED":
                break
            next_prompts.add(handler._done_hooks.pop(0))

        next_prompt = handler.turn_end_callback(response, tool_calls, tool_results, turn, "\n".join(next_prompts), exit_reason)
        messages = [{"role": "user", "content": next_prompt, "tool_results": tool_results}]

    if exit_reason:
        handler.turn_end_callback(response, tool_calls, tool_results, turn, "", exit_reason)
    return exit_reason or {"result": "MAX_TURNS_EXCEEDED"}
