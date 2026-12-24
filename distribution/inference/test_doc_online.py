"""Isolated adapter tests. / 隔离适配测试。"""
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from . import doc_online as client, provider as p


class Trial(unittest.TestCase):
    def test_scope_pin_and_consumption(self):
        read = Mock(return_value="fixture")
        pin = "a" * 64
        with tempfile.TemporaryDirectory() as root, patch.object(
                client.tunnel, "_channel", side_effect=lambda *_: nullcontext((None, pin))
        ) as channel, patch.object(p, "_exchange") as send, patch.object(
                client.tunnel, "_decode", return_value=p.Reply("system", 70, 1)):
            marker = Path(root).resolve() / "consumed"
            with self.assertRaises(ValueError):
                client.query_once("private", pin, read, marker)
            channel.assert_not_called()
            with self.assertRaises(ValueError):
                client.query_once("show memory", "b" * 64, read, marker)
            read.assert_not_called()
            self.assertEqual(client.query_once("show memory", pin, read, marker).label, "system")
            with self.assertRaises(ValueError):
                client.query_once("show memory", pin, read, marker)
            read.assert_called_once_with()
            send.assert_called_once()
            args = send.call_args.args
            self.assertEqual(args[1:4], ("llmapi.paratera.com", 443, "/v1/chat/completions"))
            body = json.loads(args[5])
            self.assertEqual((body["model"], body["max_tokens"]), ("Qwen3.7-Plus", 32))
            self.assertEqual(body["messages"], [{"role": "system", "content": p.SYSTEM},
                                                {"role": "user", "content": "show memory"}])
