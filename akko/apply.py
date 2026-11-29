"""Device apply for one layer: switch, backup, write, readback, restore, switch back.

Uses only set_u16 (subs 0,1,2,3,6), set_active_profile and GET reads.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar, cast

from akko.dump import decode, read_sub
from akko.hid import AkkoDevice
from akko.profile import get_active_profile, set_active_profile
from akko.profile_model import FIELD_SUB, Targets, diff, state_targets, State
from akko.store import write_backup
from akko.write import set_u16

WRITE_GAP_S = 0.3
READBACK_WAIT_S = 3.0
LAYERS = (0, 1)
T = TypeVar("T")


def check_layer(layer: object) -> int:
    if isinstance(layer, bool) or layer not in LAYERS:
        raise ValueError(f"layer {layer!r} refused; must be 0 or 1")
    return cast(int, layer)


def read_state() -> State:
    """Read the four profile subs (press, lift, fire press, fire lift) for the active layer."""
    state: State = {}
    with AkkoDevice() as dev:
        for sub in FIELD_SUB.values():
            raw, _ = read_sub(dev, sub)
            state[sub] = cast("list[int]", decode(sub, raw))
    return state


def on_layer(layer: int, action: Callable[[], T]) -> T:
    """Run action on `layer`, then switch back to the original layer even if action fails."""
    original = get_active_profile()
    switched = original != layer
    if switched:
        set_active_profile(layer)
    try:
        return action()
    finally:
        if switched:
            set_active_profile(original)


def _write_differing(current: State, wanted: Targets) -> int:
    written = 0
    for (sub, key), raw in wanted.items():
        if current[sub][key] != raw:
            set_u16(sub, key, raw)
            time.sleep(WRITE_GAP_S)
            written += 1
    return written


def _apply_on_layer(layer: int, targets: Targets, dry_run: bool) -> dict[str, object]:
    before = read_state()
    changes = diff(before, targets)
    result: dict[str, object] = {"layer": layer, "dry_run": dry_run, "changes": changes}
    if dry_run:
        return {"ok": True, "applied": False, **result}
    backup = write_backup(layer, before)
    _write_differing(before, targets)
    time.sleep(READBACK_WAIT_S)
    after = read_state()
    mismatch = diff(after, targets)
    if not mismatch:
        return {"ok": True, "applied": True, "backup": str(backup), **result}
    _write_differing(after, state_targets(before))
    return {
        "ok": False,
        "applied": False,
        "restored": True,
        "backup": str(backup),
        "error": "readback diverged from target; backup restored",
        "mismatch": mismatch,
        **result,
    }


def apply_targets(layer: int, targets: Targets, dry_run: bool) -> dict[str, object]:
    check_layer(layer)
    return on_layer(layer, lambda: _apply_on_layer(layer, targets, dry_run))
