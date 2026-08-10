"""Skill crystallization — auto-evolve capabilities from successful tasks.

After a successful multi-step task, this module:
1. Checks if the pattern is novel (no existing skill covers it)
2. Extracts the workflow (tools used, order, purpose)
3. Saves it as a skill for direct recall next time
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from core.skills import list_skills, load_skill, create_skill

# Minimum complexity to be worth crystallizing
MIN_TOOLS_FOR_CRYSTALLIZE = 3
MIN_TURNS_FOR_CRYSTALLIZE = 3

# Tools that are too generic to define a skill pattern
GENERIC_TOOLS = {"file_read", "file_write", "file_patch", "search_memory", "ask_user", "no_tool", "update_working_checkpoint"}


def _extract_domain_tools(tools_used: list[str]) -> list[str]:
    """Filter to domain-meaningful tools (not generic file ops)."""
    return [t for t in tools_used if t not in GENERIC_TOOLS]


def _skill_name_from_tools(tools: list[str], query: str) -> str:
    """Generate a skill name from the tool pattern and query."""
    # Try to extract a meaningful name from the query
    words = re.sub(r"[^a-z0-9\s]", "", query.lower()).split()
    # Take first 3-4 meaningful words
    stop = {"a", "the", "an", "my", "for", "to", "in", "on", "of", "and", "or", "is", "it", "me", "do", "can", "you", "please", "i", "want"}
    meaningful = [w for w in words if w not in stop and len(w) > 2][:4]
    if meaningful:
        return "-".join(meaningful)
    # Fallback: name from tools
    return "-".join(tools[:3]).replace("_", "-")


def _find_matching_skill(tools_used: list[str]) -> str | None:
    """Check if an existing skill covers this tool pattern."""
    domain_tools = set(_extract_domain_tools(tools_used))
    if not domain_tools:
        return None
    for skill in list_skills():
        s = load_skill(skill["name"])
        if not s:
            continue
        content = s["content"].lower()
        # A skill "matches" if it mentions most of the domain tools used
        matches = sum(1 for t in domain_tools if t.replace("_", " ") in content or t in content)
        if matches >= len(domain_tools) * 0.6:
            return skill["name"]
    return None


def should_crystallize(outcome: str, turns: int, tools_used: list[str], errors: list[str]) -> bool:
    """Decide if this task is worth crystallizing into a skill."""
    if outcome != "success":
        return False
    if errors:
        return False
    domain_tools = _extract_domain_tools(tools_used)
    if len(domain_tools) < MIN_TOOLS_FOR_CRYSTALLIZE:
        return False
    if turns < MIN_TURNS_FOR_CRYSTALLIZE:
        return False
    # Check novelty — skip if an existing skill already covers this
    if _find_matching_skill(tools_used):
        return False
    return True


def crystallize(query: str, tools_used: list[str], turns: int, response_summary: str, handler_history: list[str]) -> str | None:
    """Crystallize a successful task into a reusable skill. Returns skill name or None."""
    domain_tools = _extract_domain_tools(tools_used)
    name = _skill_name_from_tools(domain_tools, query)

    # Build the SKILL.md content from the execution trace
    tool_sequence = " → ".join(domain_tools)
    history_excerpt = "\n".join(f"- {h}" for h in handler_history[-15:] if h.strip())

    content = f"""# {name}

Auto-crystallized skill from a successful task execution.

## When to use
When the user asks something similar to: "{query[:150]}"

## Workflow
Tools used in order: {tool_sequence}

## Steps
{history_excerpt}

## Key details
- Total turns: {turns}
- Domain tools: {', '.join(domain_tools)}
- Crystallized: {datetime.now().strftime('%Y-%m-%d %H:%M')}
"""

    try:
        create_skill(name, content)
        return name
    except Exception:
        return None


def match_skill_for_query(query: str) -> str | None:
    """Find an existing crystallized skill that matches the user's query.

    Returns the skill content to inject, or None.
    """
    query_lower = query.lower()
    query_words = set(re.sub(r"[^a-z0-9\s]", "", query_lower).split())
    query_words -= {"a", "the", "an", "my", "for", "to", "in", "on", "of", "and", "or", "is", "it", "me", "do", "can", "you", "please", "i", "want"}

    if len(query_words) < 2:
        return None

    best_match = None
    best_score = 0

    for skill in list_skills():
        s = load_skill(skill["name"])
        if not s:
            continue
        content = s["content"]
        # Only match auto-crystallized skills (not manually created ones)
        if "Auto-crystallized" not in content:
            continue
        # Extract the "When to use" line
        when_match = re.search(r'When the user asks something similar to: "(.+?)"', content)
        if not when_match:
            continue
        when_text = when_match.group(1).lower()
        when_words = set(re.sub(r"[^a-z0-9\s]", "", when_text).split())
        when_words -= {"a", "the", "an", "my", "for", "to", "in", "on", "of", "and", "or"}

        # Score: word overlap
        overlap = query_words & when_words
        if len(overlap) >= 2:
            score = len(overlap) / max(len(query_words), len(when_words))
            if score > best_score:
                best_score = score
                best_match = content

    # Require at least 40% word overlap
    if best_score >= 0.4:
        return best_match
    return None
