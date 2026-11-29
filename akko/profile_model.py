"""Pure profile logic: field mapping, capture (mode-based), targets and diff. No I/O."""

from __future__ import annotations

from collections import Counter

from akko.keymap import KEY_MAX, resolve_key
from akko.mm import mm_to_raw, raw_to_mm

FIELD_SUB = {"act_mm": 0x00, "lift_mm": 0x01, "rt_press_mm": 0x02, "rt_lift_mm": 0x03}
FIELDS = tuple(FIELD_SUB)
SUB_FIELD = {sub: field for field, sub in FIELD_SUB.items()}
KEY_COUNT = KEY_MAX + 1

# State: sub -> 128 raw values. Targets: (sub, key) -> raw value.
State = dict[int, list[int]]
Targets = dict[tuple[int, int], int]


def profile_targets(profile: dict[str, object], keymap: dict[str, int] | None) -> Targets:
    """Profile "keys" -> raw targets. Fields missing from a key are left alone."""
    keys = profile.get("keys")
    if not isinstance(keys, dict):
        raise ValueError("profile.keys must be an object")
    targets: Targets = {}
    for token, fields in keys.items():
        if not isinstance(fields, dict):
            raise ValueError(f"profile.keys[{token!r}] must be an object")
        index = resolve_key(str(token), keymap)
        for field, mm in fields.items():
            if field not in FIELD_SUB:
                raise ValueError(f"unknown field {field!r}; use {', '.join(FIELDS)}")
            targets[(FIELD_SUB[field], index)] = mm_to_raw(mm)
    return targets


def set_targets(keys: list[int], fields: dict[str, float]) -> Targets:
    return {(FIELD_SUB[f], k): mm_to_raw(mm) for k in keys for f, mm in fields.items()}


def state_targets(state: State) -> Targets:
    return {(sub, k): raw for sub, values in state.items() for k, raw in enumerate(values)}


def diff(state: State, targets: Targets) -> list[dict[str, object]]:
    """List the entries whose current raw value differs from the target."""
    changes: list[dict[str, object]] = []
    for (sub, key), after in sorted(targets.items(), key=lambda item: (item[0][1], item[0][0])):
        before = state[sub][key]
        if before != after:
            changes.append(
                {
                    "key": key,
                    "field": SUB_FIELD[sub],
                    "before_mm": raw_to_mm(before),
                    "after_mm": raw_to_mm(after),
                }
            )
    return changes


def capture_profile(name: str, layer: int, state: State) -> dict[str, object]:
    """Keep only keys whose value differs from the layer's most common value, per field."""
    modes = {sub: Counter(state[sub]).most_common(1)[0][0] for sub in SUB_FIELD}
    keys: dict[str, dict[str, float]] = {}
    for k in range(KEY_COUNT):
        if any(state[sub][k] != modes[sub] for sub in SUB_FIELD):
            keys[str(k)] = {SUB_FIELD[sub]: raw_to_mm(state[sub][k]) for sub in SUB_FIELD}
    return {"name": name, "layer": layer, "keys": keys, "note": ""}
