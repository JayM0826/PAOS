"""Memory-only guest framing checks. No DNS, sockets or credential files.
仅用内存替身验证来宾协议，不联网、不访问凭据文件。
"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from . import alpha_guest as guest


_REAL_QUERY = guest.guest_status.query
_FIELDS = dict(host="api.example.org", model="sample", pin="a"*64,
               ca_pem="-----BEGIN CERTIFICATE-----\nsynthetic\n-----END CERTIFICATE-----\n")
_CONFIG = json.dumps(_FIELDS).encode("ascii")+b"\n"
_VALUE = b"synthetic-only\n"


def _query(host, model, pin, ca_pem, read_key):
    if read_key() != "synthetic-only":
        raise ValueError("wrong fixture")
    return guest.provider.Reply("system", 64, 2)


class AlphaGuest(unittest.TestCase):
    def setUp(self):
        self.uid = self.enterContext(patch.object(guest.os, "geteuid", return_value=1101, create=True))
        self.gid = self.enterContext(patch.object(guest.os, "getegid", return_value=1101, create=True))
        self.storage = self.enterContext(patch.object(guest.os, "statvfs", create=True))
        self.storage.return_value = SimpleNamespace(f_bavail=2048, f_frsize=4096)
        self.socket = self.enterContext(patch.object(guest.socket, "socket"))
        self.channel = MagicMock()
        self.socket.return_value.__enter__.return_value = self.channel
        dns = self.enterContext(patch.object(guest.socket, "getaddrinfo", side_effect=AssertionError))
        self.addCleanup(dns.assert_not_called)
        self.query = self.enterContext(patch.object(guest.guest_status, "query", side_effect=_query))

    def invoke(self, *chunks, stage=None):
        self.channel.recv.side_effect = [*chunks, b""]
        with redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out:
            code = guest.main()
        self.assertEqual(err.getvalue(), "")
        self.assertEqual(code, int(stage is not None))
        raw = out.getvalue()
        self.assertEqual(raw.count("\n"), 1)
        for forbidden in ("synthetic", "private", _FIELDS["host"], _FIELDS["pin"]):
            self.assertNotIn(forbidden, raw)
        if stage:
            self.assertEqual(raw, f"PAOS_ALPHA_ERROR {stage}\n")
            return
        self.assertTrue(raw.startswith("PAOS_ALPHA "))
        return json.loads(raw.split(" ", 1)[1])

    def test_fragmented_and_exact_threshold(self):
        response = self.invoke(_CONFIG[:10], _CONFIG[10:], _VALUE[:1], _VALUE[1:])
        self.assertEqual(response, dict(state="DONE", action="system", storage="ready",
                                        prompt_tokens=64, completion_tokens=2))
        self.socket.assert_called_once_with(guest.socket.AF_INET, guest.socket.SOCK_STREAM)
        self.channel.connect.assert_called_once_with(("10.0.2.101", 444))
        self.channel.sendall.assert_called_once_with(b"READY\n")
        self.assertEqual(self.query.call_args.args[:4], tuple(_FIELDS.values()))
        self.query.assert_called_once()
        self.storage.assert_called_once_with("/state")

    def test_guest_query_defers_ready_until_pin_match(self):
        self.query.side_effect = _REAL_QUERY
        context = MagicMock()
        tls = context.wrap_socket.return_value.__enter__.return_value
        tls.getpeercert.return_value = b"dummy-leaf"
        config = dict(_FIELDS, pin=sha256(b"dummy-leaf").hexdigest())
        body = dict(model=config["model"], choices=[dict(index=0, finish_reason="stop",
                    message=dict(role="assistant", content="system"))],
                    usage=dict(prompt_tokens=48, completion_tokens=1, total_tokens=49))
        with (patch.object(guest.guest_status, "_context", return_value=context),
              patch.object(guest.provider, "_exchange", return_value=json.dumps(body).encode()) as post):
            self.invoke(_CONFIG, stage="certificate")
            self.channel.sendall.assert_not_called()
            post.assert_not_called()
            result = self.invoke(json.dumps(config).encode()+b"\n", _VALUE)
            self.channel.sendall.assert_called_once_with(b"READY\n")
            self.assertEqual((result["prompt_tokens"], result["completion_tokens"]), (48, 1))
            post.assert_called_once()
            self.assertEqual(json.loads(post.call_args.args[5])["messages"][1]["content"],
                             "Show system storage status.")

    def test_low_storage_and_failure(self):
        self.storage.return_value.f_bavail -= 1
        self.assertEqual(self.invoke(_CONFIG, _VALUE)["storage"], "low")
        self.storage.side_effect = OSError("private")
        self.invoke(_CONFIG, _VALUE, stage="storage")

    def test_unprivileged_identity(self):
        self.uid.return_value = 0
        self.invoke(stage="identity")
        self.uid.return_value = 1101
        self.gid.return_value = 0
        self.invoke(stage="identity")
        self.socket.assert_not_called()

    def test_malformed_frames_no_ready_or_classification(self):
        for raw in (_CONFIG[:-1], _CONFIG+_VALUE, _CONFIG[:-1]+b"\r\n", b"\xff\n", b"null\n",
                    b'{"pin":"private",'+_CONFIG[1:], b" "*65536+b"x\n", b"{}\n"):
            self.invoke(raw, stage="config")
        for change in (dict(pin=0), dict(pin="f"*63), dict(host="127.0.0.1"), dict(host="api.example.org:443"),
                       dict(model="model\n"), dict(ca_pem="private"), dict(prompt="private")):
            self.invoke(json.dumps(dict(_FIELDS, **change)).encode()+b"\n", stage="config")
        self.channel.sendall.assert_not_called()
        self.query.assert_not_called()

    def test_bad_credential_frame(self):
        for raw in (b"\n", b"bad key\n", b"\xff\n", b"abc\r\n", _VALUE+_VALUE,
                    _VALUE[:-1], b"x"*513+b"\n", TimeoutError("private")):
            self.invoke(_CONFIG, raw, stage="credential")
        self.storage.assert_not_called()

    def test_repeated_callback_denied(self):
        def twice(*args):
            args[-1]()
            args[-1]()

        self.query.side_effect = twice
        self.invoke(_CONFIG, _VALUE, stage="credential")
        self.channel.sendall.assert_called_once_with(b"READY\n")
        self.query.assert_called_once()
        self.storage.assert_not_called()

    def test_deadline_and_connect_error(self):
        with patch.object(guest.time, "monotonic", side_effect=[0, 1, 16]):
            self.invoke(_CONFIG[:5], _CONFIG[5:], stage="config")
        self.channel.connect.side_effect = OSError("private")
        self.invoke(stage="connect")
        self.assertEqual(self.channel.connect.call_count, 2)
        self.query.assert_not_called()

    def test_redacted_failures(self):
        for phase in ("certificate", "policy", "private\n", "private"):
            self.query.side_effect = guest.provider.ProviderError(phase)
            self.invoke(_CONFIG, stage=phase if phase in ("certificate", "policy") else "query")
        self.channel.sendall.assert_not_called()
        self.storage.assert_not_called()

    def test_no_local_action_without_complete_system_reply(self):
        self.query.side_effect = lambda *args: guest.provider.Reply("system", 1, 1)
        self.invoke(_CONFIG, stage="response")
        for reply in (guest.provider.Reply("task", 1, 1), guest.provider.Reply("system", 1, 33),
                      SimpleNamespace(label="system", prompt_tokens=1, completion_tokens=1)):
            self.query.side_effect = lambda *args: (args[-1](), reply)[1]
            self.invoke(_CONFIG, _VALUE, stage="response")
        self.storage.assert_not_called()
