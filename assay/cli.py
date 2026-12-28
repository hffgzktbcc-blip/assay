import argparse, json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .checks import load_check
from .index import check_lines
from .runner import run_check, record_refusal

ROOT = Path(__file__).resolve().parents[1]


CHECK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
# A receipt file is <target>-<UTC stamp>.json; the stamp sorts in time order.
RECEIPT_NAME = re.compile(r"^(?P<target>.+)-(?P<stamp>\d{8}T\d{6}\d*Z|\d+)\.json$")


def _check_id(value: str) -> str:
    if not CHECK_ID.match(value) or ".." in value:
        raise ValueError(f"not a check id: {value!r}")
    return value


def newest_receipt(rdir: Path, target: str):
    """The newest receipt written for exactly this target, or None.

    Matching the target name exactly matters: a glob for "ounce-core-*" also
    finds "ounce-core-tier4-*" receipts.
    """
    found = []
    for p in rdir.glob("*.json"):
        m = RECEIPT_NAME.match(p.name)
        if m and m.group("target") == target:
            found.append((m.group("stamp"), p.stat().st_mtime, p))
    if not found:
        return None
    return json.loads(max(found)[2].read_text())


def compare(check_id: str, targets, base, check_provenance: bool = True) -> tuple:
    """Machine Check: newest receipt per target, all exit 0, one stdout hash.

    With check_provenance (the default, and what ``assay compare`` uses),
    every receipt must also record the same script hash and the same input
    hashes, so a MATCH cannot come from two different scripts or inputs. The
    must-fail controls pass False: they test the stdout comparison alone.
    """
    rdir = Path(base) / "receipts" / _check_id(check_id)
    newest = {}
    for t in targets:
        r = newest_receipt(rdir, t)
        if r is None:
            return False, f"no receipt for {t}"
        if r.get("target", t) != t:
            return False, f"receipt for {t} names target {r.get('target')!r}"
        newest[t] = r
    for t, r in newest.items():
        if r.get("error"):
            return False, f"{t} did not run: {r['error']}"
        if r.get("timed_out"):
            return False, f"{t} timed out"
        if r.get("exit") != 0:
            return False, f"{t} exited {r.get('exit')}"
    if check_provenance:
        for t, r in newest.items():
            if not r.get("script_sha256") or "inputs_sha256" not in r:
                return False, (f"receipt for {t} does not record its script and input "
                               f"hashes; rerun it")
        scripts = {r["script_sha256"] for r in newest.values()}
        if len(scripts) != 1:
            return False, f"script hash differs across targets: {sorted(scripts)}"
        inputs = {json.dumps(r["inputs_sha256"], sort_keys=True) for r in newest.values()}
        if len(inputs) != 1:
            return False, "input hashes differ across targets"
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
        try:
            check = load_check(checks_dir / _check_id(a.check) / "check.json")
        except (OSError, ValueError) as e:
            print(f"error: {e}", file=sys.stderr)
            if CHECK_ID.match(a.check) and ".." not in a.check:
                why = ValueError(f"check.json could not be loaded: {type(e).__name__}")
                for t in a.targets.split(","):
                    record_refusal(Path(a.base), a.check, t, why)
            return 2
        targets = a.targets.split(",")
        failed = []
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            futs = [(t, ex.submit(run_check, check, t, a.timeout, Path(a.base)))
                    for t in targets]
            for t, f in futs:
                try:
                    rec = f.result()
                except Exception as e:
                    msg = e.args[0] if isinstance(e, KeyError) and e.args else e
                    print(f"{check['id']} {t}: error: {msg}", file=sys.stderr)
                    failed.append(t)
                    continue
                line = (f"{rec['check']} {rec['target']}: exit={rec['exit']} "
                        f"timed_out={rec['timed_out']} stdout={rec['stdout_sha256'][:12]} "
                        f"insns={rec['instructions']} syscalls={rec['syscalls']}")
                if rec.get("error"):
                    line += f" error={rec['error']}"
                print(line)
                if rec.get("error") or rec["timed_out"] or rec["exit"] != 0:
                    failed.append(t)
        if failed:
            print(f"FAILED: {', '.join(failed)}", file=sys.stderr)
            return 1
        return 0
    try:
        ok, why = compare(a.check, a.targets.split(","), Path(a.base))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print("MATCH" if ok else f"NO MATCH: {why}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
