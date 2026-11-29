"""Read-only probe: send GET 0xE5 (KEY_MODE, profile 0) per candidate interface.

Only ever sends the GET 0xE5 frame. No SET, no 0x65/0x0A, no firmware commands.
Frame per docs PROTOCOL.md 3.1/3.2/4.3: [0xE5, 0x07, 0x01, profile, 0,0,0, checksum],
checksum = 255 - (sum(bytes 0..6) & 0xFF), 64-byte report, prefixed by report ID 0x00.
"""
import json
import os
import sys
import time

import hid

VID = 0x3151
PID = 0x502D
SUB_CMD_KEY_MODE = 0x07
PROFILE = 0x00
TIMEOUT_MS = 1000
HERE = os.path.dirname(os.path.abspath(__file__))
ENUM_JSON = os.path.join(HERE, "out", "enum.json")
OUT_JSON = os.path.join(HERE, "out", "probe_result.json")


def build_get_frame() -> bytes:
    body = bytearray(64)
    body[0:7] = bytes([0xE5, SUB_CMD_KEY_MODE, 0x01, PROFILE, 0, 0, 0])
    body[7] = (255 - (sum(body[0:7]) & 0xFF)) & 0xFF
    return bytes([0x00]) + bytes(body)  # report ID 0 + 64 bytes = 65


def candidates() -> list[dict]:
    with open(ENUM_JSON, encoding="utf-8") as f:
        entries = json.load(f)
    picked = [e for e in entries if e["usage_page"] >= 0xFF00 or e["interface_number"] in (1, 2)]
    seen: set[str] = set()
    out = []
    for e in picked:
        if e["path"] not in seen:
            seen.add(e["path"])
            out.append(e)
    return out


def attempt(entry: dict, method: str) -> dict:
    frame = build_get_frame()
    result: dict = {"interface_number": entry["interface_number"],
                    "usage_page": entry["usage_page"], "usage": entry["usage"],
                    "method": method, "ok": False, "response_hex": None,
                    "response_len": None, "error": None,
                    "sent": {"report_id": frame[0], "len": len(frame),
                             "checksum_byte8": frame[8], "hex": frame.hex()}}
    dev = hid.device()
    try:
        dev.open_path(entry["path"].encode("ascii") if isinstance(entry["path"], str) else entry["path"])
        dev.set_nonblocking(1)
        if method == "feature":
            dev.send_feature_report(frame)
            time.sleep(0.05)
            resp = dev.get_feature_report(0, 65)
        elif method == "output":
            dev.write(frame)
            resp = None
            deadline = time.time() + TIMEOUT_MS / 1000
            while time.time() < deadline and not resp:
                resp = dev.read(64, TIMEOUT_MS)
        else:
            raise ValueError(f"unknown method {method}")
        if resp:
            result["ok"] = True
            result["response_len"] = len(resp)
            result["response_hex"] = bytes(resp).hex()
    except Exception as exc:  # isolate each attempt
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            dev.close()
        except Exception:
            pass
    return result


def main() -> int:
    if not os.path.exists(ENUM_JSON):
        print("run enum_probe.py first")
        return 1
    results = []
    for entry in candidates():
        for method in ("feature", "output"):
            r = attempt(entry, method)
            results.append(r)
            state = "RESPONDED" if r["ok"] else f"no response ({r['error']})"
            print(f"if={r['interface_number']} method={method}: {state}")
    # Repeat the same GET twice on each responding path to see whether the reply changes.
    repeats = []
    for r in [x for x in results if x["ok"]]:
        entry = next(e for e in candidates() if e["interface_number"] == r["interface_number"])
        for i in range(2):
            rep = attempt(entry, r["method"])
            rep["repeat_index"] = i + 1
            repeats.append(rep)
            print(f"repeat if={rep['interface_number']} method={rep['method']} #{i + 1}: "
                  f"{'RESPONDED' if rep['ok'] else rep['error']}")
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    summary = {"command": "GET 0xE5 sub 0x07 profile 0", "timeout_ms": TIMEOUT_MS,
               "any_responded": any(r["ok"] for r in results), "attempts": results,
               "repeats": repeats}
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"any_responded={summary['any_responded']} wrote {OUT_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
