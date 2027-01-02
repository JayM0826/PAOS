"""Candidate checks / 候选校验。"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import candidate456 as rc, provenance456 as source


class Candidate(TestCase):
    def test_wrong_name(self):
        with self.assertRaisesRegex(ValueError, "filename"):
            rc.check(Path("other.tar.gz"))

    def test_wrong_bytes(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / rc.ARCHIVE
            path.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "digest"):
                rc.check(path)

    def test_substituted_manifest(self):
        with TemporaryDirectory() as tmp, patch.object(source.subprocess, "run") as run:
            root = Path(tmp)
            (root / "image.sha256").write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "artifact mismatch"):
                source.verify(root, root)
            run.assert_not_called()

    def test_record(self):
        meta = json.loads((source.ROOT / "management/candidate456.json").read_text())
        self.assertEqual((meta["archive"], meta["sha256"], meta["boot_sha256"], meta["source_commit"]),
                         (rc.ARCHIVE, rc.SHA256, rc.BOOT, rc.SOURCE))
        self.assertFalse(meta["public_release"])
        self.assertFalse(meta["signed"])
        self.assertEqual(meta["files"], len(rc.first_run.FILES) - 1)
