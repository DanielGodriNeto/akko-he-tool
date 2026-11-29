"""Read-only dump of TAC75 HE magnetism tables (GET 0x84 and GET 0xE5 only)."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from typing import cast

from akko.hid import AkkoDevice
from akko.mm import raw_to_mm
from akko.profile_model import FIELD_SUB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = 128
PAGE_GAP_S = 0.02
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
    return record


def _to_mm(values: list[object]) -> list[object]:
    def conv(v: object) -> object:
        if isinstance(v, list):
            return [conv(x) for x in v]
        assert isinstance(v, int)
        return raw_to_mm(v)

    return [conv(v) for v in values]


def collect(dev: AkkoDevice) -> dict[str, object]:
    subs: dict[str, object] = {}
    errors: dict[str, str] = {}
    profile_active: int | None
    try:
        profile_active = dev.get_profile()
    except Exception as exc:  # keep going: profile is optional
        profile_active = None
        errors["profile"] = f"{type(exc).__name__}: {exc}"
    for sub in SUBS:
        try:
            raw, frames = read_sub(dev, sub)
            subs[f"0x{sub:02X}"] = sub_record(sub, raw, frames)
        except Exception as exc:  # one bad sub must not stop the dump
            errors[f"0x{sub:02X}"] = f"{type(exc).__name__}: {exc}"
    return {"profile_active": profile_active, "subs": subs, "errors": errors}


def key_table(data: dict[str, object]) -> dict[str, dict[str, float | None]]:
    """One row per key index with the four profile fields in mm (None if that sub failed)."""
    subs = cast("dict[str, dict[str, object]]", data["subs"])
    table: dict[str, dict[str, float | None]] = {}
    for key in range(KEYS):
        row: dict[str, float | None] = {}
        for field, sub in FIELD_SUB.items():
            rec = subs.get(f"0x{sub:02X}")
            row[field] = None if rec is None else cast("list[float]", rec["mm"])[key]
        table[str(key)] = row
    return table


def write_dump(data: dict[str, object], out_path: str) -> None:
    subs = cast("dict[str, dict[str, object]]", data["subs"])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"key_mode": subs.get("0x07", {}).get("raw"), **data}, f, indent=2)


def default_out() -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(ROOT, "backups", f"dump_{stamp}.json")
