"""Pinned TLS over private socket pairs. No host NIC, UART or VM.
只用私有套接字对验证证书固定与 TLS，不启用宿主网卡、串口或虚拟机。
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from ..fabric import discovery, enroll
from ..resident.test_network import Book, Listener
from . import network


def announce(directory, peer, seq):
    directory._observe(discovery._HEADERS[peer] + seq.to_bytes(4, "big"),
                       (discovery.IPS[peer], discovery.PORT))


class Health(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch.object(network.time, "monotonic", return_value=0))
        self.log = self.enterContext(patch.object(network, "print", create=True))
        self.sample = self.enterContext(patch.object(network.jobs, "sample"))
        self.health = network._Health()

    def test_disconnected_local_checks_back_off_and_stop(self):
        self.sample.side_effect = ["SAMPLE 1 10000 1999", "SAMPLE 1 10000 2000",
                                   ValueError("bad"), TimeoutError()] + ["SAMPLE 1 10000 0"] * 28
        self.health.observe(False)
        self.sample.assert_not_called()
        for i in range(1, 33):
            self.clock.return_value = self.health.next_check
            self.health.observe(False)
            self.health.observe(False)
            self.assertEqual(self.sample.call_count, i)
        self.assertGreater(self.clock.return_value, 8 * 3600)
        self.clock.return_value += 3600
        self.health.observe(False)
        self.assertEqual(self.log.call_count, 32)
        self.assertEqual(self.log.call_args_list[:4], [
            call("UNIFIED EDGE HEALTH", n, state, flush=True)
            for n, state in enumerate(("LOW", "NORMAL", "UNAVAILABLE", "UNAVAILABLE"), 1)])

    def test_fresh_candidate_is_not_pairing(self):
        self.health.observe(True)
        self.clock.return_value += 120
        self.health.observe(True)
        self.sample.assert_not_called()
        self.log.assert_called_once_with("UNIFIED PEER FOUND", flush=True)
        self.health.committed()
        self.health.committed()
        self.sample.return_value = "SAMPLE 1 10000 9000"
        self.health.observe(False)
        self.health.observe(True)
        self.health.committed()
        self.assertEqual(self.log.call_args_list, [
            call("UNIFIED PEER FOUND", flush=True), call("UNIFIED PEER PAIRED", flush=True),
            call("UNIFIED EDGE HEALTH", 1, "NORMAL", flush=True),
            call("UNIFIED PEER FOUND", flush=True), call("UNIFIED PEER PAIRED", flush=True)])

    def test_either_peer_can_reboot_after_eight_hours(self):
        for role, peer in (("edge", "desktop"), ("desktop", "edge")):
            with self.subTest(role=role), ExitStack() as stack:
                sock, partner = socket.socketpair()
                stack.enter_context(partner)
                stack.enter_context(sock)
                tx = Mock()
                with patch.object(discovery, "_open", side_effect=[tx, sock]):
                    directory = network._Directory(role)
                stack.callback(directory.close)
                self.clock.return_value = 8 * 3600
                directory._seq = 57600
                announce(directory, peer, 57600)
                directory.tick(0)
                self.clock.return_value += 1
                announce(directory, peer, 1)
                # A stale packet cannot extend a live candidate's lease.
                self.clock.return_value += discovery.TTL - 1
                directory.tick(0)
                self.assertNotIn(peer, directory.peers())
                announce(directory, peer, 1)
                self.assertIn(peer, directory.peers())
                self.assertEqual(directory._seq, 57602)


@unittest.skipUnless(sys.platform == "linux", "Linux lab")
class Transport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.roots = [Path(stack.enter_context(TemporaryDirectory())) for _ in range(2)]
        for root in cls.roots:
            enroll.provision(root, approve=True)

    def setUp(self):
        listener = Listener()
        self.left = SimpleNamespace(allowed=True)
        self.right = SimpleNamespace(allowed=True)
        self.desktop, self.edge = Book(self.left), Book(self.right)
        self.wire = Mock(usable=True)
        self.wire.show.side_effect = self.indicate
        self.decide = Mock(return_value="compare")
        transport = network.resident
        self.enterContext(patch.object(socket.socket, "connect"))
        self.enterContext(patch.object(transport, "endpoint", listener.endpoint))
        self.enterContext(patch.object(transport, "print", create=True))
        self.log = self.enterContext(patch.object(network, "print", create=True))
        self.enterContext(patch.object(discovery, "_open"))
        self.connected = Event()
        self.connected.set()

        def delivery(directory, _wait):
            if self.connected.is_set():
                announce(directory, directory._peer, 1)
            else:
                # Simulate lease expiry. Real TTL semantics are checked separately above.
                directory._seen.clear()

        self.enterContext(patch.object(discovery.Discovery, "tick", delivery))
        factory = transport.Trust
        self.other = factory("desktop", self.roots[1] / "desktop")
        self.enterContext(patch.object(transport, "Trust", side_effect=lambda role:
                                       factory(role, self.roots[0] / role)))
        self.sample = self.enterContext(patch.object(network.jobs, "sample",
                                                     return_value="SAMPLE 1 10000 2000"))
        self.peer = self.enterContext(network.Desktop(self.left, self.desktop))
        pool = self.enterContext(ThreadPoolExecutor(max_workers=1))
        self.addCleanup(listener.tx.close)
        self.service = pool.submit(network.serve, self.right, self.edge, self.wire)

    def indicate(self, seq, status, *, before_write):
        before_write()
        return f"ACK {seq} {status}"

    def stop(self):
        self.peer.shutdown()
        self.assertIsNone(self.service.result(timeout=5))

    def test_exact_pair_without_resampling_or_rounded_tie(self):
        self.assertIsNone(self.peer.samples)
        self.sample.side_effect = ["SAMPLE 1 10000 1999", "SAMPLE 1 10000 2000",
                                   "SAMPLE 1 786432 786432", "SAMPLE 1 10000 0"]
        self.assertEqual(self.peer.run(self.decide), "edge")
        self.assertEqual(self.peer.samples, (1, 1))
        self.assertEqual(self.peer.low, (True, False))
        self.assertEqual(self.peer.run(self.decide), "desktop")
        self.assertEqual(self.peer.samples, (768, 0))
        self.assertEqual(self.peer.low, (False, True))
        self.stop()
        self.assertEqual(self.sample.call_count, 4)
        self.assertEqual(self.wire.show.call_count, 2)
        self.assertEqual(self.log.call_args_list, [
            call("UNIFIED PEER FOUND", flush=True), call("UNIFIED PEER PAIRED", flush=True)])

    def test_revoke_clears_previous_readings_on_denial(self):
        self.assertEqual(self.peer.run(self.decide), "equal")
        self.left.allowed = False
        with self.assertRaises(PermissionError):
            self.peer.run(self.decide)
        self.assertIsNone(self.peer.samples)
        self.assertIsNone(self.peer.low)
        self.decide.assert_called_once()
        self.wire.show.assert_called_once()
        self.stop()

    def test_offline_pulse_has_no_task_or_wire_effect_then_reattach(self):
        self.assertEqual(self.peer.run(self.decide), "equal")
        observed = Event()

        def local_only():
            observed.set()
            return "SAMPLE 1 10000 100"

        self.sample.side_effect = local_only
        self.connected.clear()
        self.assertTrue(observed.wait(3))
        self.assertFalse(self.peer.tick())
        self.assertEqual((self.edge.completed, self.desktop.completed), (9, 9))
        self.assertEqual((self.edge.remaining, self.desktop.remaining), (503, 503))
        self.wire.show.assert_called_once()
        self.decide.assert_called_once()
        self.sample.side_effect = None
        self.connected.set()
        self.assertEqual(self.peer.run(self.decide), "equal")
        self.stop()
        self.assertEqual(self.log.call_args_list, [
            call("UNIFIED PEER FOUND", flush=True), call("UNIFIED PEER PAIRED", flush=True),
            call("UNIFIED EDGE HEALTH", 1, "LOW", flush=True),
            call("UNIFIED PEER FOUND", flush=True), call("UNIFIED PEER PAIRED", flush=True)])
        self.assertEqual(self.wire.show.call_count, 2)
        self.assertEqual((self.edge.completed, self.desktop.completed), (10, 10))

    def test_untrusted_candidate_never_paired(self):
        self.assertTrue(self.peer.tick())
        with patch.object(self.peer, "trust", self.other):
            with self.assertRaises((OSError, EOFError)):
                self.peer.run(self.decide)
        self.stop()
        self.log.assert_called_once_with("UNIFIED PEER FOUND", flush=True)
        self.sample.assert_not_called()
        self.wire.show.assert_not_called()
        self.assertIsNone(self.peer.samples)

    def test_lost_final_ack_exposes_nothing(self):
        original = network.resident._send

        def send(channel, text):
            if text.startswith("COMMITTED "):
                raise ConnectionError
            original(channel, text)

        with patch.object(network.resident, "_send", send), self.assertRaises((OSError, EOFError)):
            self.peer.run(self.decide)
        self.stop()
        self.assertTrue(self.desktop.blocked)
        self.assertIsNone(self.peer.samples or self.peer.low)
        self.wire.show.assert_called_once()
        self.log.assert_called_once_with("UNIFIED PEER FOUND", flush=True)

    def test_local_finish_failure_exposes_nothing(self):
        def execute(callback):
            self.desktop.active = True
            callback()
            raise RuntimeError("unconfirmed local commit")

        with patch.object(self.desktop, "execute", execute), self.assertRaises(RuntimeError):
            self.peer.run(self.decide)
        self.assertIsNone(self.peer.samples or self.peer.low)
        self.stop()
