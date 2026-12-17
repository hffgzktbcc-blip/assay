import hashlib, json, re, shutil, subprocess, time
from datetime import datetime, timezone
from pathlib import Path

COUNTS = re.compile(r"instructions=(\d+) syscalls=(\d+)")
GUEST_PYTHON = "usr/bin/python3.12"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_check(check: dict, target_name: str, timeout: int, base_dir) -> dict:
    """Run one check on one target; write a receipt and return it."""
    base = Path(base_dir)
    check_dir = Path(check.get("_dir") or base / "check")
    target = check["targets"][target_name]
    for name in check.get("inputs", []):
        if not (check_dir / name).is_file():
            hint = f"; run {check['fetch']} first" if check.get("fetch") else ""
            raise FileNotFoundError(f"check {check['id']}: input {name} is missing{hint}")
    kind = target.get("kind", "native")
    args = target.get("args", check["args"])

    if kind == "native":
        cmd = [target.get("python", "python3"), "-I",
               str(check_dir / check["script"]), *args]
        cwd = str(check_dir)
    elif kind == "docker":
        if target.get("build_tag"):
            ctx = base / "docker-ctx" / check["id"]
            ctx.mkdir(parents=True, exist_ok=True)
            for f in check_dir.iterdir():
                if f.is_file():
                    shutil.copy2(f, ctx / f.name)
            (ctx / "Dockerfile").write_text(f"FROM {target['image']}\nCOPY . /input\n")
            b = subprocess.run(["docker", "build", "-q", "-t", target["build_tag"], str(ctx)],
                               capture_output=True)
            if b.returncode != 0:
                raise RuntimeError(f"docker build failed: {b.stderr.decode(errors='replace')[-400:]}")
            cmd = ["docker", "run", "--rm", "--network", "none", target["build_tag"],
                   target.get("python", "/usr/bin/python3.12"),
                   "-I", f"/input/{check['script']}", *args]
        else:
            src = check_dir
            if target.get("mount_dir"):
                dst = Path(target["mount_dir"]).expanduser()
                dst.mkdir(parents=True, exist_ok=True)
                for f in check_dir.iterdir():
                    if f.is_file():
                        shutil.copy2(f, dst / f.name)
                src = dst
            cmd = ["docker", "run", "--rm", "--network", "none", "-v", f"{src}:/input:ro",
                   target["image"], target.get("python", "/usr/bin/python3.12"),
                   "-I", f"/input/{check['script']}", *args]
        cwd = str(base)
    elif kind == "ounce-core":
        rootfs = Path(target["rootfs"]).expanduser()
        work = rootfs / "work"
        work.mkdir(parents=True, exist_ok=True)
        for name in [check["script"], *check.get("inputs", [])]:
            src = check_dir / name
            if src.exists():
                shutil.copy2(src, work / src.name)
        cmd = [str(Path(target["binary"]).expanduser()), "run-elf", str(rootfs / GUEST_PYTHON),
               f"--root={rootfs}", "--deterministic",
               f"--max-insns={target['max_insns']}",
               f"--cpu={target.get('cpu', 'tier3')}", "--",
               "-I", f"/work/{Path(check['script']).name}", *args]
        cwd = str(rootfs)
    else:
        raise ValueError(f"unknown target kind {kind!r}")

    receipts = base / "receipts" / check["id"]
    receipts.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    started = datetime.now(timezone.utc).isoformat()
    t0 = time.time()
    timed_out = False
    try:
        p = subprocess.run(cmd, cwd=cwd, timeout=timeout, capture_output=True)
        out, err, code = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        out, err, code, timed_out = e.stdout or b"", e.stderr or b"", None, True
    duration = time.time() - t0

    out_path = receipts / f"{target_name}-{stamp}.out"
    err_path = receipts / f"{target_name}-{stamp}.err"
    out_path.write_bytes(out)
    err_path.write_bytes(err)
    m = COUNTS.search(err.decode(errors="replace"))
    receipt = {
        "check": check["id"], "target": target_name, "started": started,
        "duration_s": round(duration, 1), "exit": code, "timed_out": timed_out,
        "stdout_sha256": _sha(out), "stderr_sha256": _sha(err),
        "stdout_path": str(out_path.relative_to(base)),
        "stderr_path": str(err_path.relative_to(base)),
        "instructions": int(m.group(1)) if m else None,
        "syscalls": int(m.group(2)) if m else None,
    }
    json_path = receipts / f"{target_name}-{stamp}.json"
    receipt["receipt_path"] = str(json_path.relative_to(base))
    json_path.write_text(json.dumps(receipt, indent=2))
    return receipt
