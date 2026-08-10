"""Project folder structure templates for user files."""
from __future__ import annotations

from pathlib import Path

TEMPLATES: dict[str, dict] = {
    "project-management": {
        "name": "Project Management",
        "description": "Documents, meeting notes, deliverables, reports.",
        "folders": [
            "documents/contracts",
            "documents/requirements",
            "meeting-notes",
            "deliverables/drafts",
            "deliverables/final",
            "templates",
            "reports/status",
            "reports/financial",
        ],
    },
    "software": {
        "name": "Software Development",
        "description": "Source code, docs, tests, configs, scripts.",
        "folders": [
            "src/frontend",
            "src/backend",
            "docs/api",
            "docs/guides",
            "tests/unit",
            "tests/integration",
            "configs",
            "scripts",
        ],
    },
    "marketing": {
        "name": "Marketing & Communications",
        "description": "Campaigns, assets, copy, analytics.",
        "folders": [
            "campaigns/active",
            "campaigns/archive",
            "assets/images",
            "assets/videos",
            "assets/logos",
            "copy/drafts",
            "copy/approved",
            "analytics",
            "templates",
        ],
    },
    "business": {
        "name": "Business / Consulting",
        "description": "Proposals, presentations, spreadsheets, reports.",
        "folders": [
            "documents/proposals",
            "documents/contracts",
            "presentations/client",
            "presentations/internal",
            "spreadsheets",
            "reports/weekly",
            "reports/monthly",
        ],
    },
    "research": {
        "name": "Research & Analysis",
        "description": "Data, literature, analysis, outputs.",
        "folders": [
            "data/raw",
            "data/processed",
            "literature",
            "analysis/scripts",
            "analysis/results",
            "outputs/papers",
            "outputs/presentations",
        ],
    },
    "product-design": {
        "name": "Product / Design",
        "description": "Designs, specs, prototypes, user research.",
        "folders": [
            "designs/wireframes",
            "designs/mockups",
            "designs/final",
            "specs",
            "prototypes",
            "user-research/interviews",
            "user-research/surveys",
            "assets/icons",
            "assets/images",
        ],
    },
    "scratch": {
        "name": "From Scratch",
        "description": "Empty — build your own structure.",
        "folders": [],
    },
}


def list_templates() -> list[dict]:
    """Return template metadata for UI/MCP display."""
    return [
        {"key": k, "name": v["name"], "description": v["description"]}
        for k, v in TEMPLATES.items()
    ]


def scaffold_folders(dest: Path, template_key: str) -> list[str]:
    """Create user folder structure in dest. Returns list of created paths."""
    t = TEMPLATES.get(template_key)
    if t is None:
        raise ValueError(f"Unknown template: {template_key}. Available: {list(TEMPLATES.keys())}")
    created = []
    for folder in t["folders"]:
        p = dest / folder
        p.mkdir(parents=True, exist_ok=True)
        created.append(folder)
    return created
