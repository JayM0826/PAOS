"""Offline Edge report boundaries. / Edge 离线报告边界测试。"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import build, edge_baseline as edge


class Baseline(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.archive = self.root / "edge/esp/boot/initrd.gz"
        self.archive.parent.mkdir(parents=True)
        self.archive.write_bytes(b"sample")
        self.files = {path: build.sha(b"stub")
                      for spec in build.components("edge").values() for path in spec["files"]}
        self.files.update(role=build.sha(b"edge\n"), load=build.sha(b""))
        self.bundle = dict(
            profiles=dict(edge=dict(target="x86_64", components=build.components("edge"))),
            artifacts={"edge/" + build.IMAGE: dict(bytes=192 << 20, sha256="a"*64),
                       "edge/esp/boot/vmlinuz": dict(bytes=100, sha256="b"*64),
                       "edge/esp/boot/initrd.gz": dict(bytes=6, sha256=build.sha(b"sample"))})

    def manifest(self):
        data = json.dumps(self.bundle).encode()
        (self.root / build.MANIFEST).write_bytes(data)
        return build.sha(data)

    def test_report_separates_configuration_from_evidence(self):
        pin = self.manifest()
        for scope, args in (("edge", ("edge", "x86_64")), ("pc", ("all", "x86_64")),
                            ("all", ("all", "all"))):
            with patch.object(build, "verify") as verify, patch.object(build, "archive", return_value=self.files):
                data = edge.report(self.root, pin, scope)
            verify.assert_called_once_with(self.root, pin, *args)
            self.assertEqual(data["manifest_sha256"], pin)
            self.assertEqual(data["image"]["bytes"], 192 << 20)
            self.assertEqual(data["initrd_gzip"]["bytes"], 6)
            self.assertEqual(data["inventory"]["modules"], sorted(edge._MODULES))
            self.assertEqual(data["simulation"]["status"], "not_run")
            self.assertIsNone(data["simulation"]["peak_ram_mib"])
            self.assertEqual(data["physical"]["status"], "not_run")
            self.assertNotIn(str(self.root), json.dumps(data))

    def test_invalid_pin_scope_or_incomplete_bundle(self):
        pin = self.manifest()
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            edge.report(self.root, "0"*64)
        with self.assertRaises(ValueError):
            edge.report(self.root, pin, "full")
        with self.assertRaises(ValueError):
            edge.report(self.root, pin)

    def test_refuse_drift_after_verification(self):
        pin = self.manifest()
        with patch.object(build, "verify"):
            self.archive.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "initrd changed"):
                edge.report(self.root, pin)
            self.bundle["profiles"]["edge"]["components"]["planner"] = {}
            changed = self.manifest()
            with self.assertRaisesRegex(ValueError, "manifest changed"):
                edge.report(self.root, pin)
            with self.assertRaisesRegex(ValueError, "component set changed"):
                edge.report(self.root, changed)

    def test_unplanned_modules_role_and_console(self):
        for key in ("standalone-init", "distribution/unified/task_queue.py",
                    "distribution/inference/provider.py", "distribution/unified/desk.py",
                    "distribution/unified/new.py", "load", "role"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                edge._inventory(dict(self.files, **{key: build.sha(b"unexpected")}))
        del self.files["distribution/resident/identity.py"]
        with self.assertRaises(ValueError):
            edge._inventory(self.files)
