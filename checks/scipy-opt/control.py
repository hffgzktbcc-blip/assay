#!/usr/bin/env python3
"""Must-fail control for the scipy-opt machine check.

The check's claim is narrow: the same scipy script prints the same stdout
bytes on the Docker arm64 and ounce-core Tier-4 targets, so
assay.cli.compare reports MATCH. A comparison that never says NO MATCH is
not evidence. This control runs the shipped scipy_opt.py and a known-wrong
copy (same script, the Rosenbrock term 10 * (y - x^2) changed to
10.1 * (y - x^2): a different function), records one receipt per run, and
asks assay.cli.compare to judge them:

  positive control   shipped vs shipped          -> MATCH
  must-fail control  shipped vs known-wrong copy  -> NO MATCH

It runs on the host interpreter (scipy required); it does not run the
docker or ounce-core targets and makes no science claim.

Usage: python3 checks/scipy-opt/control.py
Exit 0 when the control flips (shipped matches, known-wrong fails).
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

SCRIPT = CHECK_DIR / "scipy_opt.py"
CHECK_ID = "scipy-opt"
SHIPPED_COEFF = "10 * (p[1] - p[0] ** 2)"
WRONG_COEFF = "10.1 * (p[1] - p[0] ** 2)"


def _run(script_path: Path) -> bytes:
    proc = subprocess.run([sys.executable, str(script_path)],
                          cwd=str(CHECK_DIR), capture_output=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(f"scipy_opt.py exited {proc.returncode}: "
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
    """Run the control; wrong_script overrides the built-in known-wrong copy."""
    shipped_src = SCRIPT.read_text()
    if SHIPPED_COEFF not in shipped_src:
        print(f"REFUSED: {SCRIPT.name} no longer contains the shipped term "
              f"{SHIPPED_COEFF!r}; update this control", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        if wrong_script is None:
            wrong = tmpdir / "scipy_opt_wrong.py"
            wrong.write_text(shipped_src.replace(SHIPPED_COEFF, WRONG_COEFF))
            label = "known-wrong function"
        else:
            wrong = Path(wrong_script)
            label = f"supplied file {wrong.name}"
        if hashlib.sha256(wrong.read_bytes()).hexdigest() == \
                hashlib.sha256(SCRIPT.read_bytes()).hexdigest():
            print(f"REFUSED: the {label} is byte-identical to the shipped script; "
                  "a control that feeds the same input proves nothing",
                  file=sys.stderr)
            return 2

        base = tmpdir / "base"
        shipped_a = _run(SCRIPT)
        shipped_b = _run(SCRIPT)
        wrong_out = _run(wrong)
        _receipt(base, "shipped_a", shipped_a)
        _receipt(base, "shipped_b", shipped_b)
        _receipt(base, "wrong", wrong_out)

        print(f"shipped run: exit 0 sha256 {hashlib.sha256(shipped_a).hexdigest()}")
        print(f"{label} run: exit 0 sha256 {hashlib.sha256(wrong_out).hexdigest()}")

        ok_pos, why_pos = compare(CHECK_ID, ["shipped_a", "shipped_b"], base, check_provenance=False)
        ok_neg, why_neg = compare(CHECK_ID, ["wrong", "shipped_a"], base, check_provenance=False)
        print(f"positive control (shipped vs shipped): "
              f"{'MATCH' if ok_pos else 'NO MATCH'}: {why_pos}")
        print(f"must-fail control (shipped vs {label}): "
              f"{'MATCH' if ok_neg else 'NO MATCH'}: {why_neg}")

        flipped = ok_pos and not ok_neg
        print(f"CONTROL: {'FLIP OK' if flipped else 'FLIP FAILED'}")
        return 0 if flipped else 1


def main() -> int:
    return run_control()


if __name__ == "__main__":
    sys.exit(main())
