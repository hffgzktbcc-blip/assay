#!/usr/bin/env python3
"""Fetch the COBE/FIRAS CMB monopole spectrum into ./data and verify it.

The data is not stored in this repository. It is the 43-row monopole spectrum
(Table 4 of Fixsen et al. 1996, ApJ 473, 576) published by NASA LAMBDA as
firas_monopole_spec_v1.txt. The download is refused unless its size and SHA-256
match the pins below, so a changed or truncated file fails here, not in check.py.

Usage: python3 checks/paper-firas-1996/fetch_data.py [--from-file FILE]
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = ("https://lambda.gsfc.nasa.gov/data/cobe/firas/monopole_spec/"
       "firas_monopole_spec_v1.txt")
SIZE = 2388
SHA256 = "df793c3dca09ebfa7dbc5aa0ec1951daa8884431bc30eff28a710d7516cf50fa"
NAME = "firas_monopole_spec_v1.txt"
DEST = Path(__file__).resolve().parent / "data"


def verify(blob: bytes) -> str | None:
    """Return None if the bytes are the pinned file, else the reason they are not."""
    if len(blob) != SIZE:
        return "size %d != pinned %d" % (len(blob), SIZE)
    got = hashlib.sha256(blob).hexdigest()
    if got != SHA256:
        return "sha256 %s != pinned %s" % (got, SHA256)
    return None


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--from-file":
        blob = Path(argv[2]).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=60) as r:
            blob = r.read()
    problem = verify(blob)
    if problem:
        print("REFUSED: %s" % problem, file=sys.stderr)
        return 1
    DEST.mkdir(exist_ok=True)
    (DEST / NAME).write_bytes(blob)
    print("fetched %s into %s/, sha256 ok" % (NAME, DEST.name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
