#!/usr/bin/env python3
"""Fetch fit_window.csv (the XO-3 TESS fit window) and check its SHA-256.

The data is not stored in this repository. It is the 864-point window around one transit in
TESS Sector 19 (SPOC, PDCSAP flux, normalised), published in ounce-artifacts. The URL names a
fixed commit and the file is refused unless its SHA-256 matches, so a changed or missing
copy fails here rather than inside the guest.

Usage: python3 checks/2202.03401-fit/fetch_input.py
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

COMMIT = "d621ca9b71475d7dd57da0f278cf1671e9915e03"
URL = ("https://raw.githubusercontent.com/hffgzktbcc-blip/ounce-artifacts/"
       f"{COMMIT}/papers/2202.03401/2026-12-12/fit_window.csv")
SHA256 = "cfdf87241e904d4f5f021e98f95b48eff3cd5dbc56e63d039854703ea32db10d"
DEST = Path(__file__).resolve().parent / "fit_window.csv"


def main() -> int:
    if DEST.is_file() and hashlib.sha256(DEST.read_bytes()).hexdigest() == SHA256:
        print(f"already present, hash ok: {DEST.name}")
        return 0
    with urllib.request.urlopen(URL, timeout=60) as r:
        data = r.read()
    got = hashlib.sha256(data).hexdigest()
    if got != SHA256:
        print(f"REFUSED: sha256 {got} != pinned {SHA256}", file=sys.stderr)
        return 1
    DEST.write_bytes(data)
    print(f"fetched {DEST.name}: {len(data)} bytes, sha256 ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
