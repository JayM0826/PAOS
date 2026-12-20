"""Test the acceptance checker without a provider, VM or executable.
无需模型、虚拟机或可执行文件即可测试验收工具。
"""
from contextlib import nullcontext
import io
import unittest
from unittest.mock import Mock, patch

from . import check


class CheckerTests(unittest.TestCase):
    def test_one_json_reply(self):
        self.assertEqual(check._reply(b'{"ok":{}}\n'), {"ok": {}})
        self.assertEqual(check._reply(b'{"error":"denied"}\n'), {"error": "denied"})
        for raw in (b"", b'{"ok":{}}', b"[]\n", b"\xff\n", b'{"ok":[]}\n', b'{"error":true}\n',
                    b'{"ok":{},"ok":{}}\n', b'{"ok":{"state":"DONE","state":"UNKNOWN"}}\n',
                    b'{"ok":{},"error":"denied"}\n', b'{"ok":{}}\n{"ok":{}}\n',
                    b'{"ok":{"balance":NaN}}\n', b'{"ok":{"seq":1.0}}\n',
                    b" " * check._MAX_REPLY + b'{"ok":{}}\n'):
            with self.assertRaises(RuntimeError):
                check._reply(raw)

    def test_internal_failure_is_never_a_denial(self):
        for reason in ("sql", "corrupt", "unavailable", "other"):
            with self.assertRaises(RuntimeError):
                check._reply(('{"error":"' + reason + '"}\n').encode())

    def test_one_winner(self):
        ok, lost = {"ok": {}}, {"error": "conflict"}
        self.assertEqual(check._single([ok, lost], "conflict"), 0)
        self.assertEqual(check._single([lost, ok], "conflict"), 1)
        for replies in ([ok, ok], [lost, lost], [ok, {"error": "sql"}], [ok, {"error": "denied"}]):
            with self.assertRaises(RuntimeError):
                check._single(replies, "conflict")

    def test_failed_send_never_reads_or_retries(self):
        client = object.__new__(check.Session)
        client.proc = Mock()
        client.proc.stdin.write.return_value = 1
        with self.assertRaises(RuntimeError):
            client.call("status")
        client.proc.stdin.write.assert_called_once()
        client.proc.stdout.read.assert_not_called()

    def test_timeout_and_early_close(self):
        for ready in ([], [1]):
            client = object.__new__(check.Session)
            client.proc = Mock(stdin=io.BytesIO(), stdout=io.BytesIO())
            with patch.object(check.select, "select", return_value=(ready, [], [])), \
                    self.assertRaises(RuntimeError):
                client.reject("claim", id="first")
            self.assertEqual(client.proc.stdin.getvalue().count(b"\n"), 1)

    def test_success_and_refusal_are_distinct(self):
        client = object.__new__(check.Session)
        client.request = Mock(side_effect=[{"ok": {}}, {"error": "conflict"}])
        with self.assertRaises(RuntimeError):
            client.reject("claim", id="x")
        with self.assertRaises(RuntimeError):
            client.call("claim", id="x")

    def test_bad_readback_blocks_acceptance(self):
        records = [
            {"state": "SETTLED", "actual": 60}, {"state": "CANCELLED", "actual": None},
            {"state": "STARTED", "ceiling": 60, "actual": 0},
            {"state": "STARTED", "ceiling": 1, "actual": None},
        ]
        for record in records:
            client = Mock()
            client.call.side_effect = [{"remaining": 10},
                                       {"state": "SETTLED", "actual": 30, "ceiling": 80},
                                       record]
            with patch.object(check, "Session", return_value=nullcontext(client)), \
                    self.assertRaises(RuntimeError):
                check._verify(None, None, [], "paid")

    def test_inexact_balance_is_rejected(self):
        for value in ("10", 10.0, None, 11):
            with self.assertRaises(RuntimeError):
                check._balance(Mock(call=Mock(return_value={"remaining": value})), 10)


if __name__ == "__main__":
    unittest.main()
