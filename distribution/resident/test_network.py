"""Real TLS over anonymous Unix socket pairs, no IP ports.
通过匿名 Unix 套接字对完成真实 TLS，不监听 IP 端口。
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from queue import SimpleQueue
import socket
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from distribution.fabric import enroll
from distribution.resident import network


class Book:
    """Exercise just the transaction boundary. / 仅模拟任务边界。"""
    def __init__(self, identity, completed=8):
        self.identity = identity
        self.blocked = self.active = False
        self.completed = completed
        self.remaining = 512 - completed

    def execute(self, callback):
        if self.blocked or not self.identity.allowed:
            raise PermissionError
        self.blocked = self.active = True
        self.remaining -= 1
        try:
            result = callback()
        finally:
            self.active = False
        self.completed += 1
        self.blocked = False
        return result

    def authorized(self):
        return self.active and self.identity.allowed


class Listener:
    """Pass fresh socket pairs to the same Edge process. / 交给同一个 Edge 循环。"""
    def __init__(self):
        self.rx, self.tx = socket.socketpair()
        self.queue = SimpleQueue()
        self.boots = 0

    def __enter__(self):
        self.boots += 1
        return self

    def __exit__(self, *_):
        self.rx.close()

    def fileno(self):
        return self.rx.fileno()

    def accept(self):
        if not self.rx.recv(1):
            raise RuntimeError("test aborted")
        return self.queue.get(), (network.IPS["desktop"], 9999)

    def endpoint(self, role):
        if role == "edge":
            return self
        left, right = socket.socketpair()
        self.queue.put(right)
        self.tx.sendall(b".")
        return left


@unittest.skipUnless(sys.platform == "linux", "guest Unix sockets and OpenSSL")
class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.roots = [Path(stack.enter_context(TemporaryDirectory())) for _ in range(2)]
        for root in cls.roots:
            enroll.provision(root, approve=True)

    def setUp(self):
        self.listener = Listener()
        self.local = SimpleNamespace(allowed=True)
        self.remote = SimpleNamespace(allowed=True)
        self.desktop = Book(self.local)
        self.edge = Book(self.remote)
        self.indicator = Mock(usable=True)
        self.indicator.show.side_effect = self.display
        self.attach = self.enterContext(patch.object(socket.socket, "connect"))
        self.enterContext(patch.object(network, "endpoint", self.listener.endpoint))
        self.enterContext(patch.object(network, "print"))
        self.present = True
        self.enterContext(patch.object(network, "Discovery", side_effect=self.directory))
        factory = network.Trust
        self.other = factory("desktop", self.roots[1] / "desktop")
        self.enterContext(patch.object(network, "Trust", side_effect=lambda role:
                                       factory(role, self.roots[0] / role)))
        self.sample = self.enterContext(patch.object(network.jobs, "sample",
                                                     return_value="SAMPLE 1 10000 2000"))
        self.peer = self.enterContext(network.Desktop(self.local, self.desktop))
        self.decide = Mock(return_value="compare")
        pool = self.enterContext(ThreadPoolExecutor(max_workers=1))
        self.addCleanup(self.listener.tx.close)
        self.service = pool.submit(network.serve, self.remote, self.edge, self.indicator)

    def display(self, seq, status, *, before_write):
        before_write()
        return f"ACK {seq} {status}"

    def stop(self):
        self.peer.shutdown()
        self.assertIsNone(self.service.result(timeout=5))

    def directory(self, role):
        directory = Mock()
        directory.peers.side_effect = lambda: {"desktop", "edge"} - {role} if self.present else set()
        return directory

    def test_soak_fresh_sessions_and_fresh_samples(self):
        for i in range(100):
            available = (1999, 2000, 2001)[i % 3]
            self.sample.side_effect = ["SAMPLE 1 10000 2000", f"SAMPLE 1 10000 {available}"]
            self.assertEqual(self.peer.run(self.decide), ("desktop", "equal", "edge")[i % 3])
            self.assertEqual(self.indicator.show.call_args.args,
                             (i + 1, "LOW" if available < 2000 else "NORMAL"))
        self.stop()
        self.assertEqual(self.listener.boots, 1)
        self.assertEqual(self.sample.call_count, 200)
        self.assertEqual(self.indicator.show.call_count, 100)
        self.assertEqual(self.attach.call_count, 101)
        self.assertEqual(self.desktop.completed, self.edge.completed)
        self.assertEqual(self.desktop.completed, 108)

    def test_reconnect_recheck_and_separate_shutdown(self):
        self.local.allowed = False
        self.assertTrue(self.peer.tick())
        with self.assertRaises(PermissionError):
            self.peer.run(self.decide)
        self.local.allowed = True
        self.present = False
        with patch.object(network.time, "monotonic", side_effect=[0, 6]):
            with self.assertRaises(ConnectionError):
                self.peer.run(self.decide)
        self.attach.assert_not_called()
        self.present = True
        with self.peer._connect(1):
            pass  # authenticated disconnect before OPEN / 认证后未发任务便掉线
        self.assertEqual(self.peer.run(self.decide), "equal")
        self.local.allowed = self.remote.allowed = False
        with self.assertRaises(PermissionError):
            self.peer.run(self.decide)
        self.stop()
        self.decide.assert_called_once_with()
        self.indicator.show.assert_called_once()

    def test_another_enrollment_cannot_close_or_run(self):
        with patch.object(self.peer, "trust", self.other):
            for method in (self.peer.shutdown, lambda: self.peer.run(self.decide)):
                with self.assertRaises((OSError, EOFError)):
                    method()
        self.decide.assert_not_called()
        self.assertEqual(self.peer.run(self.decide), "equal")
        self.stop()

    def test_grant_and_index_must_match_before_either_claim(self):
        self.remote.allowed = False
        with self.assertRaises((OSError, EOFError)):
            self.peer.run(self.decide)
        self.remote.allowed = True
        self.desktop.completed -= 1
        with self.assertRaises((OSError, EOFError)):
            self.peer.run(self.decide)
        self.assertFalse(self.desktop.blocked or self.edge.blocked)
        self.decide.assert_not_called()
        self.sample.assert_not_called()
        self.stop()

    def test_wrong_intent_never_samples(self):
        self.decide.return_value = "compare;"
        with self.assertRaises(ValueError):
            self.peer.run(self.decide)
        self.assertTrue(self.desktop.blocked)
        self.sample.assert_not_called()
        self.stop()

    def test_recheck_at_micro_boundary(self):
        def revoke(*args, before_write):
            self.remote.allowed = False
            before_write()
            self.fail("revoke missed")
        self.indicator.show.side_effect = revoke
        with self.assertRaises((OSError, EOFError)):
            self.peer.run(self.decide)
        self.assertTrue(self.desktop.blocked and self.edge.blocked)
        self.stop()

    def test_bad_uart_ack_never_commits(self):
        self.indicator.show.side_effect = lambda *_a, **_kw: "ACK 2 NORMAL"
        with self.assertRaises((OSError, EOFError)):
            self.peer.run(self.decide)
        with self.assertRaises(PermissionError):
            self.peer.run(self.decide)
        self.assertEqual((self.desktop.completed, self.edge.completed), (8, 8))
        self.indicator.show.assert_called_once()
        self.stop()

    def test_lost_commit_does_not_trigger_second_display(self):
        original = network._send

        def drop(channel, text):
            if text.startswith("COMMITTED "):
                raise ConnectionError
            original(channel, text)

        with patch.object(network, "_send", drop):
            with self.assertRaises((OSError, EOFError)):
                self.peer.run(self.decide)
        self.assertEqual((self.desktop.completed, self.edge.completed), (8, 9))
        with self.assertRaises(PermissionError):
            self.peer.run(self.decide)
        self.indicator.show.assert_called_once()
        self.stop()

    def test_discovery_expiry_after_authentication(self):
        def slow():
            self.present = False
            return "compare"

        self.assertEqual(self.peer.run(slow), "equal")
        self.assertFalse(self.peer.tick())
        self.present = True
        self.stop()

    def test_renewed_transport_check_before_dispatch(self):
        def revoke_channel():
            self.peer.trust.revoke("edge")
            return "compare"

        with self.assertRaises(PermissionError):
            self.peer.run(revoke_channel)
        self.sample.assert_not_called()
        self.indicator.show.assert_not_called()
        # A revoked certificate cannot control shutdown either. Use an independent
        # pinned lab operator for cleanup. / 撤销证书后只有重新核验的控制端能停机。
        with self.assertRaises(PermissionError):
            self.peer.shutdown()
        with network.Desktop(self.local, self.desktop) as other:
            other.shutdown()
        self.assertIsNone(self.service.result(timeout=5))

    def test_malformed_compare_does_not_spend_a_step(self):
        for value in ("COMPARE 8 10000 1", "COMPARE 9 010000 1", "COMPARE 9 10000 10001"):
            with self.peer._connect(1) as channel:
                network._send(channel, "OPEN 9")
                self.assertEqual(network.receive(channel), "READY 9")
                network._send(channel, value)
                with self.assertRaises((OSError, EOFError)):
                    network.receive(channel, 1)
        self.assertFalse(self.edge.blocked)
        self.indicator.show.assert_not_called()
        self.stop()

    def test_wrong_winner_blocks_both_sides(self):
        original = network._send

        def wrong(channel, text):
            original(channel, text.replace("equal", "edge") if text.startswith("RESULT ") else text)

        with patch.object(network, "_send", wrong), self.assertRaises(ValueError):
            self.peer.run(self.decide)
        self.stop()
        self.assertTrue(self.desktop.blocked and self.edge.blocked)
        self.assertEqual((self.desktop.completed, self.edge.completed), (8, 8))
