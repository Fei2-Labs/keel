"""Built-in lightweight scheduler — reads scheduled/*.json, runs tasks on cron."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SCHEDULED_DIR = ROOT / "scheduled"


def _load_jobs() -> list[dict]:
    jobs = []
    for f in SCHEDULED_DIR.glob("*.json"):
        if f.name == "README.md":
            continue
        try:
            jobs.append(json.loads(f.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return jobs


def _should_run(job: dict, now: datetime) -> bool:
    schedule = job.get("schedule", {})
    hour = schedule.get("hour")
    minute = schedule.get("minute", 0)
    days = schedule.get("days")
    if hour is not None and now.hour != hour:
        return False
    if now.minute != minute:
        return False
    if days and now.strftime("%a").lower() not in [d.lower() for d in days]:
        return False
    return True


def _run_job(job: dict):
    action = job.get("action", "")
    project = job.get("project", "")
    print(f"[{datetime.now():%H:%M}] Running: {job.get('name', action)} for {project}")

    if action == "status_report":
        from tools.pm_tools import status_report
        result = status_report({"project": project}, anchor="")
        print(f"  → {result.data}")
    elif action == "briefing":
        from tools.pm_tools import status_report
        result = status_report({"project": project}, anchor="")
        print(f"  → Briefing: {result.data}")
    else:
        print(f"  → Unknown action: {action}")


def run_once():
    now = datetime.now()
    for job in _load_jobs():
        if _should_run(job, now):
            _run_job(job)


def run_forever(check_interval: int = 60):
    print(f"Scheduler started. Checking every {check_interval}s. Press Ctrl+C to stop.")
    seen: set[str] = set()
    while True:
        now = datetime.now()
        key = now.strftime("%Y-%m-%d %H:%M")
        if key not in seen:
            seen.add(key)
            if len(seen) > 1440:
                seen.clear()
            for job in _load_jobs():
                if _should_run(job, now):
                    _run_job(job)
        time.sleep(check_interval)


if __name__ == "__main__":
    if "--once" in sys.argv:
        run_once()
    else:
        run_forever()
