"""Profile selection and USB evidence. / 规格选择与 USB 证据。"""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import profile_smoke as smoke


class ProfileSmoke(unittest.TestCase):
    def setUp(self):
        self.bundle = Path(self.enterContext(TemporaryDirectory())).resolve()
        artifacts = {k: {"sha256": sha256(k.encode()).hexdigest()} for k in smoke.ARTIFACTS.values()}
        raw = json.dumps(dict(artifacts=artifacts)).encode()
        self.pin = sha256(raw).hexdigest()
        (self.bundle / "manifest.json").write_bytes(raw)
        self.verify = self.enterContext(patch.object(smoke.pc_preflight, "verify_complete", return_value=self.pin))
        self.edge = self.enterContext(patch.object(smoke, "_edge", return_value="uefi-usb-core-uart-wait"))
        self.micro = self.enterContext(patch.object(smoke, "_micro", return_value="v3-caps-blank-health-bye"))
        self.enterContext(patch.object(smoke.sys, "platform", "linux"))
        self.uid = self.enterContext(patch.object(smoke.os, "geteuid", create=True, return_value=1000))

    def test_one_guest(self):
        for role, target, other in (("edge", self.edge, self.micro), ("micro", self.micro, self.edge)):
            with self.subTest(role=role):
                result = smoke.probe(self.bundle, self.pin, role, approve=True)
                key = smoke.ARTIFACTS[role]
                digest = sha256(key.encode()).hexdigest()
                target.assert_called_once_with(self.bundle / key, digest)
                other.assert_not_called()
                self.assertEqual(result, dict(profile=role, artifact_sha256=digest, manifest_sha256=self.pin,
                                              checkpoint=target.return_value, qemu_guests=1,
                                              physical_evidence="not_run", peer_service="not_tested"))
                target.reset_mock()

    def test_fail_closed(self):
        for role, approval, uid in (("full", True, 1), ("edge", 1, 1), ("micro", False, 1), ("edge", True, 0)):
            self.uid.return_value = uid
            with self.assertRaises(ValueError):
                smoke.probe(self.bundle, self.pin, role, approve=approval)
        self.verify.assert_not_called()
        self.uid.return_value = 1
        with self.assertRaises(ValueError):
            smoke.probe(self.bundle, "0"*64, "edge", approve=True)
        (self.bundle / "manifest.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            smoke.probe(self.bundle, self.pin, "micro", approve=True)
        self.edge.assert_not_called()
        self.micro.assert_not_called()

    def test_usb_stage_and_fragmented_records(self):
        lines = ['BdsDxe: starting Boot0001 "USB" from PciRoot(0x0)/Pci(0x1,0x0)/USB(0x0,0x0)',
                 "PAOS INIT edge 10.77.0.13", "RESIDENT EDGE 1 0123456789abcdef 1 0", "FABRIC UART ready"]
        for i, line in enumerate(lines):
            self.assertEqual(smoke._stage(i, line), i+1)
            with self.assertRaises(ValueError):
                smoke._stage(i+1, line)
        for i, bad in enumerate((lines[0].replace("/USB", "/SATA"), lines[1].replace("edge", "desktop"),
                                 lines[2][:-1] + "1", "RESIDENT FAIL")):
            with self.assertRaises(ValueError):
                smoke._stage(i, bad)
        proc = Mock()
        proc.poll.return_value = None
        data = "\r\n".join(lines).encode() + b"\r\n"
        with patch.object(smoke.select, "select", return_value=([1], [], [])), patch.object(
                smoke.os, "read", side_effect=[data[:3], data[3:-2], data[-2:], data[:-1], b""]):
            smoke._observe(proc, smoke.time.monotonic()+1)
            with self.assertRaises(ValueError):
                smoke._observe(proc, smoke.time.monotonic()+1)
