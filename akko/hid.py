"""Read-only HID access for the Akko TAC75 HE (VID 3151, PID 502D).

Only GET commands are allowed: 0x84 (active profile) and 0xE5 (magnetism).
Frames go out as feature reports, report ID 0, 64-byte body.
"""

from __future__ import annotations

import time

import hid

VID = 0x3151
PID = 0x502D
VENDOR_USAGE_PAGE = 0xFFFF
VENDOR_USAGE = 0x02
REPORT_ID = 0x00
REPORT_BODY_LEN = 64
REPORT_LEN = REPORT_BODY_LEN + 1
CMD_GET_PROFILE = 0x84
CMD_GET_MAGNETISM = 0xE5
ALLOWED_CMDS = frozenset({CMD_GET_PROFILE, CMD_GET_MAGNETISM})
SET_TO_GET_DELAY_S = 0.01


def checksum(body: bytes | bytearray) -> int:
    """Bit7 checksum: 255 - (sum of bytes 0..6), stored at byte 7."""
    return (255 - (sum(body[:7]) & 0xFF)) & 0xFF


def build_frame(cmd: int, args: bytes = b"") -> bytes:
    """Build the 65-byte feature report for a read-only command."""
    if cmd not in ALLOWED_CMDS:
        raise PermissionError(f"command 0x{cmd:02X} is not allowed (read-only tool)")
    if len(args) > 6:
        raise ValueError("args must fit bytes 1..6")
    body = bytearray(REPORT_BODY_LEN)
    body[0] = cmd
    body[1 : 1 + len(args)] = args
    body[7] = checksum(body)
    return bytes([REPORT_ID]) + bytes(body)


def magnetism_args(sub: int, page: int) -> bytes:
    """Args for GET 0xE5: [sub, 0x01, page]. Byte 3 of the frame is the page."""
    return bytes([sub, 0x01, page])


def find_vendor_path() -> bytes:
    for dev in hid.enumerate(VID, PID):
        if dev["usage_page"] == VENDOR_USAGE_PAGE and dev["usage"] == VENDOR_USAGE:
            return dev["path"]
    raise RuntimeError("vendor interface (usage 0xFFFF/0x02) not found; close Akko driver")


class AkkoDevice:
    """Context manager around one open vendor HID interface."""

    def __init__(self) -> None:
        self._dev = hid.device()

    def __enter__(self) -> "AkkoDevice":
        self._dev.open_path(find_vendor_path())
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._dev.close()

    def send_feature(self, frame: bytes) -> None:
        self._dev.send_feature_report(frame)

    def read_payload(self) -> bytes:
        """Return the 64-byte payload, dropping the report ID byte if present."""
        raw = bytes(self._dev.get_feature_report(REPORT_ID, REPORT_LEN))
        return raw[1:] if len(raw) == REPORT_LEN else raw

    def query(self, cmd: int, args: bytes = b"") -> bytes:
        self.send_feature(build_frame(cmd, args))
        time.sleep(SET_TO_GET_DELAY_S)
        return self.read_payload()

    def get_profile(self) -> int:
        payload = self.query(CMD_GET_PROFILE)
        if payload[0] != CMD_GET_PROFILE:
            raise ValueError(f"profile echo mismatch: got 0x{payload[0]:02X}")
        return payload[1]

    def get_magnetism(self, sub: int, page: int) -> bytes:
        return self.query(CMD_GET_MAGNETISM, magnetism_args(sub, page))
