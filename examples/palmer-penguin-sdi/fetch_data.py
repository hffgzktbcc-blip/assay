#!/usr/bin/env python3
"""Fetch the Palmer penguins raw data for the Gorman et al. (2014) SDI check into ./data.

The data is not stored in this repository. It is penguins_raw.csv from the palmerpenguins
package (CC0 1.0), at the pinned commit below, 53,098 bytes: the PAL-LTER morphometric and
clutch observations behind Gorman, Williams & Fraser, PLoS ONE 9(3): e90081 (2014).
The download is refused unless its size and SHA-256 match the pins below, so a changed or
truncated file fails here, not inside check.py.

Usage: python3 fetch_data.py [--from-file penguins_raw.csv]
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

COMMIT = '8957207b78d6ccd1b4654a9dd9c9041b657478ab'
URL = ('https://raw.githubusercontent.com/allisonhorst/palmerpenguins/'
       + COMMIT + '/inst/extdata/penguins_raw.csv')
SIZE = 53098
SHA256 = '144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd'

DEST = Path(__file__).resolve().parent / 'data' / 'penguins_raw.csv'


def verify(blob):
    """Return None if the bytes are the pinned file, else the reason they are not."""
    if len(blob) != SIZE:
        return 'size %d != pinned %d' % (len(blob), SIZE)
    got = hashlib.sha256(blob).hexdigest()
    if got != SHA256:
        return 'sha256 %s != pinned %s' % (got, SHA256)
    return None


def main(argv):
    if len(argv) == 2 and argv[0] == '--from-file':
        blob = Path(argv[1]).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=120) as r:
            blob = r.read()
    problem = verify(blob)
    if problem:
        print('REFUSED: %s' % problem, file=sys.stderr)
        return 1
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_bytes(blob)
    print('fetched penguins_raw.csv: %d bytes, sha256 ok' % len(blob))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
