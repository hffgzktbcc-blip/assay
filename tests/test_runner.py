import io, json, hashlib, os, sys, unittest, tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assay.checks import load_check
from assay.runner import run_check
from assay import cli


SCRIPT_SHA = "a" * 64


def receipt(target, stdout_sha, **extra):
    rec = {"check": "smoke", "target": target, "exit": 0, "timed_out": False,
           "error": None, "stdout_sha256": stdout_sha, "script": "smoke.py",
           "script_sha256": SCRIPT_SHA, "inputs_sha256": {}}
    rec.update(extra)
    return rec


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
                (rdir / f"{t}-1.json").write_text(json.dumps(receipt(t, h)))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertTrue(ok, why)
            (rdir / "b-1.json").write_text(json.dumps(receipt("b", "f" * 64)))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertFalse(ok)
            self.assertIn("hash", why)


class TestProvenance(unittest.TestCase):
    """compare must not call two receipts the same unless they ran the same thing."""

    def _rdir(self, base):
        rdir = base / "receipts" / "smoke"
        rdir.mkdir(parents=True)
        return rdir

    def test_receipt_records_script_and_input_hashes(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "check").mkdir()
            (base / "check" / "s.py").write_text("print(open('in.csv').read())\n")
            (base / "check" / "in.csv").write_text("1,2\n")
            check = {"id": "p", "script": "s.py", "args": [], "inputs": ["in.csv"],
                     "targets": {"native": {"kind": "native", "python": sys.executable}}}
            r = run_check(check, "native", 30, base)
            self.assertEqual(r["script_sha256"],
                             hashlib.sha256(b"print(open('in.csv').read())\n").hexdigest())
            self.assertEqual(r["inputs_sha256"],
                             {"in.csv": hashlib.sha256(b"1,2\n").hexdigest()})
            self.assertIsNone(r["error"])
            self.assertNotIn(d, (base / r["receipt_path"]).read_text())

    def test_a_pinned_input_that_changed_is_refused_before_running(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "check").mkdir()
            (base / "check" / "s.py").write_text("print(1)\n")
            (base / "check" / "in.csv").write_text("changed\n")
            check = {"id": "p", "script": "s.py", "args": [], "inputs": ["in.csv"],
                     "input_sha256": {"in.csv": "0" * 64},
                     "targets": {"native": {"kind": "native", "python": sys.executable}}}
            with self.assertRaises(ValueError) as cm:
                run_check(check, "native", 30, base)
            self.assertIn("in.csv", str(cm.exception))
            self.assertFalse((base / "receipts").exists())

    def test_the_2202_pin_matches_its_fetch_script(self):
        import importlib.util
        cd = ROOT / "checks" / "2202.03401-fit"
        spec = importlib.util.spec_from_file_location("fetch_input", cd / "fetch_input.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(load_check(cd / "check.json")["input_sha256"]["fit_window.csv"],
                         mod.SHA256)

    def test_different_scripts_are_not_a_match(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            rdir = self._rdir(base)
            (rdir / "a-1.json").write_text(json.dumps(receipt("a", "1" * 64)))
            (rdir / "b-1.json").write_text(json.dumps(
                receipt("b", "1" * 64, script_sha256="b" * 64)))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertFalse(ok)
            self.assertIn("script hash", why)

    def test_different_inputs_are_not_a_match(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            rdir = self._rdir(base)
            (rdir / "a-1.json").write_text(json.dumps(
                receipt("a", "1" * 64, inputs_sha256={"in.csv": "c" * 64})))
            (rdir / "b-1.json").write_text(json.dumps(
                receipt("b", "1" * 64, inputs_sha256={"in.csv": "d" * 64})))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertFalse(ok)
            self.assertIn("input hashes", why)

    def test_a_receipt_without_provenance_is_not_a_match(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            rdir = self._rdir(base)
            old = {"check": "smoke", "exit": 0, "stdout_sha256": "1" * 64}
            for t in ("a", "b"):
                (rdir / f"{t}-1.json").write_text(json.dumps(dict(old, target=t)))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertFalse(ok)
            self.assertIn("rerun", why)
            # The must-fail controls compare stdout alone, and say so.
            ok, why = cli.compare("smoke", ["a", "b"], base, check_provenance=False)
            self.assertTrue(ok, why)

    def test_a_target_name_that_prefixes_another_reads_only_its_own_receipts(self):
        # "ounce-core-*" also globs "ounce-core-tier4-*": the newest of those
        # must not stand in for the ounce-core target.
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            rdir = self._rdir(base)
            (rdir / "native-20261228T000000000000Z.json").write_text(
                json.dumps(receipt("native", "1" * 64)))
            (rdir / "ounce-core-20261228T000000000000Z.json").write_text(
                json.dumps(receipt("ounce-core", "2" * 64)))
            (rdir / "ounce-core-tier4-20261228T010000000000Z.json").write_text(
                json.dumps(receipt("ounce-core-tier4", "1" * 64)))
            ok, why = cli.compare("smoke", ["native", "ounce-core"], base)
            self.assertFalse(ok)
            self.assertIn("stdout hash differs", why)

    def test_a_check_id_that_leaves_the_receipts_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                cli.compare("../x", ["a"], Path(d))
            self.assertEqual(cli.main(["compare", "--check", "../x", "--targets", "a",
                                       "--base", d]), 2)


class TestRefusedRuns(unittest.TestCase):
    def _run_then_break(self, break_it):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            scripts = base / "check"
            scripts.mkdir()
            (scripts / "s.py").write_text("print(1)\n")
            (scripts / "in.txt").write_text("a")
            check = {"id": "smoke", "script": "s.py", "args": [], "inputs": ["in.txt"],
                     "input_sha256": {"in.txt": hashlib.sha256(b"a").hexdigest()},
                     "targets": {"a": {"python": sys.executable}}}
            run_check(check, "a", 30, base)
            self.assertTrue(cli.compare("smoke", ["a"], base)[0])
            break_it(scripts)
            with self.assertRaises((OSError, ValueError)):
                run_check(check, "a", 30, base)
            ok, why = cli.compare("smoke", ["a"], base)
            self.assertFalse(ok, why)
            self.assertIn("did not run", why)
            self.assertNotIn(d, why)

    def test_a_changed_input_supersedes_the_good_receipt(self):
        self._run_then_break(lambda s: (s / "in.txt").write_text("b"))

    def test_a_missing_input_supersedes_the_good_receipt(self):
        self._run_then_break(lambda s: (s / "in.txt").unlink())

    def test_a_missing_script_supersedes_the_good_receipt(self):
        self._run_then_break(lambda s: (s / "s.py").unlink())


class TestMalformedCheck(unittest.TestCase):
    def _break(self, change):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            folder = base / "checks" / "smoke"
            spec = {"id": "smoke", "script": "s.py", "targets": {"a": {"python": sys.executable}}}
            write_check(folder, spec)
            (folder / "s.py").write_text("print(1)\n")
            run = ["run", "--check", "smoke", "--targets", "a",
                   "--checks-dir", str(base / "checks"), "--base", str(base)]
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(run), 0)
                change(spec)
                write_check(folder, spec)
                self.assertNotEqual(cli.main(run), 0)
            ok, why = cli.compare("smoke", ["a"], base)
            self.assertFalse(ok, why)
            self.assertNotIn(d, why)

    def test_no_script_key(self):
        self._break(lambda s: s.pop("script"))

    def test_inputs_null(self):
        self._break(lambda s: s.update(inputs=None))

    def test_a_target_missing_a_setting_it_needs(self):
        self._break(lambda s: s["targets"]["a"].update(kind="docker"))


class TestFailedRuns(unittest.TestCase):
    """A failed run is recorded and fails the command; it never leaves an old receipt in charge."""

    def _check(self, base, targets):
        cd = base / "checks" / "smoke"
        cd.mkdir(parents=True)
        (cd / "smoke.py").write_text("print('smoke')\n")
        write_check(cd, {"id": "smoke", "script": "smoke.py", "targets": targets})

    def test_a_target_that_cannot_start_gets_a_receipt_and_compare_says_why(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            self._check(base, {"a": {"kind": "native", "python": sys.executable},
                               "b": {"kind": "native", "python": str(base / "no-such-python")}})
            args = ["--check", "smoke", "--targets", "a,b",
                    "--checks-dir", str(base / "checks"), "--base", str(base)]
            # A good earlier run of b must not be read once b fails to start.
            rdir = base / "receipts" / "smoke"
            rdir.mkdir(parents=True)
            (rdir / "b-20000101T000000000000Z.json").write_text(json.dumps(
                receipt("b", hashlib.sha256(b"smoke\n").hexdigest())))
            self.assertEqual(cli.main(["run", *args]), 1)
            recs = [json.loads(p.read_text()) for p in sorted(rdir.glob("b-2*.json"))]
            newest = recs[-1]
            self.assertIsNone(newest["exit"])
            self.assertIn("could not start no-such-python", newest["error"])
            self.assertNotIn(d, json.dumps(newest))
            ok, why = cli.compare("smoke", ["a", "b"], base)
            self.assertFalse(ok)
            self.assertIn("b did not run", why)

    def test_run_fails_when_a_target_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            cd = base / "checks" / "bad"
            cd.mkdir(parents=True)
            (cd / "bad.py").write_text("raise SystemExit(3)\n")
            write_check(cd, {"id": "bad", "script": "bad.py",
                             "targets": {"a": {"kind": "native", "python": sys.executable}}})
            self.assertEqual(cli.main(["run", "--check", "bad", "--targets", "a",
                                       "--checks-dir", str(base / "checks"),
                                       "--base", str(base)]), 1)

    def test_an_unknown_target_is_named_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            self._check(base, {"a": {"kind": "native", "python": sys.executable}})
            err = io.StringIO()
            with redirect_stderr(err):
                rc = cli.main(["run", "--check", "smoke", "--targets", "a,nope",
                               "--checks-dir", str(base / "checks"), "--base", str(base)])
            self.assertEqual(rc, 1)
            self.assertIn("no target 'nope'", err.getvalue())

    def test_a_failed_docker_build_gets_a_receipt(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "check").mkdir()
            (base / "check" / "s.py").write_text("print(1)\n")
            check = {"id": "dk", "script": "s.py", "args": [], "inputs": [],
                     "targets": {"native": {"kind": "docker", "image": "img:1",
                                            "build_tag": "tag:1"}}}

            class P:
                returncode = 1
                stdout = b""
                stderr = b"no such image"

            with patch("assay.runner.subprocess.run", return_value=P()) as run:
                r = run_check(check, "native", 30, base)
            self.assertEqual(run.call_count, 1)  # the run step is never reached
            self.assertIsNone(r["exit"])
            self.assertIn("docker build failed", r["error"])


if __name__ == "__main__":
    unittest.main()
