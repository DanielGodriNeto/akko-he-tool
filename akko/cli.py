"""Headless CLI: `python -m akko <command>`. Always prints one JSON object on stdout."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import cast

from akko import dump, store
from akko.apply import apply_targets, check_layer, read_state
from akko.hid import AkkoDevice
from akko.keymap import load_keymap, resolve_key
from akko.profile import get_active_profile
from akko.profile_model import capture_profile, profile_targets, set_targets

PRESETS_DIR = Path(__file__).with_name("presets")
Handler = Callable[[argparse.Namespace], dict[str, object]]


class UsageError(Exception):
    """Bad command line. Reported as JSON with exit code 2."""


class _JsonParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise UsageError(message)


def cmd_status(_: argparse.Namespace) -> dict[str, object]:
    try:
        active = get_active_profile()
    except RuntimeError as exc:
        return {"ok": False, "device_found": False, "error": str(exc)}
    return {"ok": True, "device_found": True, "active_profile": active}


def cmd_dump(args: argparse.Namespace) -> dict[str, object]:
    with AkkoDevice() as dev:
        data = dump.collect(dev)
    out = os.path.abspath(args.out or dump.default_out())
    dump.write_dump(data, out)
    return {
        "ok": not data["errors"],
        "profile_active": data["profile_active"],
        "out": out,
        "keys": dump.key_table(data),
        "errors": data["errors"],
    }


def cmd_profile_list(_: argparse.Namespace) -> dict[str, object]:
    return {"ok": True, "profiles": store.list_profiles()}


def cmd_profile_show(args: argparse.Namespace) -> dict[str, object]:
    path = store.profile_path(args.name)
    return {"ok": True, "profile": store.read_profile(path)}


def cmd_profile_save(args: argparse.Namespace) -> dict[str, object]:
    path = store.profile_path(args.name)
    layer = get_active_profile()
    profile = capture_profile(args.name, layer, read_state())
    replaced = store.write_profile(path, profile)
    return {
        "ok": True,
        "name": args.name,
        "layer": layer,
        "keys_saved": len(cast("dict[str, object]", profile["keys"])),
        "replaced": replaced,
        "path": str(path),
    }


def cmd_profile_load(args: argparse.Namespace) -> dict[str, object]:
    profile = store.read_profile(store.profile_path(args.name))
    layer = check_layer(profile.get("layer"))
    targets = profile_targets(profile, load_keymap())
    return {"profile": args.name, **apply_targets(layer, targets, args.dry_run)}


def cmd_profile_delete(args: argparse.Namespace) -> dict[str, object]:
    store.delete_profile(store.profile_path(args.name))
    return {"ok": True, "deleted": args.name}


def parse_key_tokens(values: list[str]) -> list[str]:
    tokens = [t.strip() for value in values for t in value.split(",") if t.strip()]
    if not tokens:
        raise ValueError("--keys needs at least one index or alias")
    return tokens


def cmd_set(args: argparse.Namespace) -> dict[str, object]:
    keymap = load_keymap()
    keys = [resolve_key(t, keymap) for t in parse_key_tokens(args.keys)]
    fields = {"act_mm": args.act}
    for field, value in (("lift_mm", args.lift), ("rt_press_mm", args.rt_press), ("rt_lift_mm", args.rt_lift)):
        if value is not None:
            fields[field] = value
    targets = set_targets(keys, fields)
    layer = args.layer if args.layer is not None else get_active_profile()
    return apply_targets(check_layer(layer), targets, args.dry_run)


def cmd_preset_list(_: argparse.Namespace) -> dict[str, object]:
    return {"ok": True, "presets": sorted(p.stem for p in PRESETS_DIR.glob("*.json"))}


def cmd_preset_apply(args: argparse.Namespace) -> dict[str, object]:
    path = PRESETS_DIR / f"{store.check_name(args.name)}.json"
    preset = store.read_profile(path)
    targets = profile_targets(preset, load_keymap())
    return {"preset": args.name, **apply_targets(check_layer(args.layer), targets, args.dry_run)}


def build_parser() -> argparse.ArgumentParser:
    parser = _JsonParser(prog="python -m akko", description="Akko TAC75 HE headless tool (JSON output)")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_JsonParser)

    sub.add_parser("status", help="device found and active profile").set_defaults(handler=cmd_status)

    p_dump = sub.add_parser("dump", help="read-only dump with mm per key")
    p_dump.add_argument("--out", default=None, help="full JSON path (default: backups/dump_<time>.json)")
    p_dump.set_defaults(handler=cmd_dump)

    p_profile = sub.add_parser("profile", help="list, show, save, load, delete profiles")
    psub = p_profile.add_subparsers(dest="action", required=True, parser_class=_JsonParser)
    psub.add_parser("list").set_defaults(handler=cmd_profile_list)
    for action, handler in (("show", cmd_profile_show), ("save", cmd_profile_save), ("delete", cmd_profile_delete)):
        p = psub.add_parser(action)
        p.add_argument("name")
        p.set_defaults(handler=handler)
    p_load = psub.add_parser("load")
    p_load.add_argument("name")
    p_load.add_argument("--dry-run", action="store_true")
    p_load.set_defaults(handler=cmd_profile_load)

    p_set = sub.add_parser("set", help="write actuation/RT values to chosen keys")
    p_set.add_argument("--keys", nargs="+", required=True, help="indices or aliases, comma or space separated")
    p_set.add_argument("--act", type=float, required=True, help="actuation point, mm")
    p_set.add_argument("--lift", type=float, default=None, help="release point, mm")
    p_set.add_argument("--rt-press", type=float, default=None, help="RT press, mm")
    p_set.add_argument("--rt-lift", type=float, default=None, help="RT release, mm")
    p_set.add_argument("--layer", type=int, choices=(0, 1), default=None, help="default: active layer")
    p_set.add_argument("--dry-run", action="store_true")
    p_set.set_defaults(handler=cmd_set)

    p_preset = sub.add_parser("preset", help="list or apply built-in presets")
    qsub = p_preset.add_subparsers(dest="action", required=True, parser_class=_JsonParser)
    qsub.add_parser("list").set_defaults(handler=cmd_preset_list)
    p_apply = qsub.add_parser("apply")
    p_apply.add_argument("name")
    p_apply.add_argument("--layer", type=int, choices=(0, 1), required=True)
    p_apply.add_argument("--dry-run", action="store_true")
    p_apply.set_defaults(handler=cmd_preset_apply)
    return parser


def _emit(result: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(result, indent=2) + "\n")


def main(argv: list[str]) -> int:
    try:
        args = build_parser().parse_args(argv)
    except UsageError as exc:
        _emit({"ok": False, "error": f"usage: {exc}"})
        return 2
    handler: Handler = args.handler
    try:
        result = handler(args)
    except Exception as exc:  # every failure is JSON, never a traceback
        _emit({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
        return 1
    _emit(result)
    return 0 if result.get("ok") else 1
