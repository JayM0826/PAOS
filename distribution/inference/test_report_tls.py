"""Linux loopback with a disposable lab CA. / 仅用临时实验 CA 和 Linux 回环。"""
from dataclasses import replace
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import fixture, provider, report_service, trial_service
from .budget import Ledger
from .runtime import Target


_HOST = "api.example.org"


def _contexts(authorities, leaves=None):
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    with TemporaryDirectory(dir="/dev/shm") as tmp:
        root = Path(tmp)
        (root / "lab.cnf").write_text(
            "[req]\ndistinguished_name=dn\n[dn]\n[ca]\n"
            "basicConstraints=critical,CA:true,pathlen:0\nkeyUsage=critical,keyCertSign\n"
            "subjectKeyIdentifier=hash\n[leaf]\nbasicConstraints=critical,CA:false\n"
            "keyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n"
            "authorityKeyIdentifier=keyid:always\nsubjectKeyIdentifier=hash\n"
            f"subjectAltName=DNS:{_HOST}\n", encoding="ascii")
        for name, issuer in (("ca", []), ("leaf", ["-CA", "ca.crt", "-CAkey", "ca.key"])):
            subprocess.run(
                ["/usr/bin/openssl", "req", "-new", "-x509", "-newkey", "ec",
                 "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc", "-sha256",
                 "-days", "1", "-subj", f"/CN={name}", "-extensions", name,
                 "-out", name + ".crt", "-keyout", name + ".key", *issuer],
                cwd=root, env={"OPENSSL_CONF": "lab.cnf"}, check=True, timeout=10, umask=0o077,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        server.load_cert_chain(root / "leaf.crt", root / "leaf.key", password=b"")
        # A managed runtime can preinstall other roots. / 托管环境可能预装其他根证书。
        ca = (root / "ca.crt").read_text(encoding="ascii")
        client.load_verify_locations(cadata=ca)
        authorities.append(ca)
        if leaves is not None:
            leaves.append(ssl.PEM_cert_to_DER_cert((root / "leaf.crt").read_text(encoding="ascii")))
    return server, client


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux lab")
class ReportTLS(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(dir="/dev/shm"))).resolve()
        self.dns = self.enterContext(patch.object(socket, "getaddrinfo", side_effect=AssertionError))
        self.addCleanup(self.dns.assert_not_called)
        authorities = []
        with patch.object(fixture, "_contexts", lambda: _contexts(authorities)):
            self.lab = self.enterContext(fixture.Fixture())
        # Only the network address changes. Retain the hostname in SNI, TLS and HTTP.
        # 仅替换底层地址，SNI、证书校验和 HTTP 均保留原主机名。
        self.lab._host = _HOST
        address = self.lab._socket.getsockname()
        self.assertEqual(address[0], "127.0.0.1")
        connect = socket.socket.connect
        attempts = []

        def loopback_only(sock, destination):
            attempts.append(destination)
            if destination != address:
                raise AssertionError("unexpected connection")
            return connect(sock, destination)

        self.enterContext(patch.object(socket.socket, "connect", loopback_only))
        self.addCleanup(self.assertEqual, attempts, [address])
        self.route = self.enterContext(patch.object(provider, "_public_address",
                                                    return_value=(socket.AF_INET, address)))
        ca, = authorities

        def trust_lab(context):
            context.load_verify_locations(cadata=ca)

        self.enterContext(patch.object(ssl.SSLContext, "load_default_certs", trust_lab))
        self.target = Target(f"https://{_HOST}/v1/chat/completions", "Qwen3.7-Plus", "lab", 1000, 2000)
        self.quote = report_service.run_report(self.target, "low")
        self.assertEqual((self.quote["scope"], self.quote["calls"], self.quote["ceiling"]),
                         ("offline", 0, 320))
        self.assertFalse(list(self.root.iterdir()))
        self.route.assert_not_called()
        path = self.root / "synthetic"
        with path.open("x", encoding="ascii") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(self.lab.api_key)
        self.grant = trial_service.Approval(self.quote["config"], 1, 640, "test",
                                            str(self.root / "ledger"), str(path), True, True)

    def invoke(self):
        return report_service.run_report(self.target, "low", self.grant)

    def check_replay(self, state):
        # Even after a full hold, another 320 units remain. / 即使足额预留仍有 320 余额。
        with patch.object(trial_service.operator, "_read_key", side_effect=AssertionError) as read:
            self.assertEqual(self.invoke()["state"], "DENIED")
            read.assert_not_called()
        self.assertEqual(Ledger(self.grant.ledger, 640).state("test"), state)
        self.route.assert_called_once()
        self.assertEqual(self.route.call_args.args[:2], (_HOST, 443))

    def test_quote_denial_and_settlement(self):
        denied = replace(self.grant, approve_transfer=False)
        with self.assertRaises(ValueError):
            report_service.run_report(self.target, "low", denied)
        self.route.assert_not_called()
        self.assertFalse(Path(self.grant.ledger).exists())
        packet = dict(choices=[dict(index=0, finish_reason="stop",
                                    message=dict(role="assistant", content="review_memory"))],
                      usage=dict(prompt_tokens=48, completion_tokens=2, total_tokens=50))
        with patch.object(fixture, "_reply", return_value=json.dumps(packet).encode()) as reply:
            result = self.invoke()
        self.assertEqual((result["state"], result["advice"], result["charge"], result["remaining"]),
                         ("SETTLED", "review_memory", 52, 588))
        reply.assert_called_once()
        body = json.loads(reply.call_args.args[0], object_pairs_hook=fixture._unique)
        self.assertEqual(body, dict(model="Qwen3.7-Plus", enable_thinking=False, stream=False,
                                    max_tokens=32, temperature=0,
                                    messages=[dict(role="system", content=self.quote["instructions"]),
                                              dict(role="user", content="Available memory: low")]))
        self.check_replay("SETTLED")
        self.assertEqual(self.lab.calls, 1)

    def test_disconnect_after_request(self):
        with patch.object(fixture, "_reply", side_effect=ConnectionResetError) as reply:
            result = self.invoke()
        reply.assert_called_once()
        self.assertEqual((result["state"], result["advice"], result["charge"], result["remaining"]),
                         ("UNCERTAIN", "unavailable", None, 320))
        self.check_replay("STARTED")
        self.assertEqual(self.lab.calls, 1)

    def test_untrusted_issuer_stops_before_http(self):
        with patch.object(ssl.SSLContext, "load_default_certs", lambda context: None):
            result = self.invoke()
        self.assertEqual((result["state"], result["remaining"]), ("UNCERTAIN", 320))
        self.check_replay("STARTED")
        self.assertEqual(self.lab.calls, 0)
