"""Skills system — load markdown instructions and optional tool schemas."""
from __future__ import annotations

import json
from pathlib import Path

from core.config import get_data_dir

ROOT = Path(__file__).resolve().parent.parent
BUILTIN_SKILLS = ROOT / "skills"


def _skills_dir() -> Path:
    return get_data_dir() / "skills"


def list_skills() -> list[dict]:
    """Return metadata for all available skills (builtin + user)."""
    seen: dict[str, dict] = {}
    for source, label in [(_skills_dir(), "user"), (BUILTIN_SKILLS, "builtin")]:
        if not source.exists():
            continue
        for d in sorted(source.iterdir()):
            if not d.is_dir() or d.name.startswith((".", "_")):
                continue
            skill_md = d / "SKILL.md"
            if not skill_md.exists():
                continue
            if d.name in seen:
                continue
            first_line = ""
            for line in skill_md.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    first_line = line[:120]
                    break
            seen[d.name] = {
                "name": d.name,
                "source": label,
                "path": str(d),
                "description": first_line,
            }
    return list(seen.values())


def load_skill(name: str) -> dict | None:
    """Load a skill's content and optional tools."""
    for source in (_skills_dir(), BUILTIN_SKILLS):
        d = source / name
        skill_md = d / "SKILL.md"
        if skill_md.exists():
            content = skill_md.read_text(encoding="utf-8")
            tools = []
            tools_json = d / "tools.json"
            if tools_json.exists():
                try:
                    tools = json.loads(tools_json.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    pass
            return {
                "name": name,
                "content": content,
                "tools": tools,
                "path": str(d),
            }
    return None


def skills_prompt_section(active_skills: list[str] | None = None) -> str:
    """Build system prompt section listing available skills."""
    all_skills = list_skills()
    if not all_skills:
        return ""
    lines = ["\n## Skills\n"]
    lines.append("Available skills (use `activate_skill` tool to load one):\n")
    for s in all_skills:
        marker = " [active]" if active_skills and s["name"] in active_skills else ""
        lines.append(f"- **{s['name']}**: {s['description']}{marker}")
    return "\n".join(lines)


def active_skills_prompt(active_skills: list[str]) -> str:
    """Build prompt sections for currently active skills."""
    parts: list[str] = []
    for name in active_skills:
        skill = load_skill(name)
        if skill:
            parts.append(f"\n## Active Skill: {name}\n\n{skill['content']}")
    return "\n".join(parts)


def create_skill(name: str, content: str, tools: list[dict] | None = None) -> Path:
    """Create a new user skill."""
    d = _skills_dir() / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(content, encoding="utf-8")
    if tools:
        (d / "tools.json").write_text(
            json.dumps(tools, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return d


def delete_skill(name: str) -> bool:
    """Delete a user skill. Cannot delete builtins."""
    d = _skills_dir() / name
    if not d.exists():
        return False
    import shutil
    shutil.rmtree(d)
    return True
