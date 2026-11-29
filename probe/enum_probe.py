"""Enumerate HID interfaces for Akko TAC75 HE (VID 0x3151, PID 0x502D). Read-only."""
import json
import os
import sys

import hid

VID = 0x3151
PID = 0x502D
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "enum.json")


def main() -> int:
    entries = []
    for d in hid.enumerate(VID, PID):
        entries.append({
            "vendor_id": d["vendor_id"],
            "product_id": d["product_id"],
            "interface_number": d["interface_number"],
            "usage_page": d["usage_page"],
            "usage": d["usage"],
            "path": d["path"].decode("ascii", "replace") if isinstance(d["path"], bytes) else d["path"],
        })
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
    print(f"interfaces found: {len(entries)}")
    for e in entries:
        print(f"if={e['interface_number']} up=0x{e['usage_page']:04X} u=0x{e['usage']:02X}")
    print(f"wrote {OUT}")
    return 0 if entries else 1


if __name__ == "__main__":
    sys.exit(main())
