"""Global Warch configuration: workspace location + registered projects."""
from __future__ import annotations

import json
import os
from pathlib import Path

APP = "warch"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP
CONFIG_FILE = CONFIG_DIR / "config.json"

# Projects live in a "projects/" folder inside the Warch checkout itself
# (this file is .../Warch/warch/config.py, so two parents up is the Warch dir).
APP_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKSPACE = APP_ROOT / "projects"

MANIFEST_NAME = "warch.json"


def load() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {"workspace": str(DEFAULT_WORKSPACE), "projects": []}


def save(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2) + "\n")


def workspace() -> Path:
    return Path(load().get("workspace", DEFAULT_WORKSPACE))


def project_paths() -> list[Path]:
    """Registered projects that still exist on disk."""
    out: list[Path] = []
    for p in load().get("projects", []):
        path = Path(p)
        if (path / MANIFEST_NAME).exists():
            out.append(path)
    return out


def register(path: Path) -> None:
    cfg = load()
    s = str(Path(path).resolve())
    projects = cfg.setdefault("projects", [])
    if s not in projects:
        projects.append(s)
        save(cfg)


def unregister(path: Path) -> None:
    cfg = load()
    s = str(Path(path).resolve())
    cfg["projects"] = [p for p in cfg.get("projects", []) if p != s]
    save(cfg)
