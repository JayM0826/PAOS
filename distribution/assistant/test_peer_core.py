"""Inbound authorization for Server and Edge. / 服务端与边缘端的入站授权。"""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from ..fabric import jobs, runtime
from . import core, guest, peer_core


class Requests:
    """Replace the authenticated transport only. / 在测试中替代已认证传输。"""
    def __init__(self, role):
        self.role = role
        self.replies = []
        self.received = True
        self.granted = True
        self.revoked = []

    def serve(self, action, dispatch):
        frame = {"sample": "READ 1", "display": "RESULT 1 NORMAL",
                 "probe": "PROBE 1", "classify": "SAMPLE 1 10000 6000"}[action]
        self.replies.append(dispatch(frame))
        if not self.received:
            raise EOFError("missing receipt")

    def check(self, peer):
        if not self.granted or peer != "desktop":
            raise PermissionError("peer revoked")

    def revoke(self, peer):
        self.revoked.append(peer)


class PeerChecks(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.fabric = Requests("edge")
        self.peer = peer_core.Peer(self.fabric, self.api)
        self.handler = Mock(return_value="SAMPLE 1 10000 6000")
        self.api.call.reset_mock()

    def test_wrong_role_and_operation(self):
        with self.assertRaises(PermissionError):
            peer_core.run_peer(Requests("desktop"), "a" * 64, self.handler)
        with self.assertRaises(PermissionError):
            self.peer.serve("classify", self.handler)
        with self.assertRaises(PermissionError):
            self.peer.check("desktop")
        self.api.call.assert_not_called()
        self.handler.assert_not_called()

    def test_wrong_claim_or_unauthorized(self):
        for reply in ({"service": "server", "index": 0}, {"service": "edge", "index": 1},
                      {"service": "edge", "index": False}, {"service": "edge", "index": 0}):
            peer = peer_core.Peer(self.fabric, Mock())
            peer.api.call.side_effect = [reply, {"unexpected": 1}, {}]
            with self.assertRaises(PermissionError):
                peer.serve("sample", self.handler)
            peer.api.call.assert_called_with("interrupt", id="comparison", index=0)
            self.handler.assert_not_called()
        self.assertFalse(self.fabric.replies)

    def test_peer_grant_lost_after_claim(self):
        self.fabric.granted = False
        self.api.call.side_effect = [{"service": "edge", "index": 0}, {}, {}]
        with self.assertRaises(PermissionError):
            self.peer.serve("sample", self.handler)
        self.handler.assert_not_called()
        self.assertEqual(self.api.call.call_args_list[-2:], [
            call("check", id="comparison", index=0), call("interrupt", id="comparison", index=0)])

    def test_interruption_failure_preserves_delivery_error_without_retry(self):
        self.fabric.received = False
        self.api.call.side_effect = [{"service": "edge", "index": 0}, {},
                                     core.CoreError("pipe closed")]
        with self.assertRaisesRegex(EOFError, "missing receipt"):
            self.peer.serve("sample", self.handler)
        self.api.call.assert_called_with("interrupt", id="comparison", index=0)
        with self.assertRaises(PermissionError):
            self.peer.serve("sample", self.handler)
        self.handler.assert_called_once_with("READ 1")
        self.assertEqual(len(self.fabric.replies), 1)

    def test_server_and_edge_must_finish_both_steps(self):
        self.api.call.return_value = {"state": "DONE", "next": 2}
        with self.assertRaises(PermissionError):
            self.peer.verify()


@unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "set PAOS_CORE_CLI to the trusted CLI")
class RustPeers(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "core"
        self.domain = "d" * 64
        self.enterContext(patch.object(peer_core, "_ROOT", self.root))
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(jobs, "sample", return_value="SAMPLE 1 10000 6000"))

    def inspect(self):
        with core.Client(str(self.root / "peer.db"), self.domain, read_only=True) as api:
            return api.call("inspect", id="comparison", receipts=True)

    def test_server_commits_replies(self):
        fabric = Requests("server")
        with patch.object(jobs, "classify", return_value="RESULT 1 NORMAL"):
            peer_core.run_peer(fabric, self.domain, guest.server)
        row = self.inspect()
        self.assertEqual(row["state"], "DONE")
        self.assertEqual([x["result"] for x in row["steps"]], fabric.replies)
        self.assertEqual(fabric.revoked, ["desktop"])

    def test_edge_output_rechecks_core(self):
        fabric = Requests("edge")

        def revoke_before_write(value, *, before_write):
            active.api.call("revoke", id="permit.display")
            before_write()
            self.fail("write allowed after revocation")

        self.root.mkdir(mode=0o700)
        with core.Client(str(self.root / "peer.db"), self.domain) as api:
            active = peer_core.Peer(fabric, api)
            with patch.object(jobs, "display", side_effect=revoke_before_write) as display:
                with self.assertRaises(core.CoreError):
                    runtime.edge(active)
                display.assert_called_once()
            self.assertEqual(api.call("inspect", id="comparison")["state"], "UNKNOWN")
        self.assertEqual(fabric.replies, ["SAMPLE 1 10000 6000"])

    def test_uncertain_edge_delivery(self):
        fabric = Requests("edge")
        fabric.received = False
        with self.assertRaises(EOFError):
            peer_core.run_peer(fabric, self.domain, runtime.edge)
        self.assertEqual(self.inspect()["state"], "UNKNOWN")
        self.assertEqual(len(fabric.replies), 1)
        with self.assertRaises(FileExistsError):
            peer_core.run_peer(fabric, self.domain, runtime.edge)
        self.assertEqual(len(fabric.replies), 1)


if __name__ == "__main__":
    unittest.main()
