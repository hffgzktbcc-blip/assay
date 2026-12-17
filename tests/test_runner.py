import json, hashlib, os, sys, unittest, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assay.checks import load_check
from assay.runner import run_check
from assay import cli


def write_check(dirpath: Path, data: dict) -> Path:
    dirpath.mkdir(parents=True, exist_ok=True)
    p = dirpath / "check.json"
    p.write_text(json.dumps(data))
    return p


class TestLoader(unittest.TestCase):
    def test_requires_targets(self):
        with tempfile.TemporaryDirectory() as d:
            p = write_check(Path(d), {"id": "x", "script": "s.py"})
            with self.assertRaises(ValueError):
                load_check(p)

    def test_defaults_args(self):
        with tempfile.TemporaryDirectory() as d:
            p = write_check(Path(d), {"id": "x", "script": "s.py", "targets": {"t": {"kind": "native"}}})
            c = load_check(p)
            self.assertEqual(c["args"], [])
            self.assertEqual(c["id"], "x")


class TestRunnerNative(unittest.TestCase):
    def test_missing_input_is_named_before_anything_runs(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            p = write_check(base / "check", {
                "id": "x", "script": "s.py", "inputs": ["data.csv"], "fetch": "fetch_input.py",
                "targets": {"native": {"kind": "native"}}})
            (base / "check" / "s.py").write_text("print(1)\n")
            with self.assertRaises(FileNotFoundError) as cm:
                run_check(load_check(p), "native", 10, base)
            self.assertIn("data.csv", str(cm.exception))
            self.assertIn("fetch_input.py", str(cm.exception))
            self.assertFalse((base / "receipts").exists())

    def test_receipt_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            scripts = base / "check"
            scripts.mkdir()
            (scripts / "hello.py").write_text("print('hello')\n")
            check = {"id": "hello", "script": "hello.py", "args": [], "inputs": [],
                     "targets": {"native": {"kind": "native", "python": sys.executable}}}
            r = run_check(check, "native", 30, base)
            self.assertEqual(r["exit"], 0)
            self.assertFalse(r["timed_out"])
            self.assertEqual(r["stdout_sha256"], hashlib.sha256(b"hello\n").hexdigest())
            for key in ("stdout_path", "stderr_path", "receipt_path"):
                self.assertFalse(Path(r[key]).is_absolute(), r[key])
                self.assertTrue((base / r[key]).exists(), r[key])
            self.assertNotIn(d, (base / r["receipt_path"]).read_text())

    def test_nonzero_exit_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "check").mkdir()
            (base / "check" / "bad.py").write_text("import sys; print('oops'); sys.exit(3)\n")
            check = {"id": "bad", "script": "bad.py", "args": [], "inputs": [],
                     "targets": {"native": {"kind": "native", "python": sys.executable}}}
            r = run_check(check, "native", 30, base)
            self.assertEqual(r["exit"], 3)


class TestRunnerOunceCore(unittest.TestCase):
    def test_parses_counts(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            rootfs = base / "rootfs"
            (rootfs / "work").mkdir(parents=True)
            (rootfs / "usr" / "bin").mkdir(parents=True)
            (rootfs / "usr" / "bin" / "python3.12").write_text("")
            (base / "check").mkdir()
            (base / "check" / "s.py").write_text("print(1)\n")
            check = {"id": "oc", "script": "s.py", "args": ["/work/in.csv"], "inputs": ["s.py"],
                     "targets": {"ounce-core": {"kind": "ounce-core", "binary": "/bin/true",
                                                "rootfs": str(rootfs), "cpu": "tier3",
                                                "max_insns": "1000"}}}
            class P:
                returncode = 0
                stdout = b"same\n"
                stderr = b"[run-elf] engine=tier3 instructions=123 syscalls=4 max-insns=1000\n"
            with patch("assay.runner.subprocess.run", return_value=P()) as run:
                r = run_check(check, "ounce-core", 30, base)
            # Machine Check only shells out to the binary the check names.
            self.assertEqual(run.call_args.args[0][:2], ["/bin/true", "run-elf"])
            self.assertEqual(r["instructions"], 123)
            self.assertEqual(r["syscalls"], 4)
            self.assertEqual(r["exit"], 0)


class TestRunnerDocker(unittest.TestCase):
    def test_argv_uses_the_same_stack(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "check").mkdir()
            (base / "check" / "s.py").write_text("print(1)\n")
            check = {"id": "dk", "script": "s.py", "args": ["fit.csv"], "inputs": [],
                     "targets": {"native": {"kind": "docker", "image": "img:1"}}}
            seen = {}

            class P:
                returncode = 0
                stdout = b"x"
                stderr = b""

            def fake(cmd, **kw):
                seen["cmd"] = cmd
                return P()

            with patch("assay.runner.subprocess.run", side_effect=fake):
                run_check(check, "native", 30, base)
            cmd = seen["cmd"]
            self.assertEqual(cmd[:8], ["docker", "run", "--rm", "--network", "none",
                                       "-v", f"{base / 'check'}:/input:ro", "img:1"])
            self.assertIn("/input/s.py", cmd)
            self.assertEqual(cmd[-1], "fit.csv")


class TestRunnerDockerBuild(unittest.TestCase):
    def test_builds_then_runs(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "check").mkdir()
            (base / "check" / "s.py").write_text("print(1)\n")
            check = {"id": "dk", "script": "s.py", "args": ["a.csv"], "inputs": [],
                     "targets": {"native": {"kind": "docker", "image": "img:1",
                                            "build_tag": "tag:1"}}}
            calls = []

            class P:
                returncode = 0
                stdout = b"x"
                stderr = b""

            def fake(cmd, **kw):
                calls.append(cmd)
                return P()

            with patch("assay.runner.subprocess.run", side_effect=fake):
                run_check(check, "native", 30, base)
            self.assertEqual(calls[0][:2], ["docker", "build"])
            self.assertEqual(calls[1][:5], ["docker", "run", "--rm", "--network", "none"])
            self.assertEqual(calls[1][5], "tag:1")
            self.assertIn("/input/s.py", calls[1])


class TestCli(unittest.TestCase):
    def _smoke(self, base: Path):
        cd = base / "checks" / "smoke"
        cd.mkdir(parents=True)
        (cd / "smoke.py").write_text("print('smoke')\n")
        write_check(cd, {"id": "smoke", "script": "smoke.py",
                         "targets": {"a": {"kind": "native", "python": sys.executable},
                                     "b": {"kind": "native", "python": sys.executable}}})

    def test_run_two_targets(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            self._smoke(base)
            rc = cli.main(["run", "--check", "smoke", "--targets", "a,b", "--jobs", "2",
                           "--checks-dir", str(base / "checks"), "--base", str(base)])
            self.assertEqual(rc, 0)
            recs = list((base / "receipts" / "smoke").glob("*.json"))
            self.assertEqual(len(recs), 2)

    def test_relative_checks_dir_matches_absolute(self):
        # A relative --checks-dir must not be resolved twice (once as the
        # subprocess cwd and again for the script path). Run both forms
        # from the repo root and require the same receipts.
        orig = Path.cwd()
        try:
            with tempfile.TemporaryDirectory(dir=ROOT) as d_abs, \
                    tempfile.TemporaryDirectory(dir=ROOT) as d_rel:
                base_abs, base_rel = Path(d_abs), Path(d_rel)
                self._smoke(base_abs)
                self._smoke(base_rel)
                rc = cli.main(["run", "--check", "smoke", "--targets", "a,b", "--jobs", "2",
                               "--checks-dir", str(base_abs / "checks"), "--base", str(base_abs)])
                self.assertEqual(rc, 0)
                abs_recs = [json.loads(p.read_text())
                            for p in sorted((base_abs / "receipts" / "smoke").glob("*.json"))]
                self.assertEqual(len(abs_recs), 2)
                os.chdir(ROOT)
                rel_checks = base_rel.relative_to(ROOT) / "checks"
                self.assertFalse(rel_checks.is_absolute())
                rc = cli.main(["run", "--check", "smoke", "--targets", "a,b", "--jobs", "2",
                               "--checks-dir", str(rel_checks), "--base", str(base_rel)])
                self.assertEqual(rc, 0)
                rel_recs = [json.loads(p.read_text())
                            for p in sorted((base_rel / "receipts" / "smoke").glob("*.json"))]
                self.assertEqual(len(rel_recs), 2)
                self.assertTrue(all(r["exit"] == 0 for r in rel_recs), rel_recs)
                self.assertEqual(sorted(r["stdout_sha256"] for r in rel_recs),
                                 sorted(r["stdout_sha256"] for r in abs_recs))
        finally:
            os.chdir(orig)

    def test_compare_match_and_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            rdir = base / "receipts" / "smoke"
            rdir.mkdir(parents=True)
            h = hashlib.sha256(b"x").hexdigest()
            for t in ("a", "b"):
                (rdir / f"{t}-1.json").write_text(json.dumps({"check": "smoke", "target": t, "exit": 0, "stdout_sha256": h}))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertTrue(ok, why)
            (rdir / "b-1.json").write_text(json.dumps({"check": "smoke", "target": "b", "exit": 0, "stdout_sha256": "f" * 64}))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertFalse(ok)
            self.assertIn("hash", why)


if __name__ == "__main__":
    unittest.main()
