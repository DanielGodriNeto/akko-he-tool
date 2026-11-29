"""Profile and backup files under ~/.akko-he (AKKO_HE_HOME overrides the folder)."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

NAME_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")


def home() -> Path:
    override = os.environ.get("AKKO_HE_HOME")
    return Path(override) if override else Path.home() / ".akko-he"


def check_name(name: str) -> str:
    """Profile names become file names, so only a safe character set is allowed."""
    if not NAME_RE.fullmatch(name):
        raise ValueError(f"profile name {name!r} refused; use 1-40 letters, digits, _ or -")
    return name


def profile_path(name: str) -> Path:
    return home() / "profiles" / f"{check_name(name)}.json"


def list_profiles() -> list[str]:
    folder = home() / "profiles"
    return sorted(p.stem for p in folder.glob("*.json")) if folder.exists() else []


def read_profile(path: Path) -> dict[str, object]:
    if not path.exists():
        raise FileNotFoundError(f"profile file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return data


def write_profile(path: Path, profile: dict[str, object]) -> bool:
    """Write the profile JSON. Returns True when an existing file was replaced."""
    replaced = path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    return replaced


def delete_profile(path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f"profile file not found: {path}")
    path.unlink()


def write_backup(layer: int, raw: dict[int, list[int]]) -> Path:
    """Save the full raw state of one layer before a write. Returns the file path."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = home() / "backups" / f"{stamp}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"layer": layer, "taken_at": datetime.now().isoformat(), "raw": {str(s): v for s, v in raw.items()}}
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return path
