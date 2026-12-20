"""Local TLS proof regression tests. / 本地 TLS 证明回归测试。"""

import hashlib
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import trust
else:
    import trust


class ProofTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "domain"
        trust.provision(self.root)
        self.pki = self.root / "pki"

    def denied(self, name="user"):
        with self.assertRaisesRegex(RuntimeError, "^lab authentication failed$"):
            trust.prove(self.root, name)

    def test_distinct_observed_leaves_survive_new_process(self):
        names = ("user", "user2", "device", "device2")
        with patch.object(socket.socket, "listen", side_effect=AssertionError):
            pins = [trust.prove(self.root, name) for name in names]
        self.assertEqual(len(set(pins)), len(names))
        for name, pin in zip(names, pins):
            pem = (self.pki / (name + ".crt")).read_text(encoding="ascii")
            self.assertTrue(pin == hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest())
        # Compare in the child without logging pins or paths. / 在子进程比较，不输出指纹或路径。
        child = (
            "from pathlib import Path\nimport sys, trust\n"
            "root = Path(sys.stdin.readline().strip())\n"
            "for name in ('user','user2','device','device2'):\n"
            "    if trust.prove(root, name) != sys.stdin.readline().strip(): sys.exit(1)\n"
        )
        result = subprocess.run(
            [sys.executable, "-B", "-c", child], cwd=Path(__file__).resolve().parent,
            input="\n".join((str(self.root), *pins)), text=True, capture_output=True, timeout=10)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_observe_authenticated_channel_even_if_file_changes(self):
        expected = trust.prove(self.root, "user")
        handshake = trust._handshake

        def replace_after_handshake(client, server):
            handshake(client, server)
            shutil.copyfile(self.pki / "device.crt", self.pki / "user.crt")

        with patch.object(trust, "_handshake", replace_after_handshake):
            self.assertTrue(trust.prove(self.root, "user") == expected)
        self.denied()

    def test_private_fresh_provisioning(self):
        self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.pki.stat().st_mode & 0o777, 0o700)
        self.assertEqual({p.name for p in self.pki.iterdir()}, {"ca.crt"} | {
            name + suffix for name in ("bridge", "user", "user2", "device", "device2")
            for suffix in (".crt", ".key")})
        for path in self.pki.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        original = trust.prove(self.root, "user")
        with self.assertRaisesRegex(RuntimeError, "^lab enrollment failed$"):
            trust.provision(self.root)
        self.assertTrue(trust.prove(self.root, "user") == original)

    def test_failed_issue_never_publishes_partial_credentials(self):
        target = self.root.parent / "new"
        target.mkdir(mode=0o700)
        issue = trust._issue

        def interrupt(folder, name, *args):
            if name == "user":
                raise subprocess.TimeoutExpired("openssl", 10)
            issue(folder, name, *args)

        with patch.object(trust, "_issue", interrupt), self.assertRaisesRegex(
                RuntimeError, "^lab enrollment failed$"):
            trust.provision(target)
        self.assertFalse(any(target.iterdir()))

    def test_reject_unknown_selectors(self):
        for name in (None, b"user", [], "bridge", "USER", "../device", "user\0", ""):
            with self.subTest(name=name):
                self.denied(name)

    def test_reject_insecure_files_and_links(self):
        for path in (self.root, self.pki, self.pki / "ca.crt", self.pki / "bridge.key",
                     self.pki / "user.crt", self.pki / "user.key"):
            mode = path.stat().st_mode & 0o777
            path.chmod(mode | 0o040)
            self.denied()
            path.chmod(mode)
        key = self.pki / "user.key"
        original = key.rename(self.pki / "saved")
        self.denied()
        key.symlink_to(original)
        self.denied()
        key.unlink()
        key.hardlink_to(original)
        self.denied()

    def test_reject_alternate_or_different_role_under_same_ca(self):
        for other in ("user2", "device", "bridge"):
            with self.subTest(other=other):
                for suffix in (".crt", ".key"):
                    shutil.copyfile(self.pki / (other + suffix), self.pki / ("user" + suffix))
                self.denied()

    def test_reject_foreign_client_or_server(self):
        other = self.root.parent / "other"
        trust.provision(other)
        for role in ("user", "bridge"):
            with self.subTest(role=role):
                for suffix in (".crt", ".key"):
                    path = self.pki / (role + suffix)
                    path.rename(self.pki / (role + suffix + ".saved"))
                    shutil.copy(other / "pki" / path.name, path)
                self.denied()
                for suffix in (".crt", ".key"):
                    (self.pki / (role + suffix + ".saved")).replace(self.pki / (role + suffix))
                trust.prove(self.root, "user")

    def test_require_client_certificate(self):
        load = ssl.SSLContext.load_cert_chain

        def omit_client(ctx, *args, **kwargs):
            if ctx.protocol == ssl.PROTOCOL_TLS_SERVER:
                load(ctx, *args, **kwargs)

        with patch.object(ssl.SSLContext, "load_cert_chain", omit_client):
            self.denied()

    def test_no_downgrade_or_stalled_handshake(self):
        context = trust._context

        def old_client(*args, server):
            ctx = context(*args, server=server)
            if not server:
                ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_2
            return ctx

        with patch.object(trust, "_context", old_client):
            self.denied()
        with patch.object(ssl.SSLSocket, "do_handshake", side_effect=ssl.SSLWantReadError) as call:
            self.denied()
            self.assertEqual(call.call_count, 16)


if __name__ == "__main__":
    unittest.main()
