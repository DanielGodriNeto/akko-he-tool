"""Offline tests for mm conversion, key aliases, profile capture and diff. No hardware needed.

Run: python tests/test_profile_logic.py   (or pytest tests)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from akko.keymap import check_key, resolve_key  # noqa: E402
from akko.mm import mm_to_raw, raw_to_mm  # noqa: E402
from akko.profile_model import (  # noqa: E402
    FIELD_SUB,
    capture_profile,
    diff,
    profile_targets,
    set_targets,
    state_targets,
)


def _default_state(value: int = 40) -> dict[int, list[int]]:
    return {sub: [value] * 128 for sub in FIELD_SUB.values()}


def test_mm_to_raw_and_back() -> None:
    assert mm_to_raw(0.1) == 20
    assert mm_to_raw(0.005) == 1
    assert mm_to_raw(0.87) == 174
    assert raw_to_mm(20) == 0.1
    assert raw_to_mm(174) == 0.87
    for raw in range(0, 0x10000, 997):
        assert mm_to_raw(raw_to_mm(raw)) == raw


def test_mm_out_of_range_refused() -> None:
    for bad in (-0.01, 400.0, float("nan"), float("inf"), True, "0.1"):
        try:
            mm_to_raw(bad)  # type: ignore[arg-type]
        except ValueError:
            continue
        raise AssertionError(f"mm {bad!r} was not refused")


def test_key_index_range() -> None:
    assert check_key(0) == 0 and check_key(127) == 127
    for bad in (-1, 128, True, 1.5):
        try:
            check_key(bad)
        except ValueError:
            continue
        raise AssertionError(f"index {bad!r} was not refused")


def test_resolve_key_numeric_and_alias() -> None:
    assert resolve_key("127", None) == 127
    assert resolve_key("W", {"W": 13}) == 13
    assert resolve_key("1", {"1": 7}) == 7  # alias wins over digit index
    for token, keymap in (("128", None), ("W", {"W": 200}), ("Q", {"W": 13})):
        try:
            resolve_key(token, keymap)
        except ValueError:
            continue
        raise AssertionError(f"token {token!r} was not refused")
    try:
        resolve_key("W", None)
    except ValueError as exc:
        assert "keymap.json" in str(exc)
    else:
        raise AssertionError("alias without keymap was not refused")


def test_profile_targets_uses_mm_and_keymap() -> None:
    profile = {"keys": {"W": {"act_mm": 0.1, "rt_lift_mm": 0.2}, "5": {"lift_mm": 0.3}}}
    targets = profile_targets(profile, {"W": 13})
    assert targets == {(0x00, 13): 20, (0x03, 13): 40, (0x01, 5): 60}


def test_profile_targets_refuses_unknown_field() -> None:
    try:
        profile_targets({"keys": {"5": {"snap_mm": 0.1}}}, None)
    except ValueError:
        return
    raise AssertionError("unknown field was not refused")


def test_capture_keeps_only_keys_off_mode() -> None:
    state = _default_state(40)
    state[0][5] = 174
    profile = capture_profile("teste", 0, state)
    assert profile["layer"] == 0
    assert list(profile["keys"]) == ["5"]
    assert profile["keys"]["5"] == {"act_mm": 0.87, "lift_mm": 0.2, "rt_press_mm": 0.2, "rt_lift_mm": 0.2}


def test_capture_then_targets_rebuilds_state() -> None:
    state = _default_state(40)
    state[2][99] = 10
    profile = capture_profile("x", 1, state)
    targets = profile_targets(profile, None)
    assert targets[(0x02, 99)] == 10
    assert all(state[sub][k] == 40 for (sub, k) in targets if (sub, k) != (0x02, 99))


def test_diff_reports_only_real_changes() -> None:
    state = _default_state(40)
    assert diff(state, set_targets([3], {"act_mm": 0.2})) == []
    changes = diff(state, set_targets([3], {"act_mm": 0.1}))
    assert changes == [{"key": 3, "field": "act_mm", "before_mm": 0.2, "after_mm": 0.1}]
    assert len(diff(state, state_targets(_default_state(0)))) == 4 * 128


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"ok {name}")
    print("all passed")
