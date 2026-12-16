#!/usr/bin/env python3
"""Fetch Zachary's karate club network into ./data and verify it.

The data is not stored in this repository. It is the karate club friendship
network of W. W. Zachary (1977), distributed by M. E. J. Newman as
karate.zip (karate.gml inside). The download is refused unless the size and
SHA-256 of both the zip and the extracted GML match the pins below, so a
changed or truncated file fails here, not in check.py.

Usage: python3 checks/paper-karate-2006/fetch_data.py [--from-file FILE]
"""
from __future__ import annotations

import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "http://www-personal.umich.edu/~mejn/netdata/karate.zip"
# The site redirects to public.websites.umich.edu, which answers 403 to
# urllib's default user agent; a plain descriptive one is accepted.
HEADERS = {"User-Agent": "assay/0.1 (science receipt)"}
ZIP_SIZE = 970
ZIP_SHA256 = "e182d7fabbd44f3c75d307c1cf5259f0c4506954d63c37b9f30e629c78c578f6"
NAME = "karate.gml"
GML_SIZE = 4194
GML_SHA256 = "f05e321c94b00a5cceab44671a65c34632aac7b152479ba619354be149ba8beb"
DEST = Path(__file__).resolve().parent / "data"


def verify(blob: bytes) -> str | None:
    """Return None if the bytes are the pinned zip, else the reason they are not."""
    if len(blob) != ZIP_SIZE:
        return "zip size %d != pinned %d" % (len(blob), ZIP_SIZE)
    got = hashlib.sha256(blob).hexdigest()
    if got != ZIP_SHA256:
        return "zip sha256 %s != pinned %s" % (got, ZIP_SHA256)
    return None


def verify_gml(blob: bytes) -> str | None:
    """Return None if the bytes are the pinned GML, else the reason they are not."""
    if len(blob) != GML_SIZE:
        return "gml size %d != pinned %d" % (len(blob), GML_SIZE)
    got = hashlib.sha256(blob).hexdigest()
    if got != GML_SHA256:
        return "gml sha256 %s != pinned %s" % (got, GML_SHA256)
    return None


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--from-file":
        blob = Path(argv[2]).read_bytes()
    else:
        request = urllib.request.Request(URL, headers=HEADERS)
        with urllib.request.urlopen(request, timeout=60) as r:
            blob = r.read()
    problem = verify(blob)
    if problem:
        print("REFUSED: %s" % problem, file=sys.stderr)
        return 1
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        gml = z.read(NAME)
    problem = verify_gml(gml)
    if problem:
        print("REFUSED: %s" % problem, file=sys.stderr)
        return 1
    DEST.mkdir(exist_ok=True)
    (DEST / NAME).write_bytes(gml)
    print("fetched %s into %s/, sha256 ok" % (NAME, DEST.name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
