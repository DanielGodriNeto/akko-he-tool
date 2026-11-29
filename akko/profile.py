"""Active profile switch for the Akko TAC75 HE (SET 0x04 and GET 0x84 only).

Same effect as Fn+F9 / Fn+F10. Only profiles 0 and 1 are accepted.
Frame layout (Bit7 checksum, see docs/PROTOCOL.md section 3.2):
    [0x04, profile, 0, 0, 0, 0, 0, checksum]
"""

from __future__ import annotations

import time

from akko.hid import REPORT_BODY_LEN, REPORT_ID, AkkoDevice, checksum

CMD_SET_PROFILE = 0x04
ALLOWED_PROFILES = frozenset({0, 1})
SETTLE_S = 0.2


def build_set_profile_frame(profile: int) -> bytes:
    """Build the 65-byte SET_PROFILE feature report. Refuses profiles other than 0 or 1."""
    if isinstance(profile, bool) or profile not in ALLOWED_PROFILES:
        raise ValueError(f"profile {profile!r} refused; only 0 and 1 are allowed")
    body = bytearray(REPORT_BODY_LEN)
    body[0] = CMD_SET_PROFILE
    body[1] = profile
    body[7] = checksum(body)
    return bytes([REPORT_ID]) + bytes(body)


def get_active_profile() -> int:
    with AkkoDevice() as dev:
        return dev.get_profile()


def set_active_profile(profile: int) -> int:
    """Send SET 0x04, wait, read GET 0x84 back. Raises if the keyboard does not confirm."""
    frame = build_set_profile_frame(profile)
    with AkkoDevice() as dev:
        dev.send_feature(frame)
        time.sleep(SETTLE_S)
        confirmed = dev.get_profile()
    if confirmed != profile:
        raise RuntimeError(f"profile not confirmed: asked {profile}, GET 0x84 returned {confirmed}")
    return confirmed
