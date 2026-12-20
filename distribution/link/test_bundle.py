"""Host checks for the input and private output boundaries. / 来宾打包边界检查。"""
import gzip
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import __main__ as lab
from . import bundle, identity


class BundleTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.inputs = self.root / "public"
        self.inputs.mkdir()
        for name in bundle.FILES:
            (self.inputs / name).write_bytes(name.encode())
        manifest = bundle.manifest(self.inputs)
        self.pin = hashlib.sha256(manifest).hexdigest()
        (self.inputs / "SHA256SUMS").write_bytes(manifest)

    def test_exact_snapshot(self):
        out = self.root / "out"
        bundle.stage(self.inputs, self.pin, out)
        (self.inputs / "Image").write_bytes(b"changed")
        self.assertEqual((out / "Image").read_bytes(), b"Image")
        with self.assertRaises(ValueError):
            bundle.stage(self.inputs, self.pin, self.root / "bad")

    def test_extra_and_alias_denied(self):
        extra = self.inputs / "domain"
        extra.mkdir()
        with self.assertRaises(ValueError):
            bundle.stage(self.inputs, self.pin, self.root / "extra")
        extra.rmdir()
        os.link(self.inputs / "Image", self.root / "copy")
        with self.assertRaises(ValueError):
            bundle.stage(self.inputs, self.pin, self.root / "alias")

    def test_manifest_requires_out_of_band_pin(self):
        (self.inputs / "micro.elf").write_bytes(b"changed")
        (self.inputs / "SHA256SUMS").write_bytes(bundle.manifest(self.inputs))
        with self.assertRaises(ValueError):
            bundle.stage(self.inputs, self.pin, self.root / "fail")

    def test_build_inside_credentials_never_mutates(self):
        for name in ("identity.json", "key.pem"):
            folder = self.root / name.replace(".", "-")
            folder.mkdir(mode=0o700)
            (folder / name).touch()
            with self.assertRaises(ValueError):
                bundle.build(self.inputs, folder / "out")
            self.assertEqual(os.listdir(folder), [name])

    def test_read_failure_is_not_revocation(self):
        pin = {"full": "old", "edge": "fixed"}
        with patch.object(lab, "boot"), patch.object(identity, "create"), \
                patch.object(identity, "rotate"), patch.object(identity, "revoke"), \
                patch.object(identity, "reopen", side_effect=[pin, pin, dict(pin, full="new")]), \
                patch.object(identity, "export", side_effect=RuntimeError("storage")):
            with self.assertRaisesRegex(RuntimeError, "storage"):
                lab.exercise(self.inputs, self.root)

    def test_role_archive(self):
        domain = self.root / "domain"
        identity.create(domain)
        image = bundle.image(self.inputs, domain, "edge", self.root)
        self.assertEqual(image.stat().st_mode & 0o777, 0o600)
        data = gzip.decompress(image.read_bytes())
        entries = {}
        while data:
            self.assertEqual(data[:6], b"070701")
            fields = [int(data[i:i+8], 16) for i in range(6, 110, 8)]
            name = data[110:109 + fields[11]].decode()
            start = (110 + fields[11] + 3) & ~3
            self.assertNotIn(name, entries)
            entries[name] = (fields[1:4], data[start:start + fields[6]])
            data = data[(start + fields[6] + 3) & ~3:]
        self.assertEqual(set(entries), {"dev", "sys", "proc", "tmp", "init", "identity",
                         "identity/key.pem", "identity/ca.pem", "identity/peer.sha256",
                         "identity/cert.pem", "TRAILER!!!"})
        self.assertEqual(entries["identity"][0], [0o40700, 65534, 65534])
        for item in (self.root / "edge").iterdir():
            self.assertEqual(entries["identity/" + item.name],
                             ([0o100600, 65534, 65534], item.read_bytes()))

    def test_relocatable_link_sources(self):
        here = bundle.HERE
        # OpenSSL diagnostics expand __FILE__. Keep build paths out of guest images.
        # OpenSSL 诊断宏展开源文件名，来宾程序不得暴露构建路径。
        import shutil
        for i in ("first", "different-length"):
            src = self.root / i
            for part in ("tls", "guest"):
                shutil.copytree(here / part, src / "link" / part)
            (src / "constellation").mkdir()
            shutil.copyfile(here.parent / "constellation/node.h", src / "constellation/node.h")
            with patch.object(bundle, "HERE", src / "link"):
                bundle._compile("full", src)
        self.assertEqual((self.root / "first/full.init").read_bytes(),
                         (self.root / "different-length/full.init").read_bytes())
