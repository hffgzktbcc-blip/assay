import hashlib
import importlib.util
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "checks" / "paper-2605.19850" / "fetch_data.py"
spec = importlib.util.spec_from_file_location("fetch_data_2605", PATH)
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)


class TestStarlinkFetch(unittest.TestCase):
    def test_a_wrong_size_is_refused(self):
        self.assertIn("size", fetch.verify(b"x" * 10))

    def test_right_size_wrong_bytes_is_refused(self):
        self.assertIn("sha256", fetch.verify(b"\0" * fetch.SIZE))

    def test_pins_look_like_hashes(self):
        self.assertRegex(fetch.SHA256, r"^[0-9a-f]{64}$")
        self.assertRegex(fetch.MD5, r"^[0-9a-f]{32}$")
        self.assertEqual(hashlib.sha256(b"").hexdigest().__len__(), len(fetch.SHA256))

    def test_the_manifest_is_never_extracted(self):
        self.assertIn("manifest.jsonl", fetch.SKIP)

    def test_data_is_not_committed(self):
        self.assertFalse(
            [p for p in PATH.parent.glob("*.parquet")], "paper data must be fetched, not committed")
        self.assertIn("checks/paper-2605.19850/data/", (PATH.parents[2] / ".gitignore").read_text())


if __name__ == "__main__":
    unittest.main()
