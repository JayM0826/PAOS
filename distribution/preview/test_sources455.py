"""Builder evidence tests / 构建证据测试。"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .sources455 import inputs, inventory


class Sources(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        for name in ("bundle", "full"):
            (self.root / name).mkdir()
        self.components = self.root / "full/components.sha256"
        self.components.write_text("a  ./busybox\nb  ./usr/bin/python3\n")
        self.files = self.root / "bundle/SHA256SUMS"
        self.files.write_text("c  OVMF_CODE_4M.fd\nd  OVMF_VARS_4M.fd\n")

    def test_selected(self):
        self.assertEqual(len(list(inputs(self.root))), 4)

    def test_missing_or_duplicate(self):
        for data in ("", "a  OVMF_CODE_4M.fd\na  OVMF_CODE_4M.fd\n"):
            self.files.write_text(data)
            with self.assertRaises(ValueError):
                list(inputs(self.root))

    def test_invalid_path(self):
        self.components.write_text("a  ./lib/../elsewhere\n")
        with self.assertRaisesRegex(ValueError, "unexpected builder path"):
            list(inputs(self.root))

    def test_changed_binary(self):
        with TemporaryDirectory() as directory:
            from unittest.mock import patch
            with patch(__package__ + ".sources455.inputs", return_value=[("wrong", self.files)]), \
                    patch.object(Path, "glob", return_value=[]):
                with self.assertRaisesRegex(ValueError, "builder differs"):
                    inventory(Path(directory))
