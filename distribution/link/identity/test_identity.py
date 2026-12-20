"""Private lab only. Never print credentials. / 仅用于私有实验，不输出凭据。"""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distribution.link import identity


def handshake(full, edge):
    """Independent TLS 1.3 check with both pins, using local Unix sockets."""
    with ExitStack() as stack:
        endpoints = []
        for role, folder, sock in zip(("full", "edge"), (full, edge), socket.socketpair()):
            stack.enter_context(sock)
            server = role == "edge"
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
            ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
            ctx.verify_mode = ssl.CERT_REQUIRED
            ctx.verify_flags |= ssl.VERIFY_X509_STRICT
            if server:
                ctx.num_tickets = 0
            else:
                ctx.hostname_checks_common_name = False
            ctx.load_verify_locations(cafile=folder / "ca.pem")
            ctx.load_cert_chain(folder / "cert.pem", folder / "key.pem", password=b"")
            sock.setblocking(False)
            endpoint = stack.enter_context(ctx.wrap_socket(
                sock, server_side=server, do_handshake_on_connect=False,
                server_hostname=None if server else "edge.paos.invalid"))
            endpoints.append(endpoint)
        pending = endpoints.copy()
        for _ in range(10):
            for endpoint in pending.copy():
                try:
                    endpoint.do_handshake()
                except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
                    continue
                pending.remove(endpoint)
        if pending:
            raise RuntimeError("handshake did not finish")
        for endpoint, role, folder in zip(endpoints, ("edge", "full"), (full, edge)):
            expected = (("DNS", role + ".paos.invalid"),)
            pin = hashlib.sha256(endpoint.getpeercert(binary_form=True)).hexdigest()
            if endpoint.getpeercert().get("subjectAltName") != expected:
                raise RuntimeError("wrong SAN")
            if (folder / "peer.sha256").read_bytes() != (pin + "\n").encode("ascii"):
                raise RuntimeError("stale pin")


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class IdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name)
        cls.seed = cls.base / "seed"
        identity.create(cls.seed)

    def setUp(self):
        tmp = TemporaryDirectory(dir=self.base)
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.root = self.out / "store"
        shutil.copytree(self.seed, self.root)
        self.state = self.root / "identity.json"

    def denied(self, fn, *args):
        with self.assertRaisesRegex(RuntimeError, "^lab identity denied$"):
            fn(*args)

    def peer(self, role, epoch):
        folder = self.out / (role + str(epoch))
        identity.export(self.root, role, folder)
        self.assertEqual({f.name for f in folder.iterdir()},
                         {"ca.pem", "cert.pem", "key.pem", "peer.sha256"})
        self.assertEqual(folder.stat().st_mode, stat.S_IFDIR | 0o700)
        for f in folder.iterdir():
            self.assertEqual(f.stat().st_mode, stat.S_IFREG | 0o600)
        return folder

    def test_mtls_and_replaced_pin(self):
        full, edge = self.peer("full", 1), self.peer("edge", 1)
        handshake(full, edge)
        old = identity.reopen(self.root)
        identity.rotate(self.root, "edge")
        new = identity.reopen(self.root)
        self.assertEqual(old["full"], new["full"])
        self.assertNotEqual(old["edge"], new["edge"])
        current_full, current_edge = self.peer("full", 2), self.peer("edge", 2)
        handshake(current_full, current_edge)
        with self.assertRaisesRegex(RuntimeError, "stale pin"):
            handshake(current_full, edge)
        with self.assertRaisesRegex(RuntimeError, "stale pin"):
            handshake(full, current_edge)
        identity.rotate(self.root, "full")
        with self.assertRaisesRegex(RuntimeError, "stale pin"):
            handshake(current_full, self.peer("edge", 3))

    def test_restart_and_revocation(self):
        for action in ["reopen(root)", "rotate(root, 'full')", "revoke(root, 'edge')"]:
            result = subprocess.run([sys.executable, "-B", "-c",
                "from distribution.link import identity; import sys; "
                "root=sys.argv[1]; identity." + action, self.root],
                capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0)
            self.assertFalse(result.stdout or result.stderr)
        self.assertRaises(identity.RevokedError, identity.reopen, self.root)
        self.denied(identity.create, self.root)
        for role in ("edge", "full"):
            self.assertRaises(identity.RevokedError, identity.export, self.root, role, self.out / "out")
            self.assertRaises(identity.RevokedError, identity.rotate, self.root, role)
        # Corruption must never be counted as proof of revocation.
        (self.root / "authority.sha256").unlink()
        self.denied(identity.export, self.root, "full", self.out / "out")
        self.assertFalse((self.out / "out").exists())

    def test_atomic_failures(self):
        before = identity.reopen(self.root)
        with patch.object(identity.os, "replace", side_effect=OSError):
            self.denied(identity.rotate, self.root, "full")
            self.denied(identity.revoke, self.root, "edge")
        self.assertEqual(before, identity.reopen(self.root))
        with patch.object(identity, "_publish", side_effect=OSError):
            self.denied(identity.create, self.out / "new")
            self.denied(identity.export, self.root, "edge", self.out / "export")
        self.assertEqual(set(self.out.iterdir()), {self.root})

    def test_post_rename_sync_failure(self):
        before = identity.reopen(self.root)
        with patch.object(identity, "_sync", side_effect=OSError):
            self.assertRaises(identity.PublicationUncertainError, identity.rotate, self.root, "edge")
        self.assertNotEqual(before["edge"], identity.reopen(self.root)["edge"])
        target = self.out / "peer"
        with patch.object(identity, "_sync", side_effect=[None, OSError()]):
            self.assertRaises(identity.PublicationUncertainError, identity.export, self.root, "full", target)
        self.assertTrue((target / "key.pem").is_file())
        with patch.object(identity, "_sync", side_effect=OSError):
            self.assertRaises(identity.PublicationUncertainError, identity.revoke, self.root, "full")
        self.assertRaises(identity.RevokedError, identity.reopen, self.root)

    def test_no_nested_store_or_export(self):
        other = self.out / "other"
        identity.create(other)
        for folder in (self.root, other, self.peer("edge", 1)):
            before = set(folder.iterdir())
            self.denied(identity.create, folder / "nested")
            self.denied(identity.export, self.root, "full", folder / "another")
            self.assertEqual(set(folder.iterdir()), before)
        for reserved in ("identity.json", "authority.sha256", "ca.pem", "cert.pem", "key.pem", "peer.sha256"):
            dest = self.out / reserved
            self.denied(identity.create, dest)
            self.denied(identity.export, self.root, "edge", dest)
            self.assertFalse(dest.exists())
        self.assertTrue(identity.reopen(other))
        self.assertTrue(identity.reopen(self.root))

    def test_wrong_mode_or_paths(self):
        self.denied(identity.create, self.root)
        self.denied(identity.reopen, self.out / "missing")
        self.denied(identity.export, self.root, "edge", self.root / "nested")
        self.denied(identity.export, self.root, "../edge", self.out / "wrong")
        self.denied(identity.rotate, self.root, "operator")
        alias = self.out / "alias"
        alias.symlink_to(self.root)
        self.denied(identity.reopen, alias)
        self.denied(identity.export, self.root, "full", alias)
        self.denied(identity.create, alias / "child")
        alias.unlink()
        os.link(self.state, alias)
        self.denied(identity.reopen, self.root)
        self.state.unlink()
        self.state.symlink_to(alias)
        self.denied(identity.reopen, self.root)
        self.state.unlink()
        alias.rename(self.state)
        self.state.chmod(0o644)
        self.denied(identity.reopen, self.root)
        self.state.chmod(0o600)
        self.root.chmod(0o750)
        self.denied(identity.reopen, self.root)
        self.root.chmod(0o700)
        self.out.chmod(0o755)
        self.denied(identity.reopen, self.root)
        self.denied(identity.create, self.out / "new")

    def test_corrupt_mixed_or_missing_material(self):
        pristine = self.state.read_bytes()
        for invalid in [b"", pristine[:-1], pristine + b"x", b"[]", bytes(32769)]:
            self.state.write_bytes(invalid)
            self.denied(identity.reopen, self.root)
        state = json.loads(pristine)["state"]
        for a, b in (("edge.key", "full.key"), ("ca.key", "full.key"),
                     ("edge.pem", "full.pem")):
            mixed = json.loads(pristine)["state"]
            mixed["files"][a] = state["files"][b]
            self.state.write_bytes(identity._encode(mixed))
            self.denied(identity.reopen, self.root)
        self.state.write_bytes(pristine)
        anchor = self.root / "authority.sha256"
        anchor.write_bytes(b"0" * 64 + b"\n")
        self.denied(identity.reopen, self.root)
        anchor.unlink()
        self.denied(identity.reopen, self.root)

    def test_existing_destination_and_busy_store(self):
        with patch.object(identity, "_ssl", side_effect=AssertionError):
            fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.denied(identity.rotate, self.root, "edge")
            finally:
                os.close(fd)
        existing = self.peer("full", 1)
        self.denied(identity.export, self.root, "edge", existing)
        self.assertEqual(set(os.listdir(self.root)), {"identity.json", "authority.sha256"})
