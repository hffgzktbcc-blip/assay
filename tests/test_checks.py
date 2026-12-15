import hashlib
import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assay.checks import load_check

CHECKS = ROOT / "checks"
HOME_PATH = re.compile(r"/Users/|/home/|/var/folders/")


class TestShippedChecks(unittest.TestCase):
    def test_every_check_loads_and_its_files_are_present(self):
        found = sorted(CHECKS.glob("*/check.json"))
        self.assertTrue(found, "no checks found")
        for path in found:
            check = load_check(path)
            self.assertEqual(check["id"], path.parent.name)
            for name in [check["script"], *check["inputs"]]:
                if name in check["inputs"] and check.get("fetch"):
                    continue  # fetched, not committed: checked in the fetch test below
                self.assertTrue((path.parent / name).is_file(), f"{check['id']}: {name}")
            if check.get("fetch"):
                self.assertTrue((path.parent / check["fetch"]).is_file(), check["id"])

    def test_build_tag_checks_have_a_docker_context(self):
        for path in sorted(CHECKS.glob("*/check.json")):
            check = load_check(path)
            needs_context = any(
                target.get("build_tag") for target in check["targets"].values()
            )
            if needs_context:
                dockerfile = ROOT / "docker-ctx" / check["id"] / "Dockerfile"
                self.assertTrue(
                    dockerfile.is_file(),
                    f"{check['id']}: build_tag set but "
                    f"{dockerfile.relative_to(ROOT)} is missing",
                )

    def test_no_home_paths(self):
        for path in CHECKS.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts and "data" not in path.parts and "repo" not in path.parts:
                self.assertIsNone(HOME_PATH.search(path.read_text()), path.relative_to(ROOT))


class TestFetchedInput(unittest.TestCase):
    """2202.03401-fit keeps its data out of git: it is fetched and checked against a pinned hash."""

    def _load(self):
        path = CHECKS / "2202.03401-fit" / "fetch_input.py"
        spec = importlib.util.spec_from_file_location("fetch_input", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_data_is_not_committed_and_pin_is_well_formed(self):
        mod = self._load()
        self.assertIn("checks/2202.03401-fit/fit_window.csv", (ROOT / ".gitignore").read_text())
        self.assertRegex(mod.SHA256, r"^[0-9a-f]{64}$")
        self.assertRegex(mod.COMMIT, r"^[0-9a-f]{40}$")
        self.assertIn(mod.COMMIT, mod.URL)

    def test_wrong_bytes_are_refused_and_nothing_is_written(self):
        mod = self._load()
        with tempfile.TemporaryDirectory() as tmp:
            mod.DEST = Path(tmp) / "fit_window.csv"
            fake = mock.MagicMock()
            fake.__enter__.return_value.read.return_value = b"not the paper data\n"
            with mock.patch.object(mod.urllib.request, "urlopen", return_value=fake):
                self.assertEqual(mod.main(), 1)
            self.assertFalse(mod.DEST.exists())

    def test_right_bytes_are_written(self):
        mod = self._load()
        data = b"btjd,pdcsap_flux_norm\n1.0,1.0\n"
        mod.SHA256 = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            mod.DEST = Path(tmp) / "fit_window.csv"
            fake = mock.MagicMock()
            fake.__enter__.return_value.read.return_value = data
            with mock.patch.object(mod.urllib.request, "urlopen", return_value=fake):
                self.assertEqual(mod.main(), 0)
            self.assertEqual(mod.DEST.read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
