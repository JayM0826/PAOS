"""First run admission / 首次运行准入。"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from unittest import TestCase

from .first_run import FILES, unpack


class Archive(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def archive(self, names, kind=tarfile.REGTYPE, wrong=False):
        stream = BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as archive:
            for name in names:
                entry = tarfile.TarInfo(name)
                entry.type = kind
                entry.size = 1
                archive.addfile(entry, BytesIO(b"x"))
        stream.seek(0)
        digest = sha256(stream.getvalue()).hexdigest()
        unpack(stream, self.root, "0" * 64 if wrong else digest)

    def test_exact(self):
        self.archive(FILES)
        self.assertEqual((self.root / "bundle/Start.cmd").read_bytes(), b"x")

    def test_digest_precedes_write(self):
        with self.assertRaises(ValueError):
            self.archive(FILES, wrong=True)
        self.assertFalse(list(self.root.iterdir()))

    def test_missing_launcher(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.archive(FILES - {"bundle/Start.cmd"})

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.archive(["bundle/boot.img"] * 2)

    def test_invalid(self):
        for name, kind in (("bundle/../outside", tarfile.REGTYPE),
                           ("bundle/boot.img", tarfile.SYMTYPE),
                           ("bundle/boot.img", tarfile.LNKTYPE)):
            with self.subTest(name=name, kind=kind), self.assertRaises(ValueError):
                self.archive([name], kind)
        self.assertFalse(list(self.root.iterdir()))
