"""User input with prompt_toolkit — history, completion, styled prompt."""
from __future__ import annotations

from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import FileHistory
from prompt_toolkit.styles import Style

_STYLE = Style.from_dict({"prompt": "ansicyan bold"})
_COMMANDS = ["/help", "/quit", "/clear", "/compact", "/llms", "/tools", "/models", "/mcp", "/onboarding", "/doctor"]
_HISTORY_PATH = Path.home() / ".config" / "keel" / "cli_history"


def make_session() -> PromptSession:
    _HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    return PromptSession(
        history=FileHistory(str(_HISTORY_PATH)),
        completer=WordCompleter(_COMMANDS, sentence=True),
        complete_while_typing=True,
        style=_STYLE,
    )


def get_user_input(session: PromptSession) -> str | None:
    """Returns user input, None on EOF, empty string on KeyboardInterrupt."""
    try:
        return session.prompt([("class:prompt", "❯ ")]).strip()
    except EOFError:
        return None
    except KeyboardInterrupt:
        return ""
