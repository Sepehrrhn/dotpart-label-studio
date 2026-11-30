from __future__ import annotations

import os
from pathlib import Path

APP_FOLDER = "Dotpart/Label Studio"


def user_data_dir() -> Path:
    """Return a stable per-user data path outside the installation directory."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    path = Path(base) / APP_FOLDER
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_path() -> Path:
    path = user_data_dir() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path / "dotpart-label-studio.sqlite3"


def templates_dir() -> Path:
    path = user_data_dir() / "templates"
    path.mkdir(parents=True, exist_ok=True)
    return path


def backups_dir() -> Path:
    path = user_data_dir() / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def logs_dir() -> Path:
    path = user_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path
