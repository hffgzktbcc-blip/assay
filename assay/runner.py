import hashlib, json, re, shutil, subprocess, time
from datetime import datetime, timezone
from pathlib import Path

COUNTS = re.compile(r"instructions=(\d+) syscalls=(\d+)")
GUEST_PYTHON = "usr/bin/python3.12"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def provenance(check: dict, check_dir: Path) -> dict:
    """What a receipt ran: the script's and each input's SHA-256.

    ``compare`` refuses to call two receipts the same unless these agree, so
    a MATCH can never come from two different scripts or two different
    inputs. An optional ``input_sha256`` map in check.json pins inputs: a
    pinned input whose hash differs is refused before anything runs.
    """
    script = check_dir / check["script"]
    if not script.is_file():
        raise FileNotFoundError(f"check {check['id']}: script {check['script']} is missing")
    pins = check.get("input_sha256") or {}
    inputs = {}
    for name in check.get("inputs", []):
        got = _file_sha(check_dir / name)
        want = pins.get(name)
        if want and got != want:
            raise ValueError(f"check {check['id']}: input {name} sha256 {got} "
                             f"!= pinned {want}")
        inputs[name] = got
    return {"script": check["script"], "script_sha256": _file_sha(script),
            "inputs_sha256": inputs}


def _preflight(check: dict, check_dir: Path) -> dict:
    """The checks made before anything runs; returns the provenance."""
    for name in check.get("inputs", []):
        if not (check_dir / name).is_file():
            hint = f"; run {check['fetch']} first" if check.get("fetch") else ""
            raise FileNotFoundError(f"check {check['id']}: input {name} is missing{hint}")
    return provenance(check, check_dir)


def record_refusal(base: Path, check_id: str, target_name: str, why: Exception) -> None:
    """Supersede older receipts when a run is refused before it starts.

    Without this, compare would read the last good receipt and still say
    MATCH. With no older receipt there is nothing to supersede, so nothing is
    written.
    """
    receipts = base / "receipts" / check_id
    if not any(receipts.glob(f"{target_name}-*.json")):
        return
    # An OSError from the system carries a full path; record only its type.
    # Only our own messages are recorded as text.
    ours = isinstance(why, (FileNotFoundError, ValueError, KeyError))
    message = str(why) if ours and not getattr(why, "filename", None) else type(why).__name__
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    (receipts / f"{target_name}-{stamp}.json").write_text(json.dumps({
        "check": check_id, "target": target_name, "exit": None, "timed_out": False,
        "error": message, "stdout_sha256": _sha(b"")}, indent=2))


def run_check(check: dict, target_name: str, timeout: int, base_dir) -> dict:
    """Run one check on one target; write a receipt and return it.

    Any error that stops the run before its receipt is written supersedes the
    older receipts, so ``compare`` cannot fall back to them.
    """
    try:
        return _run(check, target_name, timeout, base_dir)
    except Exception as e:
        record_refusal(Path(base_dir), check["id"], target_name, e)
        raise


def _run(check: dict, target_name: str, timeout: int, base_dir) -> dict:
    """Run one check on one target; write a receipt and return it.

    A target that cannot start (a missing binary, a failed docker build)
    still gets a receipt, with ``exit`` None and ``error`` saying why, so
    ``compare`` never falls back to an older receipt for it.
    """
    base = Path(base_dir)
    check_dir = Path(check.get("_dir") or base / "check")
    if target_name not in check["targets"]:
        raise KeyError(f"check {check['id']} has no target {target_name!r}; "
                       f"it has {', '.join(sorted(check['targets']))}")
    target = check["targets"][target_name]
    prov = _preflight(check, check_dir)
    kind = target.get("kind", "native")
    args = target.get("args", check["args"])
    error = None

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
            try:
                b = subprocess.run(["docker", "build", "-q", "-t", target["build_tag"], str(ctx)],
                                   capture_output=True)
                if b.returncode != 0:
                    error = f"docker build failed: {b.stderr.decode(errors='replace')[-400:]}"
            except OSError as e:
                error = f"could not start docker build: {type(e).__name__}"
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
    out, err, code = b"", b"", None
    if error is None:
        try:
            p = subprocess.run(cmd, cwd=cwd, timeout=timeout, capture_output=True)
            out, err, code = p.stdout, p.stderr, p.returncode
        except subprocess.TimeoutExpired as e:
            out, err, timed_out = e.stdout or b"", e.stderr or b"", True
        except OSError as e:
            # Name the program, not its full path: the receipt must not carry
            # the user's directory names.
            error = f"could not start {Path(cmd[0]).name}: {type(e).__name__}"
    duration = time.time() - t0

    out_path = receipts / f"{target_name}-{stamp}.out"
    err_path = receipts / f"{target_name}-{stamp}.err"
    out_path.write_bytes(out)
    err_path.write_bytes(err)
    m = COUNTS.search(err.decode(errors="replace"))
    receipt = {
        "check": check["id"], "target": target_name, "kind": kind, "started": started,
        "duration_s": round(duration, 1), "exit": code, "timed_out": timed_out,
        "error": error, "args": list(args), **prov,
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
