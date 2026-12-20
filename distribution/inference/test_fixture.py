"""Exercise the HTTPS test peer only on loopback. / 只在回环地址检验 HTTPS 测试服务。"""

from contextlib import redirect_stderr, redirect_stdout
import http.client
from io import StringIO
import json
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from .fixture import Fixture, _SYSTEM
from .ratings import CASES


def post(lab, data, *, path=None):
    url = urlsplit(lab.endpoint)
    client = http.client.HTTPSConnection("127.0.0.1", url.port, timeout=5, context=lab.context)
    try:
        client.request("POST", path or url.path, data,
                       {"Authorization": "Bearer " + lab.api_key, "Content-Type": "application/json"})
        response = client.getresponse()
        return response.status, response.read()
    finally:
        client.close()


@unittest.skipUnless(sys.platform == "linux", "requires the isolated Linux lab")
class FixtureTests(unittest.TestCase):
    def test_real_adapter_all_labels(self):
        from .provider import classify
        with Fixture() as lab:
            self.assertRegex(lab.endpoint, r"^https://127\.0\.0\.1:[0-9]+/v1/chat/completions$")
            self.assertTrue(lab.context.check_hostname)
            self.assertEqual(lab.context.verify_mode, ssl.CERT_REQUIRED)
            self.assertEqual(lab.calls, 0)
            for prompt, expected in (*CASES, ("not a known request", "unknown")):
                result = classify(lab.endpoint, "paos/status-lab", lab.api_key, prompt, context=lab.context)
                self.assertEqual((result.label, result.prompt_tokens, result.completion_tokens),
                                 (expected, 48, 1))
            self.assertEqual(lab.calls, 7)

    def test_qwen_adapter_disables_thinking(self):
        from .provider import classify
        with Fixture() as lab:
            for model in ("qwen3.7-plus", "Qwen/Qwen3.7-Plus", "qwen3.7-plus-preview"):
                result = classify(lab.endpoint, model, lab.api_key, CASES[5][0], context=lab.context)
                self.assertEqual(result.label, "task")
            self.assertEqual(lab.calls, 3)

    def test_qwen_extension_requires_exact_false_and_model_match(self):
        payload = {"model": "qwen3.7-plus", "stream": False, "temperature": 0, "max_tokens": 32,
                   "messages": [{"role": "system", "content": _SYSTEM},
                                {"role": "user", "content": CASES[0][0]}]}
        with Fixture() as lab:
            for data in (payload, dict(payload, enable_thinking=True), dict(payload, enable_thinking=0),
                         dict(payload, enable_thinking=None), dict(payload, model="other", enable_thinking=False)):
                self.assertEqual(post(lab, json.dumps(data)), (400, b"{}"))
            self.assertEqual(post(lab, json.dumps(dict(payload, enable_thinking=False)))[0], 200)
            self.assertEqual(lab.calls, 6)

    def test_unauthorized_attempt_not_retried_or_logged(self):
        from .provider import classify, ProviderError
        output = StringIO()
        prompt = "do not echo this test input"
        with Fixture() as lab, redirect_stdout(output), redirect_stderr(output):
            with self.assertRaises(ProviderError) as failure:
                classify(lab.endpoint, "status-lab", "denied", prompt, context=lab.context)
            self.assertEqual(lab.calls, 1)
            self.assertFalse(output.getvalue())
            display = repr(lab) + str(failure.exception)
            self.assertFalse(prompt in display or lab.api_key in display)

    def test_other_fixture_cannot_authenticate_server(self):
        from .provider import classify, ProviderError
        with Fixture() as first, Fixture() as second:
            self.assertFalse(first.api_key == second.api_key)
            with self.assertRaises(ProviderError):
                classify(first.endpoint, "status-lab", first.api_key, CASES[0][0],
                         context=second.context)
            self.assertEqual((first.calls, second.calls), (0, 0))

    def test_bad_json_or_path_never_returns_a_label(self):
        payload = {"model": "fixture", "stream": False, "temperature": 0, "max_tokens": 32,
                   "messages": [{"role": "system", "content": _SYSTEM},
                                {"role": "user", "content": CASES[0][0]}]}
        body = json.dumps(payload)
        with Fixture() as lab:
            for data in ("{}", "[", json.dumps(dict(payload, max_tokens=True)),
                         json.dumps(dict(payload, stream=True)), json.dumps(dict(payload, model="org//bad")),
                         '{"stream":false,' + body[1:]):
                self.assertEqual(post(lab, data), (400, b"{}"))
            self.assertEqual(post(lab, body, path="/v1/chat/completions?extra"), (400, b"{}"))
            self.assertEqual(post(lab, body)[0], 200)
            self.assertEqual(lab.calls, 8)

    def test_closes_listener_and_rejects_reuse(self):
        lab = Fixture()
        with self.assertRaisesRegex(RuntimeError, "synthetic interruption"):
            with lab:
                port = urlsplit(lab.endpoint).port
                raise RuntimeError("synthetic interruption")
        self.assertFalse(lab.api_key)
        self.assertFalse(lab._worker.is_alive())
        with socket.socket() as stream:
            stream.settimeout(1)
            self.assertNotEqual(stream.connect_ex(("127.0.0.1", port)), 0)
        with self.assertRaises(ValueError):
            with lab:
                self.fail("fixture was reused")

    def test_key_material_removed_even_on_generation_failure(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("openssl", 10)) as issue:
            with self.assertRaises(subprocess.TimeoutExpired):
                with Fixture():
                    self.fail("listener started")
            workspace = Path(issue.call_args.kwargs["cwd"])
            self.assertEqual(workspace.parent, Path("/dev/shm"))
            self.assertFalse(workspace.exists())

    def test_timeout_bounded_and_temporary_material_removed_before_listen(self):
        paths = []
        make_dir = tempfile.TemporaryDirectory

        def track(**kwargs):
            folder = make_dir(**kwargs)
            paths.append(Path(folder.name))
            return folder

        with patch.object(tempfile, "TemporaryDirectory", side_effect=track), Fixture() as lab:
            self.assertTrue(paths and all(not p.exists() for p in paths))
            with socket.create_connection(("127.0.0.1", urlsplit(lab.endpoint).port), timeout=5) as peer:
                self.assertEqual(peer.recv(1), b"")
            self.assertEqual(lab.calls, 0)


if __name__ == "__main__":
    unittest.main()
