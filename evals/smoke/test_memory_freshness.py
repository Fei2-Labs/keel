"""Smoke tests for memory freshness helpers."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from core.freshness import (
    DEFAULT_STALE_AFTER,
    archive_ready_hits,
    parse_frontmatter,
    parse_stale_after,
    scan_memory,
)


class ParseFrontmatterTests(unittest.TestCase):
    def test_full_frontmatter(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fact.md"
            path.write_text(
                "---\nlast_verified: 2026-01-01\nsource: tool_call:file_read\nstale_after: 90d\nstatus: superseded\n---\nbody\n",
                encoding="utf-8",
            )
            meta = parse_frontmatter(path)
            self.assertEqual(meta.last_verified, date(2026, 1, 1))
            self.assertEqual(meta.source, "tool_call:file_read")
            self.assertEqual(meta.stale_after, timedelta(days=90))
            self.assertEqual(meta.status, "superseded")

    def test_absent_frontmatter(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fact.md"
            path.write_text("body\n", encoding="utf-8")
            meta = parse_frontmatter(path)
            self.assertIsNone(meta.last_verified)
            self.assertEqual(meta.source, "")
            self.assertEqual(meta.stale_after, DEFAULT_STALE_AFTER)
            self.assertEqual(meta.status, "active")

    def test_partial_frontmatter(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fact.md"
            path.write_text("---\nsource: grep\n---\nbody\n", encoding="utf-8")
            meta = parse_frontmatter(path)
            self.assertEqual(meta.source, "grep")
            self.assertEqual(meta.stale_after, DEFAULT_STALE_AFTER)
            self.assertEqual(meta.status, "active")

    def test_malformed_frontmatter(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fact.md"
            path.write_text("---\nlast_verified: nope\nstale_after: ???\n---\nbody\n", encoding="utf-8")
            meta = parse_frontmatter(path)
            self.assertIsNone(meta.last_verified)
            self.assertEqual(meta.stale_after, DEFAULT_STALE_AFTER)

    def test_parse_stale_after_variants(self):
        self.assertEqual(parse_stale_after("30d"), timedelta(days=30))
        self.assertEqual(parse_stale_after("12m"), timedelta(days=360))
        self.assertEqual(parse_stale_after("1y"), timedelta(days=365))
        self.assertEqual(parse_stale_after("bogus"), DEFAULT_STALE_AFTER)


class ScanMemoryTests(unittest.TestCase):
    def _make_tree(self, td: str) -> tuple[Path, Path]:
        mem = Path(td) / "memory"
        (mem / "L1_insight").mkdir(parents=True)
        (mem / "L2_facts").mkdir()
        (mem / "L3_sops").mkdir()
        (mem / "wiki").mkdir()
        (mem / "L1_insight" / "insight_index.md").write_text("- `memory/wiki/missing.md`\n", encoding="utf-8")
        (mem / "L1_insight" / "fixed_structure.md").write_text("[dead](memory/L2_facts/gone.md)\n", encoding="utf-8")
        stats = Path(td) / "file_access_stats.json"
        return mem, stats

    def test_expired_by_frontmatter(self):
        with tempfile.TemporaryDirectory() as td:
            mem, stats = self._make_tree(td)
            (mem / "L2_facts" / "fact.md").write_text(
                "---\nlast_verified: 2025-01-01\nstale_after: 30d\n---\nbody\n",
                encoding="utf-8",
            )
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            self.assertTrue(any(hit.kind == "EXPIRED" and hit.path.endswith("fact.md") for hit in hits))

    def test_expired_by_mtime(self):
        with tempfile.TemporaryDirectory() as td:
            mem, stats = self._make_tree(td)
            path = mem / "L3_sops" / "old.md"
            path.write_text("body\n", encoding="utf-8")
            old_ts = datetime(2025, 1, 1).timestamp()
            path.touch()
            import os
            os.utime(path, (old_ts, old_ts))
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            self.assertTrue(any(hit.kind == "EXPIRED" and hit.path.endswith("old.md") for hit in hits))

    def test_broken_pointer_basename_stats(self):
        with tempfile.TemporaryDirectory() as td:
            mem, stats = self._make_tree(td)
            stats.write_text(json.dumps({"ghost.md": {"count": 8, "last": "2026-01-01"}}), encoding="utf-8")
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            self.assertTrue(any(hit.kind == "BROKEN_POINTER" and hit.path == "ghost.md" for hit in hits))

    def test_low_recency_existing_basename(self):
        with tempfile.TemporaryDirectory() as td:
            mem, stats = self._make_tree(td)
            target = mem / "wiki" / "index.md"
            target.write_text("ok\n", encoding="utf-8")
            stats.write_text(json.dumps({"index.md": {"count": 9, "last": "2026-01-01"}}), encoding="utf-8")
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            self.assertTrue(any(hit.kind == "LOW_RECENCY" and hit.path.endswith("index.md") for hit in hits))

    def test_broken_link_in_l1(self):
        with tempfile.TemporaryDirectory() as td:
            mem, stats = self._make_tree(td)
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            self.assertTrue(any(hit.kind == "BROKEN_LINK" for hit in hits))

    def test_missing_and_empty_access_stats_ok(self):
        with tempfile.TemporaryDirectory() as td:
            mem, stats = self._make_tree(td)
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            self.assertIsInstance(hits, list)
            stats.write_text("", encoding="utf-8")
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            self.assertIsInstance(hits, list)

    def test_sort_order(self):
        with tempfile.TemporaryDirectory() as td:
            mem, stats = self._make_tree(td)
            (mem / "L2_facts" / "fact.md").write_text(
                "---\nlast_verified: 2025-01-01\nstale_after: 30d\nstatus: superseded\n---\nbody\n",
                encoding="utf-8",
            )
            stats.write_text(json.dumps({"ghost.md": {"count": 8, "last": "2026-01-01"}}), encoding="utf-8")
            hits = scan_memory(mem_root=mem, access_stats_path=stats, today=date(2026, 4, 30))
            kinds = [hit.kind for hit in hits]
            self.assertEqual(kinds[0], "BROKEN_POINTER")
            self.assertIn("BROKEN_LINK", kinds[1:3])


class ArchiveTests(unittest.TestCase):
    def test_archive_ready_hits_moves_file_and_logs(self):
        with tempfile.TemporaryDirectory() as td:
            mem = Path(td) / "memory"
            (mem / "L3_sops").mkdir(parents=True)
            (mem / "wiki").mkdir()
            (mem / "wiki" / "log.md").write_text("# Log\n", encoding="utf-8")
            src = mem / "L3_sops" / "old.md"
            src.write_text("---\nlast_verified: 2025-01-01\nstatus: superseded\n---\nbody\n", encoding="utf-8")
            hits = scan_memory(mem_root=mem, access_stats_path=Path(td) / "stats.json", today=date(2026, 4, 30))
            archived = archive_ready_hits(hits, mem_root=mem, today=date(2026, 4, 30))
            self.assertEqual(len(archived), 1)
            self.assertFalse(src.exists())
            self.assertTrue((mem / "_archived" / "L3_sops" / "old.md").exists())
            log_text = (mem / "wiki" / "log.md").read_text(encoding="utf-8")
            self.assertIn("archive | L3_sops/old.md", log_text)


if __name__ == "__main__":
    unittest.main()
