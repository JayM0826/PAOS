"""TLS 1.3 sockets with disposable lab peers. / 一次性实验身份与 TLS 1.3 套接字。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import ctypes as c
import hashlib
import os
from pathlib import Path
import shutil
import socket
import ssl
import struct
import subprocess
from tempfile import TemporaryDirectory
import time
import unittest

from distribution.link import identity


def sockets(timeout=5):
    pair = socket.socketpair()
    for sock in pair:
        for opt in (socket.SO_RCVTIMEO, socket.SO_SNDTIMEO):
            sock.setsockopt(socket.SOL_SOCKET, opt, struct.pack("@ll", timeout, 0))
    return pair


class Channel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        lib = cls.base / "tls.so"
        subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-shared", "-fPIC", Path(__file__).with_name("tls.c"), "-o", lib,
                        "-lssl", "-lcrypto"], check=True, timeout=60)
        cls.tls = c.CDLL(str(lib))
        cls.tls.channel_open.argtypes = [c.c_int, c.c_int, c.c_char_p]
        cls.tls.channel_open.restype = c.c_void_p
        cls.tls.channel_peer_rejected.argtypes = []
        cls.tls.channel_send.argtypes = [c.c_void_p, c.c_char_p]
        cls.tls.channel_recv.argtypes = [c.c_void_p, c.c_void_p, c.c_size_t]
        cls.tls.channel_close.argtypes = [c.c_void_p]
        cls.tls.channel_close.restype = None
        store = cls.base / "store"
        identity.create(store)
        for role in ("full", "edge"):
            identity.export(store, role, cls.base / role)
        identity.rotate(store, "full")
        identity.export(store, "edge", cls.base / "rotated")
        identity.create(cls.base / "otherstore")
        identity.export(cls.base / "otherstore", "full", cls.base / "other")

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.full, self.edge = self.work / "full", self.work / "edge"
        shutil.copytree(self.base / "full", self.full)
        shutil.copytree(self.base / "edge", self.edge)

    def open(self, sock, edge):
        d = self.edge if edge else self.full
        ch = self.tls.channel_open(sock.fileno(), edge, os.fsencode(d))
        return ch, self.tls.channel_peer_rejected()

    @contextmanager
    def pair(self):
        a, b = sockets()
        with a, b, ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.open, b, 1)
            full, full_bad = self.open(a, 0)
            edge, edge_bad = future.result(timeout=10)
            try:
                yield full, edge, full_bad, edge_bad
            finally:
                self.tls.channel_close(full)
                self.tls.channel_close(edge)
                for sock in (a, b):
                    self.assertTrue(os.get_blocking(sock.fileno()))

    def receive(self, channel, size=129):
        buf = c.create_string_buffer(size)
        return self.tls.channel_recv(channel, buf, len(buf)), buf.value

    def test_authenticated_bidirectional_records(self):
        with self.pair() as (a, b, bad_a, bad_b):
            self.assertTrue(a and b and not bad_a and not bad_b)
            for msg in (b"A" * 128, b" ping ", b"~"):
                self.assertEqual(self.tls.channel_send(a, msg), 0)
            for msg in (b"A" * 128, b" ping ", b"~"):
                self.assertEqual(self.receive(b), (0, msg))
            self.assertEqual(self.tls.channel_send(b, b"ACK"), 0)
            self.assertEqual(self.receive(a, 4), (0, b"ACK"))

    def test_reject_wrong_pin_in_either_direction(self):
        for role in (self.full, self.edge):
            p = role / "peer.sha256"
            previous = p.read_bytes()
            p.write_bytes(b"0" * 64 + b"\n")
            with self.subTest(role=role.name), self.pair() as (a, b, bad_a, bad_b):
                self.assertFalse(a and b)
                self.assertEqual((bad_a, bad_b), (1, 0) if role == self.full else (0, 1))
            p.write_bytes(previous)

    def test_reject_stale_full_after_rotation(self):
        shutil.copy(self.base / "rotated/peer.sha256", self.edge / "peer.sha256")
        with self.pair() as (_, b, __, rejected):
            self.assertFalse(b)
            self.assertEqual(rejected, 1)

    def test_wrong_ca_with_matching_pin(self):
        shutil.copy(self.base / "other/ca.pem", self.full / "ca.pem")
        with self.pair() as (a, _, rejected, __):
            self.assertFalse(a)
            self.assertEqual(rejected, 1)

    def test_private_inputs_and_nonzero_timeouts(self):
        # The peer is idle. No malformed input can reach the handshake.
        with socket.socket() as sock:
            self.assertEqual(self.open(sock, 0), (None, 0))
        a, b = sockets()
        with a, b:
            key = self.full / "key.pem"
            key.chmod(0o644)
            self.assertEqual(self.open(a, 0), (None, 0))
            key.chmod(0o600)
            p = self.full / "peer.sha256"
            p.write_bytes(b"F" * 64 + b"\n")
            self.assertEqual(self.open(a, 0), (None, 0))
            p.unlink()
            p.symlink_to(self.edge / "peer.sha256")
            self.assertEqual(self.open(a, 0), (None, 0))
            self.assertTrue(os.get_blocking(a.fileno()))
            b.setblocking(False)
            with self.assertRaises(BlockingIOError):
                b.recv(1)

    def test_no_truncation_or_reuse_after_error(self):
        for bad in (b"", b"\r", b"bad\nline", b"\xff", b"x" * 129):
            with self.subTest(length=len(bad)), self.pair() as (a, b, *_):
                self.assertTrue(a and b)
                self.assertEqual(self.tls.channel_send(a, bad), -1)
                self.assertEqual(self.tls.channel_send(a, b"ok"), -1)
        with self.pair() as (a, b, *_):
            self.assertTrue(a and b)
            self.assertEqual(self.tls.channel_send(a, b"one"), 0)
            self.assertEqual(self.receive(b, 3), (-1, b""))
            self.assertEqual(self.receive(b), (-1, b""))

    def test_malformed_input_from_independent_client(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.load_verify_locations(self.full / "ca.pem")
        ctx.load_cert_chain(self.full / "cert.pem", self.full / "key.pem")
        for bad in (b"\n", b"ok\r\n", b"ok\x00\n", b"\xff\n", b"x" * 129 + b"\n"):
            a, b = sockets()
            with self.subTest(wire=bad), a, b, ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self.open, b, 1)
                with ctx.wrap_socket(a, server_hostname="edge.paos.invalid") as peer:
                    edge, rejected = future.result(timeout=10)
                    try:
                        self.assertTrue(edge and not rejected)
                        peer.sendall(bad + b"second\n")
                        self.assertEqual(self.receive(edge), (-1, b""))
                        self.assertEqual(self.receive(edge), (-1, b""))
                    finally:
                        self.tls.channel_close(edge)

    def test_handshake_timeout_and_restored_descriptor(self):
        a, b = sockets(1)
        with a, b:
            start = time.monotonic()
            self.assertEqual(self.open(a, 1), (None, 0))
            self.assertLess(time.monotonic() - start, 4)
            self.assertTrue(os.get_blocking(a.fileno()))

    def test_peer_has_one_exact_role_and_eku(self):
        # This disposable issuer produces an otherwise valid matching chain and pin.
        def issue(*args):
            subprocess.run(["openssl", *args], cwd=self.work, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
                           check=True, umask=0o077)

        ca = self.full / "ca.pem"
        issue("req", "-new", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
              "-nodes", "-keyout", "root.key", "-out", ca, "-subj", "/CN=test",
              "-addext", "basicConstraints=critical,CA:TRUE", "-addext",
              "keyUsage=critical,keyCertSign", "-addext", "subjectKeyIdentifier=hash")
        leaf = self.edge / "cert.pem"
        for dns, purpose in [("role.paos.invalid", "serverAuth"),
                             ("*.paos.invalid", "serverAuth"),
                             ("edge.paos.invalid", "clientAuth"),
                             ("edge.paos.invalid", "serverAuth,clientAuth"),
                             ("edge.paos.invalid", "serverAuth")]:
            with self.subTest(dns=dns, purpose=purpose):
                issue("req", "-new", "-x509", "-CA", ca, "-CAkey", "root.key", "-key",
                      self.edge / "key.pem", "-subj", "/CN=edge.paos.invalid", "-out", leaf,
                      "-addext", "basicConstraints=critical,CA:FALSE", "-addext",
                      "keyUsage=critical,digitalSignature", "-addext",
                      "subjectKeyIdentifier=hash", "-addext", "authorityKeyIdentifier=keyid",
                      "-addext", f"subjectAltName=DNS:{dns}",
                      "-addext", f"extendedKeyUsage={purpose}")
                der = ssl.PEM_cert_to_DER_cert(leaf.read_text())
                (self.full / "peer.sha256").write_text(hashlib.sha256(der).hexdigest() + "\n")
                with self.pair() as (a, b, rejected, _):
                    if dns == "edge.paos.invalid" and purpose == "serverAuth":
                        self.assertTrue(a and b and not rejected)
                    else:
                        self.assertFalse(a)
                        self.assertEqual(rejected, 1)


if __name__ == "__main__":
    unittest.main()
