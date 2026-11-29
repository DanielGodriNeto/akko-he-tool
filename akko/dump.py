"""Read-only dump of TAC75 HE magnetism tables (GET 0x84 and GET 0xE5 only).

Usage: python dump.py (root wrapper) or python -m akko dump [--out backups/dump_<timestamp>.json]
Stdout: short JSON summary. Full data goes to the --out file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime

from akko.hid import AkkoDevice

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = 128
PAGE_GAP_S = 0.02
SCALE_DIVISOR = 100  # assumed 0.01 mm per raw unit, unverified
SAMPLE_KEYS = (19, 24, 25, 32)
KEY_MODE_SNAP_FIRE = 0x87
TRAVEL_SUBS = {0x00, 0x01, 0x02, 0x03, 0x04, 0x06}

# sub -> (name, bytes per key). Pages per sub = 2 * bytes per key (128 keys, 64 bytes/page).
SUBS: dict[int, tuple[str, int]] = {
    0x00: ("travel_press", 2),
    0x01: ("travel_lift", 2),
    0x02: ("fire_press", 2),
    0x03: ("fire_lift", 2),
    0x04: ("dks_travel_pairs", 4),
    0x05: ("mt_time", 1),
    0x06: ("deadzone_low", 2),
    0x07: ("key_mode", 1),
    0x09: ("snap", 1),
}


def u16(raw: bytes, offset: int) -> int:
    return int.from_bytes(raw[offset : offset + 2], "little")


def decode(sub: int, raw: bytes) -> list[object]:
    """Split the joined pages into one entry per key index (0..127)."""
    width = SUBS[sub][1]
    if width == 4:
        return [[u16(raw, i), u16(raw, i + 2)] for i in range(0, KEYS * 4, 4)]
    if width == 2:
        return [u16(raw, i) for i in range(0, KEYS * 2, 2)]
    return list(raw[:KEYS])


def read_sub(dev: AkkoDevice, sub: int) -> tuple[bytes, list[str]]:
    width = SUBS[sub][1]
    frames: list[str] = []
    for page in range(2 * width):
        frames.append(dev.get_magnetism(sub, page).hex())
        time.sleep(PAGE_GAP_S)
    return b"".join(bytes.fromhex(f) for f in frames), frames


def sub_record(sub: int, raw: bytes, frames: list[str]) -> dict[str, object]:
    name = SUBS[sub][0]
    values = decode(sub, raw)
    record: dict[str, object] = {"name": name, "raw": values, "frames_hex": frames}
    if sub in TRAVEL_SUBS:
        record["mm"] = _to_mm(values)
        record["scale_assumed"] = True
        record["scale_divisor"] = SCALE_DIVISOR
    return record


def _to_mm(values: list[object]) -> list[object]:
    def conv(v: object) -> object:
        if isinstance(v, list):
            return [conv(x) for x in v]
        assert isinstance(v, int)
        return round(v / SCALE_DIVISOR, 2)

    return [conv(v) for v in values]


def collect(dev: AkkoDevice) -> dict[str, object]:
    data: dict[str, object] = {"subs": {}, "errors": {}}
    try:
        data["profile_active"] = dev.get_profile()
    except Exception as exc:  # keep going: profile is optional
        data["profile_active"] = None
        data["errors"]["profile"] = f"{type(exc).__name__}: {exc}"
    for sub in SUBS:
        try:
            raw, frames = read_sub(dev, sub)
            data["subs"][f"0x{sub:02X}"] = sub_record(sub, raw, frames)
        except Exception as exc:  # one bad sub must not stop the dump
            data["errors"][f"0x{sub:02X}"] = f"{type(exc).__name__}: {exc}"
    return data


def key_mode_values(data: dict[str, object]) -> list[int] | None:
    rec = data["subs"].get("0x07")  # type: ignore[union-attr]
    if rec is None:
        return None
    return [int(v) for v in rec["raw"]]  # type: ignore[index, union-attr]


def travel_at(data: dict[str, object], key: int) -> dict[str, object]:
    subs = data["subs"]  # type: ignore[assignment]
    out: dict[str, object] = {}
    for sub_hex, label in (("0x00", "press"), ("0x01", "lift")):
        rec = subs.get(sub_hex)
        if rec is None:
            out[label] = None
            continue
        out[label] = {"raw": rec["raw"][key], "mm": rec["mm"][key]}
    modes = key_mode_values(data)
    out["key_mode"] = None if modes is None else f"0x{modes[key]:02X}"
    return out


def summarize(data: dict[str, object], out_rel: str) -> dict[str, object]:
    modes = key_mode_values(data)
    nonzero: dict[str, str] = {}
    hits_87: list[int] = []
    if modes is not None:
        nonzero = {str(i): f"0x{v:02X}" for i, v in enumerate(modes) if v != 0}
        hits_87 = [i for i, v in enumerate(modes) if v == KEY_MODE_SNAP_FIRE]
    samples = {str(k): travel_at(data, k) for k in SAMPLE_KEYS}
    extra = [k for k in range(KEYS) if k not in SAMPLE_KEYS][:3]
    return {
        "out": out_rel,
        "profile_active": data["profile_active"],
        "key_mode_nonzero": nonzero,
        "key_mode_0x87_indices": hits_87,
        "samples": samples,
        "other_samples": {str(k): travel_at(data, k) for k in extra},
        "errors": data["errors"],
        "scale_assumed": True,
    }


def default_out() -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(ROOT, "backups", f"dump_{stamp}.json")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Read-only TAC75 HE magnetism dump")
    parser.add_argument("--out", default=None, help="output JSON path")
    args = parser.parse_args(argv)
    out_path = args.out or default_out()
    try:
        with AkkoDevice() as dev:
            data = collect(dev)
    except Exception as exc:
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}, indent=2))
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"key_mode": data["subs"].get("0x07", {}).get("raw"), **data}, f, indent=2)
    rel = os.path.relpath(os.path.abspath(out_path), ROOT)
    print(json.dumps(summarize(data, rel), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
