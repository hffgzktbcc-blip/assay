#!/usr/bin/env python3
"""Must-fail control for the numpy-linalg machine check.

The check's claim is narrow: the same numpy script with the same fixed seed
prints the same stdout bytes on the Docker arm64 and ounce-core Tier-4
targets, so assay.cli.compare reports MATCH. A comparison that never says
NO MATCH is not evidence. This control runs the shipped numpy_linalg.py and
a known-wrong copy (same script, seed 12345 changed to 12346: a different
matrix), records one receipt per run, and asks assay.cli.compare to judge
them:

  positive control   shipped vs shipped       -> MATCH
  must-fail control  shipped vs wrong seed    -> NO MATCH

It runs on the host interpreter (numpy required); it does not run the
docker or ounce-core targets and makes no science claim.

Usage: python3 checks/numpy-linalg/control.py
Exit 0 when the control flips (shipped matches, known-wrong seed fails).
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CHECK_DIR = Path(__file__).resolve().parent
ROOT = CHECK_DIR.parents[1]
sys.path.insert(0, str(ROOT))

from assay.cli import compare  # noqa: E402

SCRIPT = CHECK_DIR / "numpy_linalg.py"
CHECK_ID = "numpy-linalg"
SEED = "12345"
WRONG_SEED = "12346"


def _run(script_path: Path) -> bytes:
    proc = subprocess.run([sys.executable, str(script_path)],
                          cwd=str(CHECK_DIR), capture_output=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"numpy_linalg.py exited {proc.returncode}: "
                           f"{proc.stderr.decode(errors='replace')[-400:]}")
    return proc.stdout


def _receipt(base: Path, target: str, stdout: bytes) -> None:
    rdir = base / "receipts" / CHECK_ID
    rdir.mkdir(parents=True, exist_ok=True)
    rec = {
        "check": CHECK_ID,
        "target": target,
        "exit": 0,
        "timed_out": False,
        "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
    }
    (rdir / f"{target}-1.json").write_text(json.dumps(rec, indent=2))


def run_control(wrong_script=None) -> int:
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        if wrong_script is None:
            text = SCRIPT.read_text()
            if f"default_rng({SEED})" not in text:
                print(f"REFUSED: {SCRIPT.name} does not use default_rng({SEED})",
                      file=sys.stderr)
                return 2
            wrong_script = tmp / "numpy_linalg_wrong_seed.py"
            wrong_script.write_text(text.replace(f"default_rng({SEED})",
                                                 f"default_rng({WRONG_SEED})"))
            wrong_label = f"seed {SEED} -> {WRONG_SEED}"
        else:
            wrong_script = Path(wrong_script)
            wrong_label = f"supplied script {wrong_script.name}"
        if wrong_script.read_bytes() == SCRIPT.read_bytes():
            print("REFUSED: known-wrong script is identical to the shipped script",
                  file=sys.stderr)
            return 2
        print(f"known-wrong input: {wrong_label} ({wrong_script.name})")

        shipped_out = _run(SCRIPT)
        shipped_out_2 = _run(SCRIPT)
        wrong_out = _run(wrong_script)
        for name, out in (("shipped", shipped_out), ("wrong input", wrong_out)):
            print(f"{name} run: exit 0 stdout sha256 "
                  f"{hashlib.sha256(out).hexdigest()}")

        base = tmp / "base"
        _receipt(base, "shipped_a", shipped_out)
        _receipt(base, "shipped_b", shipped_out_2)
        _receipt(base, "wrong", wrong_out)

        ok_pos, why_pos = compare(CHECK_ID, ["shipped_b", "shipped_a"], base, check_provenance=False)
        print(f"positive control (shipped vs shipped): "
              f"{'MATCH' if ok_pos else 'NO MATCH'}: {why_pos}")
        ok_neg, why_neg = compare(CHECK_ID, ["wrong", "shipped_a"], base, check_provenance=False)
        print(f"must-fail control (shipped vs known-wrong input): "
              f"{'MATCH' if ok_neg else 'NO MATCH'}: {why_neg}")

    flipped = ok_pos and not ok_neg
    print("CONTROL: %s (positive control matches, known-wrong input fails the receipt)"
          % ("FLIP OK" if flipped else "FLIP FAILED"))
    return 0 if flipped else 1


if __name__ == "__main__":
    sys.exit(run_control())
