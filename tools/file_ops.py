"""File read/write/patch helpers."""
from __future__ import annotations

import collections
import difflib
import itertools
import os
import re
from pathlib import Path

_recent_dirs: set[str] = set()


def file_read(path: str, start: int = 1, keyword: str | None = None, count: int = 200, show_linenos: bool = True) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            stream = ((index, line.rstrip("\r\n")) for index, line in enumerate(handle, 1))
            stream = itertools.dropwhile(lambda row: row[0] < start, stream)
            if keyword:
                before = collections.deque(maxlen=count // 3)
                for index, line in stream:
                    if keyword.lower() in line.lower():
                        result = list(before) + [(index, line)] + list(itertools.islice(stream, count - len(before) - 1))
                        break
                    before.append((index, line))
                else:
                    return f"Keyword '{keyword}' not found after line {start}.\n\n" + file_read(path, start, None, count, show_linenos)
            else:
                result = list(itertools.islice(stream, count))
            real = len(result)
            line_max = min(max(100, 256000 // max(real, 1)), 8000)
            remaining = sum(1 for _ in itertools.islice(stream, 5000))
            total_lines = (result[0][0] - 1 if result else start - 1) + real + remaining
            total_text = f"{total_lines}+" if remaining >= 5000 else str(total_lines)
            partial = total_lines > real
            header = f"[FILE] {total_text} lines" + (f" | partial: showing {real}" if partial else "") + "\n"
            result = [(index, line if len(line) <= line_max else line[:line_max] + " ... [TRUNCATED]") for index, line in result]
            text = "\n".join(f"{index}|{line}" if show_linenos else line for index, line in result)
            if show_linenos:
                text = header + text
            elif partial:
                text += f"\n\n[partial: {real}/{total_text} lines]"
            _recent_dirs.add(os.path.dirname(os.path.abspath(path)))
            return text
    except FileNotFoundError:
        message = f"Error: File not found: {path}"
        try:
            target = os.path.basename(path)
            scan = os.path.dirname(os.path.dirname(os.path.abspath(path)))
            roots = [scan] + [directory for directory in _recent_dirs if not directory.startswith(scan)]
            candidates = list(itertools.islice(_walk_files(roots), 2000))
            top = sorted(((difflib.SequenceMatcher(None, target.lower(), candidate[0].lower()).ratio(), candidate) for candidate in candidates), key=lambda item: -item[0])[:5]
            top = [(score, candidate) for score, candidate in top if score > 0.3]
            if top:
                message += "\n\nDid you mean:\n" + "\n".join(f"  {candidate[1]}  ({score:.0%})" for score, candidate in top)
        except Exception:
            pass
        return message
    except Exception as exc:
        return f"Error: {exc}"


def _walk_files(roots, depth=2):
    for root in roots:
        try:
            yield from _scan(root, depth)
        except Exception:
            pass


def _scan(base, depth):
    try:
        for entry in os.scandir(base):
            if entry.is_file():
                yield (entry.name, entry.path)
            elif depth > 0 and entry.is_dir(follow_symlinks=False):
                yield from _scan(entry.path, depth - 1)
    except (PermissionError, OSError):
        pass


def file_write(path: str, content: str, mode: str = "overwrite") -> int:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if mode == "prepend":
        old = target.read_text(encoding="utf-8") if target.exists() else ""
        target.write_text(content + old, encoding="utf-8")
    elif mode == "append":
        with target.open("a", encoding="utf-8") as handle:
            handle.write(content)
    else:
        target.write_text(content, encoding="utf-8")
    return len(content.encode("utf-8"))


def file_patch(path: str, old: str, new: str) -> dict:
    target = Path(path).resolve()
    if not target.exists():
        return {"status": "error", "msg": "File does not exist"}
    if not old:
        return {"status": "error", "msg": "old_content is empty"}
    text = target.read_text(encoding="utf-8")
    matches = text.count(old)
    if matches == 0:
        return {"status": "error", "msg": "No match. Re-read the file first."}
    if matches > 1:
        return {"status": "error", "msg": f"{matches} matches — provide a longer old_content."}
    target.write_text(text.replace(old, new), encoding="utf-8")
    return {"status": "success", "msg": "patched"}


def extract_content_block(text: str) -> str | None:
    match = re.search(r"<file_content[^>]*>(.*)</file_content>", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    start = text.find("```")
    end = text.rfind("```")
    if -1 < start < end:
        return text[text.find("\n", start) + 1:end].strip()
    return None


def expand_file_refs(text: str, base_dir: str | None = None) -> str:
    pattern = r"\{\{file:(.+?):(\d+):(\d+)\}\}"

    def replace(match):
        path, start, end = match.group(1), int(match.group(2)), int(match.group(3))
        path = os.path.abspath(os.path.join(base_dir or ".", path))
        if not os.path.isfile(path):
            raise ValueError(f"Ref not found: {path}")
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
        if start < 1 or end > len(lines) or start > end:
            raise ValueError(f"Bad range {start}-{end} for {path} ({len(lines)} lines)")
        return "".join(lines[start - 1:end])

    return re.sub(pattern, replace, text)
