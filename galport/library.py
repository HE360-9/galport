"""User-visible output library used by the desktop front-end."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def app_dir() -> Path:
    """Directory containing the packaged app, or the repo root for source runs."""

    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def settings_path() -> Path:
    return app_dir() / "galport-settings.json"


def default_library_dir() -> Path:
    """Store outputs next to the portable app by default."""

    override = os.environ.get("GALPORT_LIBRARY")
    if override:
        return Path(override).expanduser()
    return app_dir() / "library"


def fallback_library_dir() -> Path:
    """A per-user fallback for read-only installations."""

    return Path.home() / "GalPort Library"


def load_library_dir() -> Path:
    override = os.environ.get("GALPORT_LIBRARY")
    if override:
        return Path(override).expanduser()
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if isinstance(data, dict):
        value = data.get("library")
        if isinstance(value, str) and value.strip():
            return Path(value).expanduser()
    return default_library_dir()


def save_library_dir(path: Path) -> bool:
    """Persist a user-selected library path. Returns False if settings are not writable."""

    settings = settings_path()
    try:
        settings.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = json.loads(settings.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        data["library"] = str(Path(path).expanduser())
        settings.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError:
        return False
    return True


def ensure_library_dir(path: Path) -> bool:
    """Create the library and prove that files can be written to it."""

    path = Path(path).expanduser()
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".galport-write-test"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
    except OSError:
        return False
    return True


def list_library_entries(path: Path) -> list[Path]:
    path = Path(path).expanduser()
    try:
        return sorted(
            (entry for entry in path.iterdir() if entry.name != ".galport-write-test"),
            key=lambda entry: entry.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return []
