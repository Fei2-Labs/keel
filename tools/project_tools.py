"""Project workspace tools."""
from __future__ import annotations

from core.agent_loop import StepOutcome
from core.memory import create_project, list_projects
from .file_ops import file_patch


def new_project(args, anchor: str):
    slug = args.get("slug", "")
    title = args.get("title", slug)
    one_liner = args.get("one_liner", "")
    source_path = args.get("source_path", "")
    project_dir = create_project(slug, title, one_liner, source_path)
    return StepOutcome({"status": "created", "path": str(project_dir)}, next_prompt=anchor)


def list_projects_tool(args, anchor: str):
    return StepOutcome({"projects": list_projects()}, next_prompt=anchor)


def append_task(args, anchor: str):
    path = args["path"]
    task = args["task"].rstrip()
    result = file_patch(path, "## Open Tasks\n", f"## Open Tasks\n- {task}\n")
    return StepOutcome(result, next_prompt=anchor)
