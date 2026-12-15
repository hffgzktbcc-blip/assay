#!/usr/bin/env python3
"""Fetch the released sweep-output data for arXiv:2605.19850 into ./data and check it.

The data is not stored in this repository. It is bundle.zip from Zenodo record 20370326
(Jankovic 2026, MIT licence, 13,287,717 bytes). The download is refused unless its SHA-256 and
MD5 match the pins below, so a changed or truncated file fails here, not inside check.py.
manifest.jsonl (47 MB, not read by the check) is skipped; the other files are extracted.

Usage: python3 checks/paper-2605.19850/fetch_data.py [--from-zip bundle.zip]
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://zenodo.org/records/20370326/files/bundle.zip"
SIZE = 13287717
SHA256 = "4f0f613d3ce3516864d5ea5c56c678628ec9bd1d4a1aff03143a2f045d6c82c4"
MD5 = "76bd0e23901eecaade928fd6feac4705"  # the value Zenodo publishes
SKIP = {"manifest.jsonl"}
DEST = Path(__file__).resolve().parent / "data"


def verify(blob: bytes) -> str | None:
    """Return None if the bytes are the pinned bundle, else the reason they are not."""
    if len(blob) != SIZE:
        return f"size {len(blob)} != pinned {SIZE}"
    got = hashlib.sha256(blob).hexdigest()
    if got != SHA256:
        return f"sha256 {got} != pinned {SHA256}"
    if hashlib.md5(blob).hexdigest() != MD5:
        return "md5 does not match the value Zenodo publishes"
    return None


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--from-zip":
        blob = Path(argv[2]).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=120) as r:
            blob = r.read()
    problem = verify(blob)
    if problem:
        print(f"REFUSED: {problem}", file=sys.stderr)
        return 1
    DEST.mkdir(exist_ok=True)
    tmp = DEST / "bundle.zip"
    tmp.write_bytes(blob)
    try:
        with zipfile.ZipFile(tmp) as z:
            names = [n for n in z.namelist() if n not in SKIP and "/" not in n]
            for n in names:
                (DEST / n).write_bytes(z.read(n))
    finally:
        tmp.unlink()
    print(f"fetched {len(names)} files into {DEST.name}/, bundle sha256 ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
