"""Key aliases ("W") to matrix indices 0..127, read from akko/keymap.json (format: {"W": 13, ...})."""

from __future__ import annotations

import json
from pathlib import Path

KEYMAP_PATH = Path(__file__).with_name("keymap.json")
KEY_MAX = 127


def load_keymap(path: Path = KEYMAP_PATH) -> dict[str, int] | None:
    """Return the alias map, or None when the file does not exist."""
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must be an object {{alias: index}}")
    for alias, index in data.items():
        check_key(index, alias)
    return data


def check_key(index: object, label: object = "") -> int:
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= KEY_MAX:
        raise ValueError(f"key {label!r} index {index!r} refused; must be 0..{KEY_MAX}")
    return index


def resolve_key(token: str, keymap: dict[str, int] | None) -> int:
    """Turn "W" or "13" into an index. An alias in keymap.json wins over a digit with the same name."""
    if keymap is not None and token in keymap:
        return check_key(keymap[token], token)
    if token.isdigit():
        return check_key(int(token), token)
    if keymap is None:
        raise ValueError(
            f"alias {token!r} needs akko/keymap.json, which does not exist. "
            'Create it as {"W": 13, ...} (alias -> index 0..127), or use numeric indices.'
        )
    raise ValueError(f"alias {token!r} not found in akko/keymap.json")
