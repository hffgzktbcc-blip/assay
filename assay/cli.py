import argparse, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .checks import load_check
from .index import check_lines
from .runner import run_check

ROOT = Path(__file__).resolve().parents[1]


def compare(check_id: str, targets, base) -> tuple:
    """Machine Check: newest receipt per target, all exit 0, one stdout hash."""
    rdir = Path(base) / "receipts" / check_id
    newest = {}
    for t in targets:
        files = sorted(rdir.glob(f"{t}-*.json"), key=lambda p: p.stat().st_mtime)
        if not files:
            return False, f"no receipt for {t}"
        newest[t] = json.loads(files[-1].read_text())
    for t, r in newest.items():
        if r.get("timed_out"):
            return False, f"{t} timed out"
        if r.get("exit") != 0:
            return False, f"{t} exited {r.get('exit')}"
    hashes = {r["stdout_sha256"] for r in newest.values()}
    if len(hashes) != 1:
        return False, f"stdout hash differs across targets: {sorted(hashes)}"
    return True, f"same stdout on {','.join(sorted(newest))}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="assay")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--check", required=True)
    r.add_argument("--targets", required=True)
    r.add_argument("--jobs", type=int, default=1)
    r.add_argument("--timeout", type=int, default=3600)
    r.add_argument("--checks-dir", default=str(ROOT / "checks"))
    r.add_argument("--base", default=str(ROOT))
    c = sub.add_parser("compare")
    c.add_argument("--check", required=True)
    c.add_argument("--targets", required=True)
    c.add_argument("--base", default=str(ROOT))
    ls = sub.add_parser("list")
    ls.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)

    if a.cmd == "list":
        for line in check_lines(a.root):
            print(line)
        return 0

    if a.cmd == "run":
        # Resolve once, here: the check dir is used both as the subprocess
        # cwd and in the (relative) script path, so a relative --checks-dir
        # would otherwise be applied twice and the script would not be found.
        checks_dir = Path(a.checks_dir).resolve()
        check = load_check(checks_dir / a.check / "check.json")
        targets = a.targets.split(",")
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            futs = [ex.submit(run_check, check, t, a.timeout, Path(a.base)) for t in targets]
            for f in futs:
                rec = f.result()
                print(f"{rec['check']} {rec['target']}: exit={rec['exit']} "
                      f"timed_out={rec['timed_out']} stdout={rec['stdout_sha256'][:12]} "
                      f"insns={rec['instructions']} syscalls={rec['syscalls']}")
        return 0
    ok, why = compare(a.check, a.targets.split(","), Path(a.base))
    print("MATCH" if ok else f"NO MATCH: {why}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
