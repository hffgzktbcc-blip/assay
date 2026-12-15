#!/usr/bin/env python3
"""Fetch the authors' TTV/ directory for arXiv:2610.19328 into ./repo at a pinned commit.

The data is not stored in this repository. It is github.com/bluecloud135/TTV_JWST_paper (MIT),
commit e628cc3978b3c237932b3e0a7b890768a285554e, sparse-checked-out to TTV/ only (~1.6 GB).
A git commit id is a hash of the whole tree, so checking that HEAD equals the pin checks every file.

Usage: python3 checks/paper-2610.19328/fetch_repo.py
"""
import subprocess
import sys
from pathlib import Path

URL = "https://github.com/bluecloud135/TTV_JWST_paper"
COMMIT = "e628cc3978b3c237932b3e0a7b890768a285554e"
DEST = Path(__file__).resolve().parent / "repo"


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(DEST), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def main() -> int:
    if not DEST.is_dir():
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", URL, str(DEST)],
                       check=True)
    git("sparse-checkout", "init", "--cone")
    git("sparse-checkout", "set", "TTV")
    git("checkout", "-q", COMMIT)
    head = git("rev-parse", "HEAD")
    if head != COMMIT:
        print(f"REFUSED: HEAD {head} != pinned {COMMIT}", file=sys.stderr)
        return 1
    print(f"repo at pinned commit {COMMIT[:7]}, TTV/ checked out")
    return 0


if __name__ == "__main__":
    sys.exit(main())
