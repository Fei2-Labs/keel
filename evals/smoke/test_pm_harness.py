"""Smoke tests for PM tools, artifacts, API, memory, and providers."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from core.agent_loop import StepOutcome
from core.llm_client import (
    EchoBackend, FakeResponse, KiroAcpBackend, LLMClient,
    OpenAIBackend, _find_kiro_cli, load_clients_from_env,
)
from core.memory import PROJECTS, append_episode, create_project, read_episodes, search_memory
from tools import pm_tools, artifacts


class PMToolsTests(unittest.TestCase):
    def setUp(self):
        self.slug = "_test_pm_smoke"
        p = PROJECTS / self.slug
        if not p.exists():
            create_project(self.slug, "Test PM Smoke", "smoke test project")

    def test_log_decision(self):
        r = pm_tools.log_decision({"project": self.slug, "title": "Test decision", "decision": "Chose X"}, anchor="")
        self.assertEqual(r.data["status"], "success")

    def test_log_meeting(self):
        r = pm_tools.log_meeting({"project": self.slug, "title": "Test meeting", "notes": "Discussed Y"}, anchor="")
        self.assertEqual(r.data["status"], "success")

    def test_update_tasks_add(self):
        r = pm_tools.update_tasks({"project": self.slug, "op": "add", "title": "Smoke task", "owner": "Tester"}, anchor="")
        self.assertEqual(r.data["status"], "success")

    def test_status_report(self):
        pm_tools.update_tasks({"project": self.slug, "op": "add", "title": "Report task"}, anchor="")
        r = pm_tools.status_report({"project": self.slug}, anchor="")
        self.assertEqual(r.data["status"], "success")
        self.assertIn("path", r.data)

    def test_raid_review_add(self):
        r = pm_tools.raid_review({"project": self.slug, "op": "add", "type": "Risk", "description": "Test risk", "severity": "L"}, anchor="")
        self.assertEqual(r.data["status"], "success")

    def test_raid_review_show(self):
        r = pm_tools.raid_review({"project": self.slug, "op": "show"}, anchor="")
        self.assertIsInstance(r.data, str)


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.slug = "_test_pm_smoke"
        p = PROJECTS / self.slug
        if not p.exists():
            create_project(self.slug, "Test PM Smoke", "smoke test project")
        pm_tools.update_tasks({"project": self.slug, "op": "add", "title": "Artifact task"}, anchor="")

    def test_generate_ppt(self):
        try:
            import pptx
        except ImportError:
            self.skipTest("python-pptx not installed")
        r = artifacts.generate_ppt({"project": self.slug, "slides": [{"title": "Test", "body": "Content"}]}, anchor="")
        self.assertEqual(r.data["status"], "success")

    def test_generate_excel(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl not installed")
        r = artifacts.generate_excel({"project": self.slug, "headers": ["A", "B"], "rows": [["1", "2"]]}, anchor="")
        self.assertEqual(r.data["status"], "success")

    def test_generate_gantt(self):
        try:
            import plotly
        except ImportError:
            self.skipTest("plotly not installed")
        tasks = [{"name": "Task A", "start": "2026-05-01", "end": "2026-05-05"}]
        r = artifacts.generate_gantt({"project": self.slug, "tasks": tasks}, anchor="")
        self.assertEqual(r.data["status"], "success")

    def test_generate_risk_matrix(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl not installed")
        pm_tools.raid_review({"project": self.slug, "op": "add", "type": "Risk", "description": "Test", "severity": "H"}, anchor="")
        r = artifacts.generate_risk_matrix({"project": self.slug}, anchor="")
        self.assertEqual(r.data["status"], "success")


class ProviderTests(unittest.TestCase):
    def test_echo_backend(self):
        b = EchoBackend()
        r = b.create_response([{"role": "user", "content": "hello"}])
        self.assertIn("Echo", r.content)

    def test_load_clients_has_echo(self):
        clients = load_clients_from_env()
        self.assertTrue(any(isinstance(c.backend, EchoBackend) for c in clients))

    def test_kiro_acp_backend_init(self):
        b = KiroAcpBackend("nonexistent-kiro-cli")
        self.assertEqual(b.model, "kiro")

    def test_openai_backend_init(self):
        b = OpenAIBackend("fake-key")
        self.assertEqual(b.api_base, "https://api.openai.com")


class MemoryTests(unittest.TestCase):
    def test_append_and_read(self):
        append_episode("smoke test episode", kind="test")
        eps = read_episodes(limit=5)
        self.assertTrue(any("smoke test" in e.get("summary", "") for e in eps))

    def test_search(self):
        hits = search_memory("smoke", max_hits=5)
        self.assertIsInstance(hits, list)


class APITests(unittest.TestCase):
    def test_api_imports(self):
        from api.server import app
        self.assertIsNotNone(app)

    def test_health_endpoint(self):
        from api.server import health
        result = health()
        self.assertEqual(result["status"], "ok")


if __name__ == "__main__":
    unittest.main()
