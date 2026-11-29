"""Offline tests for profile files, presets and CLI usage errors. No hardware needed.

Run: python tests/test_store_cli.py   (or pytest tests)
"""

import contextlib
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from akko import store  # noqa: E402
from akko.apply import check_layer  # noqa: E402
from akko.cli import PRESETS_DIR, main  # noqa: E402
from akko.keymap import load_keymap  # noqa: E402
from akko.profile_model import profile_targets  # noqa: E402

KEYMAP = {"W": 14, "A": 9, "S": 15, "D": 21}


def test_profile_name_is_a_safe_file_name() -> None:
    assert store.check_name("teste_1-a") == "teste_1-a"
    for bad in ("", "../x", "a b", "a/b", "x" * 41):
        try:
            store.check_name(bad)
        except ValueError:
            continue
        raise AssertionError(f"name {bad!r} was not refused")


def test_profile_file_round_trip_in_custom_home() -> None:
    saved_home = os.environ.get("AKKO_HE_HOME")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["AKKO_HE_HOME"] = tmp
        try:
            path = store.profile_path("teste")
            assert store.write_profile(path, {"name": "teste", "keys": {}}) is False
            assert store.write_profile(path, {"name": "teste", "keys": {"5": {"act_mm": 0.2}}}) is True
            assert store.list_profiles() == ["teste"]
            assert store.read_profile(path)["keys"] == {"5": {"act_mm": 0.2}}
            store.delete_profile(path)
            assert store.list_profiles() == []
        finally:
            if saved_home is None:
                del os.environ["AKKO_HE_HOME"]
            else:
                os.environ["AKKO_HE_HOME"] = saved_home


def test_presets_resolve_with_keymap() -> None:
    fps = json.loads((PRESETS_DIR / "fps-extremo.json").read_text(encoding="utf-8"))
    full_keymap = load_keymap()
    targets = profile_targets(fps, full_keymap)
    assert full_keymap is not None
    assert len(targets) == 4 * len(full_keymap)
    assert targets[(0x00, 14)] == 20 and targets[(0x03, 21)] == 40
    padrao = json.loads((PRESETS_DIR / "padrao.json").read_text(encoding="utf-8"))
    targets = profile_targets(padrao, None)
    assert len(targets) == 128 and set(targets.values()) == {174}


def test_layer_limited_to_0_and_1() -> None:
    assert check_layer(1) == 1
    for bad in (2, -1, True, None):
        try:
            check_layer(bad)
        except ValueError:
            continue
        raise AssertionError(f"layer {bad!r} was not refused")


def test_usage_error_is_json_with_exit_2() -> None:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(["set", "--keys", "1"])
    out = json.loads(buf.getvalue())
    assert code == 2 and out["ok"] is False and "--act" in out["error"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"ok {name}")
    print("all passed")
