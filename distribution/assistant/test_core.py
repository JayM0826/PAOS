"""Exercise Core through private pipes. / 用私有管道验证真实核心。"""
from contextlib import closing, redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from ..inference import provider
from . import core, guest
from .test_guest import Paired, Peer


class Protocol(unittest.TestCase):
    def test_denial_is_distinct_from_transport_error(self):
        client = core.Client("/tmp/test.db", "0" * 64)
        with patch.object(client, "_exchange", return_value={"error": "denied"}):
            with self.assertRaises(core.Denied):
                client.call("check")
        for response in ({"error": "missing"}, {"ok": {}, "error": "denied"}, None):
            with patch.object(client, "_exchange", return_value=response):
                with self.assertRaises(core.CoreError) as caught:
                    client.call("check")
                self.assertNotIsInstance(caught.exception, core.Denied)

    def test_no_unbound_session(self):
        for file, owner in (("test.db", "d" * 64), ("/tmp/test.db", "d" * 63),
                            ("/tmp/test.db", "Z" * 64)):
            with self.assertRaises(core.CoreError):
                core.Client(file, owner)


@unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
class Integration(unittest.TestCase):
    def setUp(self):
        self.domain = "a" * 64
        self.anchor = "b" * 64
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.db = self.root / "core.db"
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.enterContext(patch.object(guest, "ROOT", str(self.root)))
        self.enterContext(patch.object(guest, "console", return_value=21))
        self.render = self.enterContext(patch.object(guest, "render"))
        self.enterContext(patch.object(guest.runtime, "settle"))
        self.enterContext(patch.object(guest.jobs, "sample", return_value="SAMPLE 1 10000 6000"))
        self.log = self.enterContext(redirect_stdout(io.StringIO()))

    def test_normal_and_read_only_restart(self):
        peer = Peer(edge=1900, server=4000)
        with tempfile.TemporaryDirectory() as scratch:
            enrollment = Path(scratch)
            peer.trust = Paired(enrollment)
            inputs = enrollment / "desktop"
            pins = json.loads((inputs / "pins.json").read_text(encoding="ascii"))["peers"]
            with patch.object(guest, "CA", inputs / "ca.crt"):
                self.domain, self.anchor = guest.enrollment()
            guest.desktop(peer, self.domain, self.anchor)
        self.assertEqual(list(self.root.iterdir()), [self.db])
        before = self.db.read_bytes()
        with core.Client(self.db, self.domain, read_only=True) as reader:
            for role, pin in pins.items():
                self.assertEqual(reader.call("verify_identity", id="seen." + role,
                                             epoch=1, fingerprint=pin), {})
                self.assertNotIn(pin, self.log.getvalue())
            self.assertNotIn(self.anchor, self.log.getvalue())
            report = reader.call("inspect", id="comparison", receipts=True)
            self.assertEqual((report["state"], report["next"]), ("DONE", 6))
            self.assertEqual([r["service"] for r in report["steps"]],
                             ["infer", "local", "server", "edge", "classify", "display"])
            self.assertEqual(json.loads(report["result"])["ack"], "ACK 1 LOW")
            self.assertEqual(reader.call("balance", account="memory"), {"remaining": 650})
            for i in range(6):
                with self.assertRaises(core.Denied):
                    reader.call("check", id="comparison", index=i)
            with self.assertRaises(core.Denied):
                reader.call("claim", id="comparison")
        guest.resume(self.domain, self.anchor)
        self.assertIn("ASSIST RECEIPT show 6000 1900 4000 LOW desktop 350 650", self.log.getvalue())
        self.assertEqual(self.db.read_bytes(), before)

    def test_mismatched_leaf_on_reconnect_stops_before_dispatch(self):
        peer = Peer()
        peer.trust.client.side_effect = lambda raw, role: peer.channel(
            raw, "changed" if len(peer.requests) == 2 else role)
        with self.assertRaises(core.Denied):
            guest.desktop(peer, self.domain, self.anchor)
        self.assertEqual(peer.requests, ["PROBE 1", "READ 1"])
        with core.Client(self.db, self.domain, read_only=True) as reader:
            self.assertEqual(reader.call("inspect", id="comparison")["state"], "UNKNOWN")
        self.render.assert_not_called()

    def test_wrong_anchor_and_stale_peer_block_resume(self):
        guest.desktop(Peer(), self.domain, self.anchor)
        self.render.reset_mock()
        with self.assertRaises(core.Denied):
            guest.resume(self.domain, "c" * 64)
        client = core.Client(self.db, self.domain)
        client.args[1] = "system-open"
        with client:
            client.call("suspend_identity", id="seen.edge", epoch=1)
            client.call("resume_identity", id="seen.edge", epoch=2)
        with self.assertRaises(core.CoreError):
            guest.resume(self.domain, self.anchor)
        self.render.assert_not_called()

    def test_archive_is_readable_but_never_accepted_for_resume(self):
        guest.desktop(Peer(), self.domain, self.anchor)
        self.render.reset_mock()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE core_meta SET archived=1")
        before = self.db.read_bytes()
        with core.Client(self.db, self.domain, read_only=True) as reader:
            self.assertIs(reader.call("store_info")["archived"], True)
            self.assertEqual(reader.call("inspect", id="comparison")["state"], "DONE")
        with self.assertRaises(core.CoreError):
            guest.resume(self.domain, self.anchor)
        self.render.assert_not_called()
        self.assertEqual(before, self.db.read_bytes())

    def test_uncertain_inference_not_retried_or_refunded(self):
        peer = Peer()
        with patch.object(provider, "classify", side_effect=TimeoutError) as classify:
            with self.assertRaises(ValueError):
                guest.desktop(peer, self.domain, self.anchor)
            with self.assertRaises(core.CoreError):
                guest.desktop(peer, self.domain, self.anchor)
            with self.assertRaises(core.CoreError):
                guest.resume(self.domain, self.anchor)
            self.assertEqual(classify.call_count, 1)
        self.assertEqual(peer.requests, [])
        self.render.assert_not_called()
        with core.Client(self.db, self.domain, read_only=True) as reader:
            self.assertEqual(reader.call("inspect", id="comparison")["state"], "UNKNOWN")
            self.assertEqual(reader.call("balance", account="memory"), {"remaining": 680})
            self.assertEqual(reader.call("hold", account="memory",
                                         invocation="assistant.eval.1")["state"], "STARTED")

    def test_reserve_committed_before_connection_loss(self):
        exchange = core.Client._exchange

        def lose_reply(client, command):
            reply = exchange(client, command)
            if command["op"] == "reserve":
                self.assertEqual(reply, {"ok": {}})
                raise OSError("lost response")
            return reply

        with patch.object(core.Client, "_exchange", lose_reply), \
                patch.object(provider, "classify", side_effect=AssertionError) as send:
            with self.assertRaisesRegex(ValueError, "evaluation incomplete: UNCERTAIN"):
                guest.desktop(Peer(), self.domain, self.anchor)
            send.assert_not_called()
        with core.Client(self.db, self.domain, read_only=True) as reader:
            self.assertEqual(reader.call("balance", account="memory"), {"remaining": 680})
            self.assertEqual(reader.call("hold", account="memory",
                                         invocation="assistant.eval.1")["state"], "RESERVED")
        with self.assertRaises(core.CoreError):
            guest.resume(self.domain, self.anchor)
        self.render.assert_not_called()

    def test_revoke_after_ack_prevents_final_receipt(self):
        peer = Peer()
        dispatch = peer.call

        def revoke_after_ack(role, action, *args, authorized):
            reply = dispatch(role, action, *args, authorized=authorized)
            if action == "display":
                authorized.__self__.client.call("revoke", id="permit.display")
            return reply

        with patch.object(peer, "call", side_effect=revoke_after_ack):
            with self.assertRaises(core.Denied):
                guest.desktop(peer, self.domain, self.anchor)
        with core.Client(self.db, self.domain, read_only=True) as reader:
            report = reader.call("inspect", id="comparison", receipts=True)
            self.assertEqual((report["state"], report["next"]), ("UNKNOWN", 5))
            self.assertIsNone(report["result"])
            self.assertIsNone(report["steps"][5]["result"])
            self.assertEqual(reader.call("balance", account="memory"), {"remaining": 650})
        with self.assertRaises(core.CoreError):
            guest.resume(self.domain, self.anchor)
        self.assertEqual(len(peer.requests), 4)
        self.render.assert_not_called()

    def test_revoke_after_dispatch_selection(self):
        peer = Peer()
        real = core.Ledger.start

        def start_then_revoke(book, invocation, binding):
            real(book, invocation, binding)
            book.client.call("revoke", id="permit.infer")

        with patch.object(core.Ledger, "start", start_then_revoke), \
                patch.object(provider, "classify", side_effect=AssertionError) as send:
            with self.assertRaises(ValueError):
                guest.desktop(peer, self.domain, self.anchor)
            send.assert_not_called()
        self.assertEqual(peer.requests, [])
        self.render.assert_not_called()

    def test_reject_inconsistent_data_and_unexpected_live_grant(self):
        guest.desktop(Peer(), self.domain, self.anchor)
        with core.Client(self.db, self.domain, read_only=True) as reader:
            read = reader.call
            store = core.Comparison(reader, self.anchor)
            report = read("inspect", id="comparison", receipts=True)
            for index, value in ((0, '["compare","system","x"]'), (1, "SAMPLE 1 10000 7010"),
                                 (2, "SAMPLE 1 10000 3000"), (3, "SAMPLE 1 11000 2010"),
                                 (4, "RESULT 1 LOW"), (5, "{}")):
                altered = deepcopy(report)
                altered["steps"][index]["result"] = value
                with patch.object(reader, "call", side_effect=lambda op, **kw:
                                  altered if op == "inspect" else read(op, **kw)):
                    with self.assertRaises(core.CoreError):
                        store.restore()
            for key, value in (("binding", "f" * 64), ("task", "foreign"), ("actual", 49),
                               ("index", 1), ("ceiling", 321), ("state", "STARTED")):
                with patch.object(reader, "call", side_effect=lambda op, **kw:
                                  dict(read(op, **kw), **{key: value}) if op == "hold"
                                  else read(op, **kw)):
                    with self.assertRaises(core.CoreError):
                        store.restore()
            with patch.object(reader, "call", side_effect=lambda op, **kw:
                              {} if op == "check" else read(op, **kw)):
                with self.assertRaises(core.CoreError):
                    store.restore()

    def test_connection_lost_before_commit_never_creates_replay_authority(self):
        with self.assertRaises(core.CoreError):
            with core.session(self.root, self.domain, self.anchor) as store:
                store.claim("infer")
                store.client.proc.kill()
                store.client.proc.wait(timeout=3)
                store.finish("uncertain")
        with self.assertRaises(core.CoreError):
            guest.resume(self.domain, self.anchor)
        with core.Client(self.db, self.domain, read_only=True) as reader:
            self.assertEqual(reader.call("inspect", id="comparison")["state"], "RUNNING")
        self.render.assert_not_called()


if __name__ == "__main__":
    unittest.main()
