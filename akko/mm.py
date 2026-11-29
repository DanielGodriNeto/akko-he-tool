"""Millimetre <-> raw conversion. 1 raw = 0.005 mm (so mm -> raw = round(mm / 0.005))."""

from __future__ import annotations

import math

STEP_MM = 0.005
RAW_MIN = 0
RAW_MAX = 0xFFFF


def mm_to_raw(mm: float) -> int:
    """Convert millimetres to a raw u16. Refuses non-numbers, NaN, inf and out-of-range values."""
    if isinstance(mm, bool) or not isinstance(mm, (int, float)) or not math.isfinite(mm):
        raise ValueError(f"mm {mm!r} refused; must be a finite number")
    raw = round(mm / STEP_MM)
    if not RAW_MIN <= raw <= RAW_MAX:
        raise ValueError(f"mm {mm!r} refused; must be 0..{RAW_MAX * STEP_MM:.3f} mm")
    return raw


def raw_to_mm(raw: int) -> float:
    return round(raw * STEP_MM, 3)
