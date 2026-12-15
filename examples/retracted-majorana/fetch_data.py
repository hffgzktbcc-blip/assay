#!/usr/bin/env python3
"""Fetch the authors' data release for the retracted Majorana paper into ./data.

The data is not stored in this repository. It is Quantized_Majorana_Conductance.zip from
Zenodo record 4545577 (Zhang et al., CC-BY-4.0, 183,808,996 bytes). The download is
refused unless its size, SHA-256 and MD5 match the pins below, so a changed or truncated
file fails here, not inside check.py. Only the files check.py reads are extracted, and
each extracted file is refused unless its own SHA-256 matches.

Usage: python3 fetch_data.py [--from-zip Quantized_Majorana_Conductance.zip]
"""
import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = 'https://zenodo.org/records/4545577/files/Quantized_Majorana_Conductance.zip'
SIZE = 183808996
SHA256 = '8c3ad28a6e9bc8cdee61e1c8a9224fdbcd32d473bed2e9afba67b6f7d3cc6b3d'
MD5 = '0cea5b17f86a49b7dd994d3443f23108'   # the value Zenodo publishes

ROOT = 'Quantized_Majorana_Conductance/'
EXTRACT = {
    'Raw_data/Fig_2a_raw.txt': 'd30166f24474670a5722f9f40078a0258bc277d7418f8837e5555f19874b8ac1',
    'Raw_data/Fig_1b_raw.txt': '39fe92faa54ae5bbaf3d306c4a7866b3fd7f0479a929a3f4e3c3d0d011a23e58',
    'Raw_data/Extended_Data_Fig_4b_raw.txt': 'd4c679baf6f70b00e25095e3565efcc24d0751d8874cdb00e6eb7f2d17e8e176',
    'Raw_data/Unpublished_DeviceA_Tunnel-gate_raw.txt': '3998de12796d82ac606e0c40891654d9271b4aacb916a9a8096cf34aac16c8c5',
    'Raw_data/Note_for_raw_data.xlsx': '7b5334617d5c8884321b1132f56aa7ab07f3c8f5026d05502c204d937e213835',
    'Processed_data/Fig_2a.txt': 'd457b2f51219d5a7938fba6dbcccce704d74361c7bdfcea65648d00a053272b9',
    # the authors' method code, kept for reading, not read by check.py
    'recalibrate_data.py': '1c5e31a7a1900a92c36d9532a384f1d0352722337e67b3f7c3b662d63df83615',
    'lockin_mapping_functions.py': '779880d2e56f850793117ff12d88dc7faec54104172fc4e058268d3de7ed5e23',
}

DEST = Path(__file__).resolve().parent / 'data'


def verify(blob):
    """Return None if the bytes are the pinned archive, else the reason they are not."""
    if len(blob) != SIZE:
        return 'size %d != pinned %d' % (len(blob), SIZE)
    got = hashlib.sha256(blob).hexdigest()
    if got != SHA256:
        return 'sha256 %s != pinned %s' % (got, SHA256)
    if hashlib.md5(blob).hexdigest() != MD5:
        return 'md5 does not match the value Zenodo publishes'
    return None


def main(argv):
    if len(argv) == 2 and argv[0] == '--from-zip':
        blob = Path(argv[1]).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=600) as r:
            blob = r.read()
    problem = verify(blob)
    if problem:
        print('REFUSED: %s' % problem, file=sys.stderr)
        return 1
    DEST.mkdir(exist_ok=True)
    tmp = DEST / 'archive.zip'
    tmp.write_bytes(blob)
    try:
        with zipfile.ZipFile(tmp) as z:
            for name, pinned in EXTRACT.items():
                member = ROOT + name
                data = z.read(member)
                got = hashlib.sha256(data).hexdigest()
                if got != pinned:
                    print('REFUSED: %s sha256 %s != pinned %s' % (name, got, pinned),
                          file=sys.stderr)
                    return 1
                out = DEST / ROOT / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
    finally:
        tmp.unlink()
    print('fetched %d files into data/%s, archive sha256 ok' % (len(EXTRACT), ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
