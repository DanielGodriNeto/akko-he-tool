"""Smoke test for GET frame building and checksum. No hardware needed.

Run: python tests/test_hid_frames.py   (or pytest tests)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from akko.hid import ALLOWED_CMDS, CMD_GET_MAGNETISM, CMD_GET_PROFILE, build_frame, checksum  # noqa: E402
from akko.profile import build_set_profile_frame  # noqa: E402
from akko.write import build_set_u16_frame  # noqa: E402


def test_checksum_known_case() -> None:
    # Known sent frame: e5 07 01 00 00 00 00 12
    assert checksum(bytes([0xE5, 0x07, 0x01, 0, 0, 0, 0, 0])) == 0x12


def test_magnetism_frame_known_case() -> None:
    frame = build_frame(CMD_GET_MAGNETISM, bytes([0x07, 0x01, 0x00]))
    assert len(frame) == 65
    assert frame[0] == 0x00  # report ID
    assert frame[1:9] == bytes.fromhex("e507010000000012")


def test_page_goes_in_byte_3() -> None:
    frame = build_frame(CMD_GET_MAGNETISM, bytes([0x00, 0x01, 0x02]))
    assert frame[1 + 3] == 0x02
    assert frame[1 + 7] == checksum(frame[1:])


def test_profile_frame() -> None:
    frame = build_frame(CMD_GET_PROFILE)
    assert frame[1] == 0x84
    assert frame[1 + 7] == 255 - 0x84


def test_set_profile_1_frame_checksum() -> None:
    # Body 04 01 00 00 00 00 00 -> sum 5 -> checksum 255 - 5 = 0xFA
    frame = build_set_profile_frame(1)
    assert len(frame) == 65
    assert frame[0] == 0x00  # report ID
    assert frame[1:9] == bytes.fromhex("04010000000000fa")


def test_set_profile_refuses_other_values() -> None:
    for bad in (2, 3, -1, True):
        try:
            build_set_profile_frame(bad)
        except ValueError:
            continue
        raise AssertionError(f"profile {bad!r} was not refused")


def test_set_u16_frame_sub0_key40_value60() -> None:
    # Body 65 00 00 28 01 00 00 cs 3c 00 -> sum(0..6) = 142 -> checksum 113 = 0x71
    frame = build_set_u16_frame(0, 40, 60)
    assert len(frame) == 65
    assert frame[0] == 0x00  # report ID
    assert frame[1:11] == bytes.fromhex("65000028010000713c00")
    assert frame[1 + 7] == checksum(frame[1:])


def test_set_u16_refuses_out_of_scope() -> None:
    bad_args = (
        (7, 40, 60),  # key mode
        (9, 40, 60),  # snap
        (11, 40, 60),
        (0, 128, 60),
        (0, -1, 60),
        (0, 40, 65536),
        (0, 40, -1),
        (True, 40, 60),
    )
    for sub, key, value in bad_args:
        try:
            build_set_u16_frame(sub, key, value)
        except ValueError:
            continue
        raise AssertionError(f"set_u16({sub!r}, {key!r}, {value!r}) was not refused")


def test_only_get_commands_allowed() -> None:
    assert ALLOWED_CMDS == {0x84, 0xE5}
    for bad in (0x65, 0x0A, 0x04):
        try:
            build_frame(bad)
        except PermissionError:
            continue
        raise AssertionError(f"command 0x{bad:02X} was not refused")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"ok {name}")
    print("all passed")
