"""Memory freshness scanning and archival helpers."""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable

from core.memory import MEM, ACCESS_STATS

DEFAULT_STALE_AFTER = timedelta(days=180)
ARCHIVE_GRACE = timedelta(days=30)
LOW_RECENCY_GRACE = timedelta(days=60)
_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
_MARKDOWN_LINK_RE = re.compile(r"\[.*?\]\((.*?\.md)\)")
_BARE_MEMORY_PATH_RE = re.compile(r"(memory/[A-Za-z0-9_./-]+\.md)")
_STALE_AFTER_RE = re.compile(r"^(\d+)([dym])$")
_KIND_ORDER = {
    "BROKEN_POINTER": 0,
    "BROKEN_LINK": 1,
    "EXPIRED": 2,
    "READY_TO_ARCHIVE": 3,
    "LOW_RECENCY": 4,
}


@dataclass(frozen=True)
class FrontmatterInfo:
    last_verified: date | None
    source: str
    stale_after: timedelta
    status: str


@dataclass(frozen=True)
class StaleHit:
    path: str
    kind: str
    detail: str
    recommended_action: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def parse_stale_after(value: str | None) -> timedelta:
    if not value:
        return DEFAULT_STALE_AFTER
    text = value.strip().lower()
    match = _STALE_AFTER_RE.match(text)
    if not match:
        return DEFAULT_STALE_AFTER
    count = int(match.group(1))
    unit = match.group(2)
    if unit == "d":
        return timedelta(days=count)
    if unit == "m":
        return timedelta(days=count * 30)
    if unit == "y":
        return timedelta(days=count * 365)
    return DEFAULT_STALE_AFTER


def parse_frontmatter(path: Path) -> FrontmatterInfo:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return FrontmatterInfo(None, "", DEFAULT_STALE_AFTER, "active")
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return FrontmatterInfo(None, "", DEFAULT_STALE_AFTER, "active")

    last_verified: date | None = None
    source = ""
    stale_after = DEFAULT_STALE_AFTER
    status = "active"

    for raw_line in match.group(1).splitlines():
        line = raw_line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.split("#", 1)[0].strip().strip('"').strip("'")
        if key == "last_verified":
            try:
                last_verified = date.fromisoformat(value)
            except Exception:
                pass
        elif key == "source":
            source = value
        elif key == "stale_after":
            stale_after = parse_stale_after(value)
        elif key == "status":
            status = value or "active"

    return FrontmatterInfo(last_verified, source, stale_after, status)


def _effective_last_verified(path: Path, meta: FrontmatterInfo) -> date:
    if meta.last_verified is not None:
        return meta.last_verified
    return datetime.fromtimestamp(path.stat().st_mtime).date()


def _find_basename_matches(mem_root: Path, basename: str) -> list[Path]:
    return [path for path in mem_root.rglob(basename) if path.is_file()]


def _read_access_stats(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        raw = path.read_text(encoding="utf-8").strip()
    except Exception:
        return {}
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _scan_markdown_roots(roots: Iterable[Path], today: date) -> list[StaleHit]:
    hits: list[StaleHit] = []
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.md")):
            meta = parse_frontmatter(path)
            verified = _effective_last_verified(path, meta)
            expired_on = verified + meta.stale_after
            if expired_on < today:
                hits.append(StaleHit(
                    path=str(path),
                    kind="EXPIRED",
                    detail=f"last_verified={verified.isoformat()} stale_after={meta.stale_after.days}d expired_on={expired_on.isoformat()}",
                    recommended_action="Re-verify the content and update frontmatter or mark it superseded.",
                ))
            if meta.status == "superseded" and verified + ARCHIVE_GRACE < today:
                hits.append(StaleHit(
                    path=str(path),
                    kind="READY_TO_ARCHIVE",
                    detail=f"status=superseded age={(today - verified).days}d",
                    recommended_action="Archive this file into memory/_archived/.",
                ))
    return hits


def _scan_access_stats(mem_root: Path, access_stats_path: Path, today: date) -> list[StaleHit]:
    hits: list[StaleHit] = []
    for basename, record in _read_access_stats(access_stats_path).items():
        if not isinstance(record, dict):
            continue
        count = int(record.get("count", 0) or 0)
        try:
            last = date.fromisoformat(str(record.get("last", "")))
        except Exception:
            continue
        matches = _find_basename_matches(mem_root, basename)
        if not matches:
            hits.append(StaleHit(
                path=basename,
                kind="BROKEN_POINTER",
                detail="access stats entry points to no existing file with this basename",
                recommended_action="Remove or repair the stale access-stats entry.",
            ))
            continue
        if count > 5 and today - last > LOW_RECENCY_GRACE:
            hits.append(StaleHit(
                path=str(matches[0]),
                kind="LOW_RECENCY",
                detail=f"count={count} last={last.isoformat()} age={(today - last).days}d",
                recommended_action="Review whether this memory is still useful or should be refreshed.",
            ))
    return hits


def _scan_l1_links(mem_root: Path) -> list[StaleHit]:
    hits: list[StaleHit] = []
    for rel in ("L1_insight/insight_index.md", "L1_insight/fixed_structure.md"):
        path = mem_root / rel
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        seen: set[str] = set()
        refs = _MARKDOWN_LINK_RE.findall(text) + _BARE_MEMORY_PATH_RE.findall(text)
        for ref in refs:
            if ref in seen:
                continue
            seen.add(ref)
            target = mem_root.parent / ref if ref.startswith("memory/") else (path.parent / ref).resolve()
            if not target.exists():
                hits.append(StaleHit(
                    path=str(path),
                    kind="BROKEN_LINK",
                    detail=f"missing reference: {ref}",
                    recommended_action="Fix or remove the dead L1 pointer.",
                ))
    return hits


def scan_memory(roots: list[Path] | None = None, *, mem_root: Path = MEM, access_stats_path: Path = ACCESS_STATS, today: date | None = None) -> list[StaleHit]:
    today = today or date.today()
    scan_roots = roots or [mem_root / "L2_facts", mem_root / "L3_sops", mem_root / "wiki"]
    hits = []
    hits.extend(_scan_access_stats(mem_root, access_stats_path, today))
    hits.extend(_scan_l1_links(mem_root))
    hits.extend(_scan_markdown_roots(scan_roots, today))
    hits.sort(key=lambda item: (_KIND_ORDER.get(item.kind, 99), item.path, item.detail))
    return hits


def archive_ready_hits(hits: Iterable[StaleHit], *, mem_root: Path = MEM, today: date | None = None) -> list[Path]:
    today = today or date.today()
    archived: list[Path] = []
    archive_root = mem_root / "_archived"
    archive_root.mkdir(parents=True, exist_ok=True)
    log_path = mem_root / "wiki" / "log.md"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    for hit in hits:
        if hit.kind != "READY_TO_ARCHIVE":
            continue
        src = Path(hit.path)
        if not src.exists() or not src.is_file():
            continue
        try:
            relative = src.relative_to(mem_root)
        except ValueError:
            continue
        dest = archive_root / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        age_match = re.search(r"age=(\d+)d", hit.detail)
        age = age_match.group(1) if age_match else "?"
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(f"\n## [{today.isoformat()}] archive | {relative.as_posix()} (status=superseded, age={age}d)\n")
        archived.append(dest)
    return archived
