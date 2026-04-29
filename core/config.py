"""User configuration and data directory resolution."""
from __future__ import annotations

import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "pm-second-brain"
CONFIG_PATH = CONFIG_DIR / "config.json"
DEFAULT_DATA_DIR = Path.home() / "PMSecondBrain"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def get_data_dir() -> Path:
    env_dir = os.environ.get("PMSB_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    cfg = load_config()
    if cfg.get("data_dir"):
        return Path(cfg["data_dir"]).expanduser().resolve()
    repo_default = Path(__file__).resolve().parent.parent
    if (repo_default / "projects" / "_template").exists():
        return repo_default
    return DEFAULT_DATA_DIR


def is_initialized() -> bool:
    if os.environ.get("PMSB_DATA_DIR"):
        return True
    cfg = load_config()
    return bool(cfg.get("initialized") and cfg.get("data_dir"))


def initialize(data_dir: str | Path, copy_example: bool = True) -> dict:
    from shutil import copytree

    target = Path(data_dir).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    (target / "projects").mkdir(parents=True, exist_ok=True)

    repo_root = Path(__file__).resolve().parent.parent
    repo_template = repo_root / "projects" / "_template"
    user_template = target / "projects" / "_template"
    if repo_template.exists() and not user_template.exists():
        copytree(repo_template, user_template)

    if copy_example:
        repo_example = repo_root / "projects" / "example-alpha-launch"
        user_example = target / "projects" / "example-alpha-launch"
        if repo_example.exists() and not user_example.exists():
            copytree(repo_example, user_example)

    cfg = {
        "data_dir": str(target),
        "initialized": True,
    }
    save_config(cfg)
    return cfg
