import sys
import tempfile
import unittest
from pathlib import Path

from auto_printer import load_config, scan_once


class ScanOnceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.inbox = self.root / "inbox"
        self.inbox.mkdir()
        self.out = self.root / "printed.txt"
        self.stamp = (
            "import sys; open(sys.argv[1], 'a').write(sys.argv[2] + '\\n')"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def config(self, argv):
        return {
            "watch_dir": self.inbox,
            "done_dir": self.root / "done",
            "failed_dir": self.root / "failed",
            "extensions": {".pdf"},
            "poll_seconds": 0,
            "backend": "command",
            "printer": "",
            "command": argv,
            "_base": self.root,
        }

    def test_print_success_moves_to_done(self):
        pdf = self.inbox / "job.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        (self.inbox / "ignore.doc").write_text("x")
        ok = [sys.executable, "-c", self.stamp, str(self.out), "{file}"]
        self.assertEqual(scan_once(self.config(ok), pending=None), 1)
        self.assertFalse(pdf.exists())
        self.assertTrue((self.root / "done" / "job.pdf").exists())
        self.assertFalse((self.root / "failed").exists())
        self.assertIn(str(pdf), self.out.read_text())

    def test_print_failure_moves_to_failed(self):
        pdf = self.inbox / "bad.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        bad = [sys.executable, "-c", "import sys; sys.exit(1)"]
        self.assertEqual(scan_once(self.config(bad), pending=None), 1)
        self.assertTrue((self.root / "failed" / "bad.pdf").exists())
        self.assertFalse((self.root / "done").exists())

    def test_waits_for_file_to_be_stable(self):
        ok = [sys.executable, "-c", self.stamp, str(self.out), "{file}"]
        cfg = self.config(ok)
        pdf = self.inbox / "slow.pdf"
        pdf.write_bytes(b"%PDF-1.4")
        pending = {}
        self.assertEqual(scan_once(cfg, pending), 0)
        self.assertTrue(pdf.exists())
        self.assertEqual(scan_once(cfg, pending), 1)
        self.assertTrue((self.root / "done" / "slow.pdf").exists())

    def test_duplicate_names_get_unique_destination(self):
        ok = [sys.executable, "-c", self.stamp, str(self.out), "{file}"]
        cfg = self.config(ok)
        (self.root / "done").mkdir()
        (self.root / "done" / "job.pdf").write_bytes(b"old")
        (self.inbox / "job.pdf").write_bytes(b"new")
        scan_once(cfg, pending=None)
        done = sorted(p.name for p in (self.root / "done").iterdir())
        self.assertEqual(len(done), 2)
        self.assertNotEqual(done[0], done[1])


class LoadConfigTest(unittest.TestCase):
    def test_relative_paths_resolve_against_config_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text('{"watch_dir": "in", "extensions": ["PDF"]}', encoding="utf-8")
            cfg = load_config(cfg_path)
            self.assertEqual(cfg["watch_dir"], Path(tmp) / "in")
            self.assertEqual(cfg["extensions"], {".pdf"})
            self.assertEqual(cfg["backend"], "auto")


if __name__ == "__main__":
    unittest.main()
