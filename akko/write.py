"""Guarded SET 0x65 writer for u16 travel tables (subs 0, 1, 2, 3, 6 only).

Simple packet, one key per frame:
    [0x65, sub, 0, key_index, is_last, 0, 0, checksum, value_lo, value_hi]
Only the subs and key range below are accepted. Key mode, snap and other subs are not implemented.
"""

from __future__ import annotations

from akko.hid import REPORT_BODY_LEN, REPORT_ID, AkkoDevice, checksum

CMD_SET_MAGNETISM = 0x65
ALLOWED_SUBS = frozenset({0x00, 0x01, 0x02, 0x03, 0x06})
MAX_KEY_INDEX = 127
MAX_U16 = 0xFFFF


def build_set_u16_frame(sub: int, key_index: int, raw_value: int, is_last: bool = True) -> bytes:
    """Build the 65-byte SET 0x65 feature report. Refuses anything outside the allowed scope."""
    if isinstance(sub, bool) or sub not in ALLOWED_SUBS:
        raise ValueError(f"sub {sub!r} refused; only {sorted(ALLOWED_SUBS)} are allowed")
    if isinstance(key_index, bool) or not 0 <= key_index <= MAX_KEY_INDEX:
        raise ValueError(f"key_index {key_index!r} refused; must be 0..{MAX_KEY_INDEX}")
    if isinstance(raw_value, bool) or not 0 <= raw_value <= MAX_U16:
        raise ValueError(f"raw_value {raw_value!r} refused; must be 0..{MAX_U16}")
    body = bytearray(REPORT_BODY_LEN)
    body[0] = CMD_SET_MAGNETISM
    body[1] = sub
    body[3] = key_index
    body[4] = 1 if is_last else 0
    body[8] = raw_value & 0xFF
    body[9] = raw_value >> 8
    body[7] = checksum(body)
    return bytes([REPORT_ID]) + bytes(body)


def set_u16(sub: int, key_index: int, raw_value: int, is_last: bool = True) -> None:
    """Send one SET 0x65 frame. The caller reads back with GET to confirm."""
    frame = build_set_u16_frame(sub, key_index, raw_value, is_last)
    with AkkoDevice() as dev:
        dev.send_feature(frame)
