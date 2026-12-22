"""Offline evidence regressions / 离线证据回归。"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools import qa_review as qa


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for name in qa.FILES:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(qa.ROOT / name, self.root / name)

    def run_light(self, digest):
        return subprocess.run([sys.executable, "-I", "-B", "tools/qa_review.py",
                               "light", digest], cwd=self.root, capture_output=True,
                              timeout=20, text=True)

    def test_minimal_snapshot(self):
        result = self.run_light(qa.digest(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"skipped": 0', result.stdout)

    def test_changed_content_or_missing_file(self):
        pin = qa.digest(self.root)
        path = self.root / qa.FILES[-1]
        path.write_text('raise SystemExit(0)', encoding="utf-8")
        self.assertNotEqual(self.run_light(pin).returncode, 0)
        path.unlink()
        self.assertNotEqual(self.run_light(pin).returncode, 0)

    def test_skips_and_empty_suite_fail(self):
        path = self.root / qa.FILES[-1]
        for source in ("", "@unittest.skip('test')\nclass A(unittest.TestCase):\n" +
                       "".join(f"    def test_{i}(self): pass\n" for i in range(7))):
            path.write_text("import unittest\n" + source, encoding="utf-8")
            self.assertNotEqual(self.run_light(qa.digest(self.root)).returncode, 0)
