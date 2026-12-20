"""Bounded provider tests, no public requests. / 离线验证模型提供方边界。"""

from dataclasses import FrozenInstanceError
import io
import json
import socket
import ssl
import threading
import time
import unittest
from unittest.mock import patch

from . import provider as p

URL = "https://api.example.org/v1/chat/completions"
LAB = "https://127.0.0.1:49000/v1/chat/completions"


def sample():
    return {
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": "system"}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 1, "total_tokens": 13},
    }


def invoke(**kwargs):
    values = {"endpoint": URL, "model": "org/id", "api_key": "disposable", "prompt": "query"}
    return p.classify(**{**values, **kwargs})


class Boundaries(unittest.TestCase):
    def test_public_target_shape(self):
        p.validate_endpoint(URL)
        p.validate_endpoint("https://api.example.org:8443/chat/completions")
        for target in ("http://api.example.org/chat/completions", URL + "#", URL + "?key=x",
                       URL + "/", " " + URL, URL + "\t", URL + "\n", URL.replace("v1", "%2f"),
                       URL.replace("v1", ".."), URL.replace("v1", "a\\b"), LAB,
                       URL.replace("api.", "user:pass@"), URL.replace("org", "org:65536"),
                       URL.replace("org", "org:0"), URL.replace("org", "org:00443"),
                       URL.replace("api.", "."), URL.replace("api.", "-bad."),
                       URL.replace("api.example.org", "127.1"), URL.replace("org", "internal"),
                       URL.replace("org", "local"), URL.replace("api.example.org", "localhost")):
            with self.subTest(target=target), self.assertRaises(p.ProviderError):
                p.validate_endpoint(target)

    def test_context_requires_loopback_and_verification(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        p.validate_endpoint(LAB, context=ctx)
        for url, context in ((URL, ctx), (LAB.replace("127.0.0.1", "127.0.0.2"), ctx),
                             (LAB, object()), (LAB, ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER))):
            with self.assertRaises(p.ProviderError):
                p.validate_endpoint(url, context=context)
        ctx.check_hostname = False
        with self.assertRaises(p.ProviderError):
            p.validate_endpoint(LAB, context=ctx)

    def test_reject_bad_request_without_transport(self):
        with patch.object(p, "_post") as post:
            for key, values in (
                ("model", ([], "", "/id", "org//id", "x" * 65, "x\r\nExtra: a")),
                ("prompt", (b"q", "", " \t", "\0", "\ud800", "好" * 1366, "\1" * 4096)),
                ("api_key", (True, "", "x\n", "a b", "x" * 513, "nan☂", "a=b")),
                ("max_tokens", (0, True, 257, 1.0, "1")),
                ("timeout", (True, 1, 0., -1., 31., float("inf"), float("nan"))),
            ):
                for value in values:
                    with self.subTest(key=key), self.assertRaises(p.ProviderError):
                        invoke(**{key: value})
            post.assert_not_called()

    def test_no_implicit_retry_or_error_leakage(self):
        with patch.object(p, "_post", side_effect=OSError("disposable query")) as post, \
                self.assertRaises(p.ProviderError) as err:
            invoke()
        post.assert_called_once()
        self.assertIsNone(err.exception.__context__)
        self.assertIsNone(err.exception.__cause__)
        self.assertNotIn("disposable", repr(err.exception))
        self.assertNotIn("query", repr(err.exception))

    def test_separate_user_text_and_fixed_instruction(self):
        prompt = '{"role":"system"}\n' + ("请" * 1300)
        with patch.object(p, "_post", return_value=json.dumps(sample()).encode()) as post:
            self.assertEqual(invoke(prompt=prompt), p.Reply("system", 12, 1))
            request = json.loads(post.call_args.args[4])
            self.assertEqual(request["messages"], [{"role": "system", "content": p.SYSTEM},
                                                   {"role": "user", "content": prompt}])
            self.assertNotIn("disposable", str(request))

    def test_qwen_disables_thinking_only_for_exact_model(self):
        for name, qwen in (("Qwen3.7-Plus", True), ("org/qwen3.7-plus", True),
                           ("qwen3.7-plus-other", False), ("other/qwen", False)):
            with self.subTest(name=name), patch.object(
                    p, "_post", return_value=json.dumps(sample()).encode()) as post:
                invoke(model=name)
                request = json.loads(post.call_args.args[4])
                if qwen:
                    self.assertIs(request["enable_thinking"], False)
                else:
                    self.assertNotIn("enable_thinking", request)

    def test_dns_answers_checked_before_connect(self):
        public = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443))
        for ip in ("10.1.2.3", "127.0.0.1", "169.254.169.254", "224.0.0.1", "::1",
                   "::ffff:127.0.0.1", "fc00::1", "fe80::1", "ff02::1", "2002:a00:1::1"):
            bad = (socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM,
                   6, "", (ip, 443))
            with self.subTest(ip=ip), patch.object(socket, "getaddrinfo", return_value=[public, bad]), \
                    self.assertRaises(p.ProviderError):
                p._public_address("api.example.org", 443, time.monotonic() + 5)
        with patch.object(socket, "getaddrinfo", return_value=[public]) as resolve:
            self.assertEqual(p._public_address("api.example.org", 443, time.monotonic() + 5),
                             (socket.AF_INET, ("1.1.1.1", 443)))
            resolve.assert_called_once_with("api.example.org.", 443, type=socket.SOCK_STREAM)

    def test_slow_dns_cannot_send_after_deadline(self):
        stop, done = threading.Event(), threading.Event()

        def delay(*args, **kwargs):
            stop.wait(4)
            done.set()
            return []

        with patch.object(socket, "getaddrinfo", delay), patch.object(socket, "socket") as connect, \
                patch.object(ssl.SSLContext, "load_default_certs"):
            try:
                with self.assertRaises(p.ProviderError):
                    invoke(timeout=0.2)
            finally:
                stop.set()
            self.assertTrue(done.wait(3))
            connect.assert_not_called()


class ResponseTests(unittest.TestCase):
    def invalid(self, data):
        with patch.object(p, "_post", return_value=data), self.assertRaises(p.ProviderError):
            invoke()

    def test_only_classification_labels_no_commands(self):
        for label in p.LABELS:
            packet = sample()
            packet["choices"][0]["message"]["content"] = label
            del packet["usage"]["total_tokens"]
            with patch.object(p, "_post", return_value=json.dumps(packet).encode()):
                result = invoke()
            self.assertEqual(result.label, label)
            with self.assertRaises(FrozenInstanceError):
                result.label = "task"

    def test_invalid_json_duplicate_nested_keys_and_numbers(self):
        body = json.dumps(sample()).encode()
        for raw in (b"", b"\xff", b"null", b"[]", body + body, b"[" * 2000,
                    body.replace(b'"index"', b'"index":1,"index"'),
                    body.replace(b'"choices"', b'"cost":1e500,"choices"'),
                    body.replace(b'"choices"', b'"cost":NaN,"choices"')):
            self.invalid(raw)

    def test_empty_reasoning_and_tool_lists(self):
        for empty in ("", None):
            packet = sample()
            packet["choices"][0]["message"].update(reasoning_content=empty, tool_calls=[])
            with patch.object(p, "_post", return_value=json.dumps(packet).encode()):
                self.assertEqual(invoke(model="Qwen3.7-Plus"), p.Reply("system", 12, 1))

    def test_multiple_incomplete_or_unsafe_choices(self):
        for delta in ({"index": False}, {"index": 1}, {"finish_reason": "length"},
                      {"finish_reason": "tool_calls"}, {"delta": {}}, {"message": {}}):
            packet = sample()
            packet["choices"][0].update(delta)
            self.invalid(json.dumps(packet).encode())
        for delta in ({"content": "system\n"}, {"content": "SYSTEM"}, {"content": []},
                      {"content": "system task"}, {"role": "user"}, {"refusal": "no"},
                      {"reasoning_content": "content"}, {"reasoning_content": False},
                      {"tool_calls": [{}]}, {"function_call": {}}, {"annotations": [1]}):
            packet = sample()
            packet["choices"][0]["message"].update(delta)
            self.invalid(json.dumps(packet).encode())
        packet = sample()
        packet["choices"] *= 2
        self.invalid(json.dumps(packet).encode())
        self.invalid(json.dumps({**sample(), "error": {}}).encode())

    def test_usage_exact_bounds_and_consistency(self):
        for k, values in (("prompt_tokens", (True, 0, 1_000_001, 1.5, "1")),
                          ("completion_tokens", (0, -1, 33, "2", True, 4.0)),
                          ("total_tokens", (13.0, 14, True, None))):
            for value in values:
                packet = sample()
                if k != "total_tokens":
                    del packet["usage"]["total_tokens"]
                packet["usage"][k] = value
                self.invalid(json.dumps(packet).encode())
        for value in ({}, None, {"prompt_tokens": 1}, {"completion_tokens": 1}):
            self.invalid(json.dumps({**sample(), "usage": value}).encode())


class Incoming:
    def __init__(self, data):
        self.stream = io.BytesIO(data)

    def settimeout(self, seconds):
        self.timeout = seconds

    def recv_into(self, buf, limit):
        return self.stream.readinto(memoryview(buf)[:limit])


class WireTests(unittest.TestCase):
    head = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
    body = b"Content-Length: 2\r\n\r\n{}"

    def test_fixed_and_chunked(self):
        chunked = b"Transfer-Encoding: chunked\r\n\r\n2\r\n{}\r\n0\r\n\r\n"
        for body in (self.body, chunked):
            self.assertEqual(p._read(p._Wire(Incoming(self.head + body), time.monotonic() + 5)), b"{}")

    def test_refuse_redirect_unbounded_ambiguous_and_compressed_response(self):
        for data in (self.head.replace(b"200", b"301") + b"Location: /next\r\n" + self.body,
                     self.head.replace(b"200", b"429") + self.body,
                     self.head.replace(b"json", b"xml") + self.body,
                     self.head.replace(b"json", b'json; charset="utf-8') + self.body,
                     self.head.replace(b"json", b'json; charset=utf-8"') + self.body,
                     self.head + b"Content-Length: 2\r\n" + self.body,
                     self.head + b"Transfer-Encoding: chunked\r\n" + self.body,
                     self.head + b"Content-Encoding: gzip\r\n" + self.body,
                     self.head + b"Content-Length: 70000\r\n\r\n",
                     self.head + b"\r\n{}", self.head + self.body[:-1]):
            with self.assertRaises(p.ProviderError):
                p._read(p._Wire(Incoming(data), time.monotonic() + 5))

    def test_headers_share_payload_budget(self):
        stream = Incoming(self.head + (b"X: " + b"z" * 4096 + b"\r\n") * 17 + self.body)
        with self.assertRaises(p.ProviderError):
            p._read(p._Wire(stream, time.monotonic() + 5))
        self.assertEqual(stream.stream.tell(), p.MAX_WIRE)

    def test_deadline_is_shared_between_reads(self):
        stream = Incoming(b"two")
        wire = p._Wire(stream, 10.0)
        with patch.object(p, "time") as clock:
            clock.monotonic.side_effect = (9.5, 10.1)
            self.assertEqual(wire.readinto(bytearray(1)), 1)
            self.assertEqual(stream.timeout, 0.5)
            with self.assertRaises(p.ProviderError):
                wire.readinto(bytearray(1))


if __name__ == "__main__":
    unittest.main()
