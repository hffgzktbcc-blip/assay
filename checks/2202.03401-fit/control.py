#!/usr/bin/env python3
"""Must-fail control for the 2202.03401-fit machine check.

The check's claim is narrow: the same fit script on the same pinned input
prints the same stdout bytes on the Docker arm64 and ounce-core targets, so
assay.cli.compare reports MATCH. A comparison that never says NO MATCH is
not evidence. This control runs the shipped fit_guest.py on the real pinned
window and on a known-wrong copy (row 1 flux scaled by 1.01), records one
receipt per run, and asks assay.cli.compare to judge them:

  positive control   pinned vs pinned       -> MATCH
  must-fail control  pinned vs wrong input  -> NO MATCH

The control compares each printout with the `input_sha256` fingerprint line
left out, so it only flips when a fitted number (or another printed value)
moves, not merely because the input file changed. A change that only alters
the fingerprint must leave the comparison at MATCH and the control FLIP FAILED.

It runs on the host interpreter (numpy and scipy required); it does not run
the docker or ounce-core targets and makes no science claim.

Usage: python3 checks/2202.03401-fit/control.py
Exit 0 when the control flips (pinned matches, known-wrong input fails).
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CHECK_DIR = Path(__file__).resolve().parent
ROOT = CHECK_DIR.parents[1]
sys.path.insert(0, str(ROOT))

from assay.cli import compare  # noqa: E402

SCRIPT = CHECK_DIR / "fit_guest.py"
PINNED = CHECK_DIR / "fit_window.csv"
CHECK_ID = "2202.03401-fit"


def _load_fetch():
    spec = importlib.util.spec_from_file_location("fetch_input", CHECK_DIR / "fetch_input.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(csv_path: Path) -> bytes:
    proc = subprocess.run([sys.executable, str(SCRIPT), str(csv_path)],
                          cwd=str(CHECK_DIR), capture_output=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"fit_guest.py exited {proc.returncode}: "
                           f"{proc.stderr.decode(errors='replace')[-400:]}")
    return proc.stdout


def _comparison_bytes(stdout: bytes) -> bytes:
    """Printout without the input-file fingerprint line.

    The `input_sha256=` line records the input file's hash. Leaving it out
    means the must-fail control can only flip on a changed printed value,
    not on a changed input file with the same fit numbers.
    """
    kept = [line for line in stdout.splitlines(keepends=True)
            if not line.startswith(b"input_sha256=")]
    return b"".join(kept)


def _receipt(base: Path, target: str, stdout: bytes) -> None:
    rdir = base / "receipts" / CHECK_ID
    rdir.mkdir(parents=True, exist_ok=True)
    rec = {
        "check": CHECK_ID,
        "target": target,
        "exit": 0,
        "timed_out": False,
        "stdout_sha256": hashlib.sha256(_comparison_bytes(stdout)).hexdigest(),
    }
    (rdir / f"{target}-1.json").write_text(json.dumps(rec, indent=2))


def run_control(wrong_csv=None) -> int:
    fetch = _load_fetch()
    if not PINNED.is_file():
        print(f"missing input: {PINNED.name}; run python3 checks/{CHECK_ID}/fetch_input.py first",
              file=sys.stderr)
        return 2
    pinned_bytes = PINNED.read_bytes()
    pinned_sha = hashlib.sha256(pinned_bytes).hexdigest()
    if pinned_sha != fetch.SHA256:
        print(f"REFUSED: {PINNED.name} sha256 {pinned_sha} != pinned {fetch.SHA256}",
              file=sys.stderr)
        return 2
    print(f"pinned input: {PINNED.name} {len(pinned_bytes)} bytes sha256 {pinned_sha}")

    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        if wrong_csv is None:
            lines = pinned_bytes.decode().splitlines()
            t, flux = lines[1].split(",")
            wrong_lines = list(lines)
            wrong_lines[1] = f"{t},{float(flux) * 1.01:.15e}"
            wrong_csv = tmp / "fit_window_wrong.csv"
            wrong_csv.write_text("\n".join(wrong_lines) + "\n")
            wrong_label = "row 1 flux x 1.01"
        else:
            wrong_csv = Path(wrong_csv)
            wrong_label = f"supplied file {wrong_csv.name}"
        wrong_sha = hashlib.sha256(wrong_csv.read_bytes()).hexdigest()
        assert wrong_sha != pinned_sha
        print(f"known-wrong input: {wrong_label} sha256 {wrong_sha}")

        pinned_out = _run(PINNED)
        pinned_out_2 = _run(PINNED)
        wrong_out = _run(wrong_csv)
        for name, out in (("pinned", pinned_out), ("wrong input", wrong_out)):
            print(f"{name} run: exit 0 compared stdout sha256 "
                  f"{hashlib.sha256(_comparison_bytes(out)).hexdigest()}")

        base = tmp / "base"
        _receipt(base, "pinned_a", pinned_out)
        _receipt(base, "pinned_b", pinned_out_2)
        _receipt(base, "wrong", wrong_out)

        ok_pos, why_pos = compare(CHECK_ID, ["pinned_b", "pinned_a"], base, check_provenance=False)
        print(f"positive control (pinned vs pinned): "
              f"{'MATCH' if ok_pos else 'NO MATCH'}: {why_pos}")
        ok_neg, why_neg = compare(CHECK_ID, ["wrong", "pinned_a"], base, check_provenance=False)
        print(f"must-fail control (pinned vs known-wrong input): "
              f"{'MATCH' if ok_neg else 'NO MATCH'}: {why_neg}")

    flipped = ok_pos and not ok_neg
    print("CONTROL: %s (positive control matches, known-wrong input fails the receipt)"
          % ("FLIP OK" if flipped else "FLIP FAILED"))
    return 0 if flipped else 1


if __name__ == "__main__":
    sys.exit(run_control())
