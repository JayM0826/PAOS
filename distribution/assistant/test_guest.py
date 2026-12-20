"""Workflow gates, real isolated admission and offline recovery. / 流程边界、隔离准入与离线恢复。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext, redirect_stdout
import io
import os
from pathlib import Path
import socket
import ssl
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from distribution.fabric import enroll, trust
from distribution.fabric.discovery import TTL
from distribution.fabric.runtime import settle
from distribution.fabric.service import Budget
from . import core, frontend, guest


class Paired:
    """Real Fabric handshakes over socket pairs. / 用本地套接字对执行真实 Fabric 握手。"""
    def __init__(self, root):
        enroll.provision(root, approve=True)
        self.roles = {role: trust.Trust(role, root / role) for role in trust.PEERS}

    @contextmanager
    def client(self, _raw, role):
        left, right = socket.socketpair()
        with left, right, ThreadPoolExecutor(max_workers=1) as pool:
            remote = pool.submit(self.roles[role].server, right, "desktop")
            with self.roles["desktop"].client(left, role) as channel, remote.result():
                yield channel


class Peer:
    def __init__(self, edge=2010, server=7000, fail=False):
        self.edge, self.server, self.fail = edge, server, fail
        self.budget = Budget("desktop")
        self.requests = []
        self.revoked = None
        self.trust = Mock()
        self.trust.client.side_effect = self.channel

    @staticmethod
    def channel(_raw, role):
        channel = Mock()
        channel.getpeercert.return_value = role.encode("ascii")
        return nullcontext(channel)

    def call(self, role, action, request, validate, *, authorized):
        with self.trust.client(None, role):
            if not authorized():
                raise PermissionError("expired task")
        self.budget.start(role, action)
        self.requests.append(request)
        status = "LOW" if self.edge * 5 < 10000 else "NORMAL"
        reply = {"probe": f"SAMPLE 1 10000 {self.server}", "sample": f"SAMPLE 1 10000 {self.edge}",
                 "classify": f"RESULT 1 {status}", "display": f"ACK 1 {status}"}[action]
        if action == "display" and self.fail:
            raise EOFError("receipt lost")
        validate(reply)
        self.budget.confirm()
        return reply

    def revoke(self, role):
        self.revoked = role


class Workflow(unittest.TestCase):
    def setUp(self):
        self.domain = "e" * 64
        self.anchor = "b" * 64
        self.root = str(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve())
        self.enterContext(patch.object(guest, "ROOT", self.root))
        self.console = self.enterContext(patch.object(guest, "console", return_value=20))
        self.render = self.enterContext(patch.object(guest, "render"))
        self.enterContext(patch.object(guest.runtime, "settle"))
        self.sample = self.enterContext(patch.object(guest.jobs, "sample",
                                                     return_value="SAMPLE 1 10000 7000"))
        self.logs = self.enterContext(redirect_stdout(io.StringIO()))

    def test_enrollment_requires_one_ca(self):
        root = Path(self.root)
        path = root / "desktop" / "ca.crt"
        with patch.object(guest, "CA", path):
            with self.assertRaises(FileNotFoundError):
                guest.enrollment()
            enroll.provision(root, approve=True)
            ca = path.read_bytes()
            for bad in (b"", b"invalid", (path.parent / "peer.crt").read_bytes(), ca + ca):
                path.write_bytes(bad)
                with self.assertRaises((ValueError, ssl.SSLError, PermissionError)):
                    guest.enrollment()

    def test_observation_failure_blocks_application_traffic(self):
        service = Mock()
        service.budget = Budget("desktop")
        channel, store = Mock(), Mock()
        store.observe.side_effect = core.CoreError("mismatch")
        service.trust.client.return_value = nullcontext(channel)
        service.trust = guest.ObservedTrust(service.trust, store)
        with patch("distribution.fabric.service.endpoint", return_value=Mock()):
            with self.assertRaises(core.CoreError):
                guest.Service.call(service, "server", "probe", "PROBE 1", Mock(),
                                   authorized=lambda: True)
        channel.getpeercert.assert_called_once_with(binary_form=True)
        channel.sendall.assert_not_called()
        self.assertEqual(service.budget.remaining[0], ("server", "probe"))

    def test_unsupported_console_input(self):
        for args in ([], ["confirm", "y"], ["RESULT", "root"], ["EXIT", "server"]):
            with self.assertRaises(PermissionError):
                frontend.main(args)
        with patch("distribution.assistant.keyboard.confirm", return_value="show memory usage"):
            self.assertEqual(frontend.main(["confirm"]), 21)
        with patch("distribution.assistant.keyboard.confirm", return_value="test"):
            with self.assertRaises(PermissionError):
                frontend.main(["confirm"])

    def test_no_consent_no_account(self):
        for deny in (0, 1, 19, 22, -9):
            self.console.return_value = deny
            with self.assertRaises(PermissionError):
                guest.desktop(Peer(), self.domain, self.anchor)
        self.assertEqual(os.listdir(self.root), [])
        self.sample.assert_not_called()

    def test_denied_inference_is_terminal(self):
        for result in ((349, 651), (350, 660)):
            peer, store = Peer(), Mock()
            with patch.object(core, "session", return_value=nullcontext(store)), \
                    patch.object(guest.intelligence, "route", return_value=result):
                with self.assertRaises(ValueError):
                    guest.desktop(peer, self.domain, self.anchor)
            self.assertFalse(peer.requests)
            store.finish.assert_not_called()
        self.sample.assert_not_called()

    def test_long_exchange_refreshes_discovery_before_each_claim(self):
        clock = Mock()
        now, last_tick = 0.0, None
        clock.monotonic.side_effect = lambda: now
        peer = Peer()
        store = Mock(authorized=lambda: True)
        refresh = []

        def tick():
            nonlocal now, last_tick
            now += 0.25
            last_tick = now
            return {"edge", "server"}

        def preflight(service, needed):
            self.assertIs(service, peer)
            refresh.append(needed)
            settle(service, needed)

        def claim(step):
            if step != "local":
                self.assertIsNotNone(last_tick)
                self.assertLess(now - last_tick, TTL)

        def finish(_):
            nonlocal now
            now += TTL + 1

        store.claim.side_effect = claim
        store.finish.side_effect = finish
        peer.tick = tick
        guest.runtime.settle.side_effect = preflight
        with patch.object(guest.runtime, "time", clock):
            guest.compare(peer, store, "compare", 350, 650)
        self.assertEqual(refresh, [{"server"}, {"edge"}, {"server"}, {"edge"}])
        self.assertEqual(len(peer.requests), 4)

    def test_expired_discovery_never_claims_or_repeats_peer_step(self):
        peer = Peer()
        store = Mock(authorized=lambda: True)
        guest.runtime.settle.side_effect = [None, TimeoutError("session expired")]
        with self.assertRaises(TimeoutError):
            guest.compare(peer, store, "compare", 350, 650)
        self.assertEqual(peer.requests, ["PROBE 1"])
        self.assertEqual(store.claim.call_args_list, [call("local"), call("server")])
        self.render.assert_not_called()

    def test_revocation_during_sampling(self):
        peer = Peer()
        store = Mock()
        store.authorized.side_effect = [True, True, True, False]
        with self.assertRaises(PermissionError):
            guest.compare(peer, store, "compare", 350, 650)
        self.assertEqual(peer.requests, ["PROBE 1"])
        self.render.assert_not_called()

    def test_task_revoked_during_handshake(self):
        service = Mock()
        service.budget = Budget("desktop")
        channel = Mock()
        service.trust.client.return_value = nullcontext(channel)
        with patch("distribution.fabric.service.endpoint", return_value=Mock()):
            with self.assertRaises(PermissionError):
                guest.Service.call(service, "server", "probe", "PROBE 1", Mock(),
                                   authorized=lambda: False)
        service.trust.client.assert_called_once()
        channel.sendall.assert_not_called()
        self.assertEqual(service.budget.remaining[0], ("server", "probe"))

    def test_peer_answers_and_tie_order(self):
        for edge, server, expected, status in ((2000, 7000, "desktop", "NORMAL"),
                                                (1999, 7001, "server", "LOW"),
                                                (9999, 9999, "edge", "NORMAL")):
            peer = Peer(edge, server)
            result = guest.compare(peer, Mock(authorized=lambda: True), "show", 350, 650)
            self.assertEqual((result.winner, result.status), (expected, status))
            self.assertEqual(peer.revoked, "server")
            self.assertEqual(peer.requests, ["PROBE 1", "READ 1",
                                             f"SAMPLE 1 10000 {edge}", f"RESULT 1 {status}"])

    def test_no_result_on_bad_peer(self):
        with self.assertRaises(ValueError):
            guest.compare(Peer(server=10001), Mock(authorized=lambda: True), "show", 350, 650)
        self.render.assert_not_called()

    @unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
    def test_incomplete_receipt_is_not_retried(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        peer = Peer(fail=True)
        with self.assertRaises(EOFError):
            guest.desktop(peer, self.domain, self.anchor)
        self.assertEqual(len(peer.requests), 4)
        with self.assertRaises(core.CoreError):
            guest.resume(self.domain, self.anchor)
        with self.assertRaises(core.CoreError):
            guest.desktop(peer, self.domain, self.anchor)
        self.assertEqual(len(peer.requests), 4)
        self.render.assert_not_called()

    @unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
    def test_loss_after_commit_then_recover_with_no_network(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.render.side_effect = [OSError("screen lost"), None]
        with self.assertRaises(OSError):
            guest.desktop(Peer(), self.domain, self.anchor)
        files = list(Path(self.root).iterdir())
        before = [f.read_bytes() for f in files]
        with patch.object(guest, "Service", side_effect=AssertionError), \
                patch.object(guest.intelligence, "route", side_effect=AssertionError):
            with self.assertRaises(core.CoreError):
                guest.resume("a" * 64, self.anchor)
            guest.resume(self.domain, self.anchor)
        self.assertEqual(self.render.call_args_list, [call("RESULT", "desktop"),
                                                     call("RESUME", "desktop")])
        self.assertEqual([f.read_bytes() for f in files], before)
        self.assertEqual(self.sample.call_count, 1)
        self.assertIn("ASSIST DENIED replay", self.logs.getvalue())
        self.assertNotIn("compare device memory", self.logs.getvalue())


if __name__ == "__main__":
    unittest.main()
