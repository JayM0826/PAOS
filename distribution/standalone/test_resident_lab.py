"""Real disposable TLS over private Unix channels. / 私有 Unix 通道上的一次性真实 TLS 测试。"""
import io
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from distribution.constellation.machines import Failure
from distribution.inference import guest_status, provider
from distribution.unified import resident_query
from . import alpha_fixture, resident_lab


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux lab")
class ResidentLab(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.args = (root / "image", "a" * 64, root / "run", b"manifest", "b" * 64)
        self.output = root / "run" / "lab.json"
        self.config, key, self.serve = self.enterContext(alpha_fixture.fixture(document=True))
        self.read = Mock(return_value=key)
        self.vm = self.enterContext(patch.object(resident_lab.resident_vm, "run", side_effect=self.guest))

    def guest(self, image, sha, evidence, raw, pin, tls, control):
        self.assertEqual((image, sha, evidence, raw, pin), self.args)
        evidence.mkdir()
        ports = {("10.0.2.101", 444): control, ("10.0.2.100", 443): tls}

        class Channel(socket.socket):
            def connect(self, address):
                super().connect(str(ports.pop(address)))

        with patch.object(resident_query, "socket") as admin, patch.object(guest_status, "socket") as data, \
                patch.object(resident_query, "os") as identity:
            identity.geteuid.return_value = identity.getegid.return_value = 1101
            admin.socket.side_effect = data.socket.side_effect = lambda *_: Channel(socket.AF_UNIX)
            reply = resident_query.query("show memory")
        self.assertFalse(ports)
        receipt = dict(status="done", denied=False, input_tokens=reply.prompt_tokens,
                       output_tokens=reply.completion_tokens)
        return dict(boots=[dict(ai=[receipt])])

    def test_fixture_both_channels_finish_and_receipt_is_bounded(self):
        resident_lab._trial(*self.args, self.config, self.read, self.serve, fixture=True)
        self.read.assert_called_once_with()
        self.assertEqual(json.loads(self.output.read_bytes()), dict(
            schema="paos.standalone.resident_lab.v1", sha256="a" * 64, source="fixture",
            channels_complete=True, online_verified=False, input_tokens=48, output_tokens=1))

    def test_wrong_host_or_model_never_boots(self):
        for changed in (dict(host="api.example.org"), dict(model="other"), dict(ca_pem=""),
                        dict(extra="unknown"), dict(pin="x" * 64)):
            with self.assertRaises(Failure):
                resident_lab.run(*self.args, dict(self.config, **changed), self.read, self.serve)
        self.vm.assert_not_called()
        self.read.assert_not_called()

    def test_mismatched_pin_prevents_read(self):
        with self.assertRaises(provider.ProviderError):
            resident_lab.run(*self.args, dict(self.config, pin="0" * 64), self.read, self.serve)
        self.read.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_fixture_usage_mismatch_never_publishes(self):
        def altered(*args):
            report = self.guest(*args)
            report["boots"][0]["ai"][0]["input_tokens"] = 49
            return report

        self.vm.side_effect = altered
        with self.assertRaises(Failure):
            resident_lab._trial(*self.args, self.config, self.read, self.serve, fixture=True)
        self.assertFalse(self.output.exists())

    def test_no_implicit_online_cli(self):
        with patch.object(sys, "stderr", io.StringIO()):
            self.assertEqual(resident_lab.main(["image", "run", "--app", "sample", "--pin", "p",
                                                "--sha256", "digest", "--live"]), 1)
        self.vm.assert_not_called()
