"""Private candidate checks. / 私有候选检查。"""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import release_check as rc


class Release(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.pin = sha256(b"x").hexdigest()
        self.manifest = self.root / "SHA256SUMS"
        for name in rc.BASE:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        self.lines = [self.pin + "  " + name for name in sorted(rc.BASE)]
        self.manifest.write_text("\n".join(self.lines), encoding="ascii")

    def test_partial_launcher(self):
        (self.root / "Start.cmd").write_bytes(b"x")
        with self.assertRaises(ValueError):
            rc.inventory(self.root)

    def test_manifest(self):
        self.assertEqual(rc.inventory(self.root), rc.BASE)
        for lines in (self.lines[1:], self.lines * 2, self.lines + [self.pin + "  ../escape"]):
            with self.assertRaises(ValueError):
                rc.parse_manifest("\n".join(lines), rc.BASE)

    def test_no_session_data(self):
        (self.root / "session").mkdir()
        with self.assertRaises(ValueError):
            rc.inventory(self.root)

    def test_notice_required(self):
        (self.root / "NOTICE").unlink()
        with self.assertRaises(ValueError):
            rc.inventory(self.root)

    def test_bad_image(self):
        with self.assertRaisesRegex(ValueError, "image digest"):
            rc.check(self.root, "0" * 64)
        with self.assertRaisesRegex(ValueError, "disk size"):
            rc.check(self.root, self.pin)
        (self.root / "LICENSE").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            rc.check(self.root, self.pin)

    def test_esp(self):
        rows = ["::/" + name + "/" for name in rc.disk.DIRS]
        rows.extend("::/" + name for name in rc.disk.FILES)
        with patch.object(subprocess, "run") as run:
            run.return_value.stdout = "\n".join(rows).encode()
            rc.esp(self.root)
            for bad in (rows[:-1], rows * 2, rows + ["::/unknown"]):
                run.return_value.stdout = "\n".join(bad).encode()
                with self.assertRaises(ValueError):
                    rc.esp(self.root)
