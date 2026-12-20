"""Offline tests only. No test invokes Codex. / 仅离线测试，测试不调用 Codex。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import adapter, cases


ANSWER = {key: field["enum"][0] for key, field in cases.schema()["properties"].items()}


def events():
    return [
        {"type": "thread.started", "thread_id": "unused"},
        {"type": "turn.started"},
        {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(ANSWER)}},
        {"type": "turn.completed", "usage": {
            "input_tokens": 8192, "cached_input_tokens": 5120,
            "output_tokens": 384, "reasoning_output_tokens": 100}},
    ]


def encode(rows):
    return b"".join(json.dumps(record).encode("ascii") + b"\n" for record in rows)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(adapter, "_executable", return_value="fake.exe"))
        self.process = self.enterContext(patch.object(adapter, "_process", side_effect=self.fake))
        self.sends = 0
        self.result = encode(events())
        self.login = b"Logged in using ChatGPT\n"
        self.feature = None
        self.version = adapter._VERSION

    def fake(self, command, work, env, *, data=b"", timeout=15):
        self.assertEqual(command[0], "fake.exe")
        self.assertFalse(list(work.iterdir()))
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("CODEX_API_KEY", env)
        self.assertNotIn("OPENAI_BASE_URL", env)
        self.assertNotIn("HTTPS_PROXY", env)
        if command[1:] == ["--version"]:
            return self.version, b""
        if "--help" in command:
            return (" ".join(command) + " --output-schema").encode(), b""
        if command[1:3] == ["features", "list"]:
            self.assertEqual(Path(env["CODEX_HOME"]).parent, work.parent)
            rows = [f"{f} stable {str(f == self.feature).lower()}" for f in adapter._OFF]
            return ("\n".join(rows) + "\nskip_host_skill_discovery experimental true").encode(), b""
        if command[1:] == ["login", "status"]:
            return b"", self.login
        self.sends += 1
        self.assertEqual(timeout, 120)
        self.assertEqual(data, cases.prompt().encode("utf-8"))
        self.assertEqual(command[-1], "-")
        self.assertEqual(command.count("exec"), 1)
        self.assertEqual(command[command.index("--sandbox") + 1], "read-only")
        self.assertEqual(command[command.index("--ask-for-approval") + 1], "never")
        for flag in ("--ignore-user-config", "--ignore-rules", "--no-subagents", "--ephemeral",
                     "--json", 'web_search="disabled"', 'forced_login_method="chatgpt"',
                     "mcp_servers={}", "project_doc_max_bytes=0"):
            self.assertIn(flag, command)
        for name in ("shell_tool", "apps", "hooks", "plugins", "computer_use", "image_generation"):
            self.assertEqual(command[command.index(name) - 1], "--disable")
        self.assertFalse({"--trust", "--search", "--cloud", "--remote", "--resume"} & set(command))
        self.schema = Path(command[command.index("--output-schema") + 1])
        self.assertEqual(self.schema.parent, work.parent)
        self.assertEqual(json.loads(self.schema.read_text("ascii")), cases.schema())
        if isinstance(self.result, Exception):
            raise self.result
        return self.result, b"private diagnostic"

    def test_preflight_never_sends(self):
        self.assertEqual(adapter.preflight(), adapter._VERSION.decode("ascii"))
        self.assertEqual(self.sends, 0)

    def test_requires_actual_consent(self):
        for value in (1, "yes", {}, False, None):
            self.assertRaises(adapter.AdapterError, adapter.run, consent=value)
        self.process.assert_not_called()

    def test_wrong_auth_version_or_features_block_before_prompt(self):
        for login in (b"", b"Not logged in", b"Logged in using an API key", self.login + b"extra"):
            with patch.object(self, "login", login):
                self.assertRaises(adapter.AdapterError, adapter.run, consent=True)
        for flag in ("shell_tool", "apps", "plugins", "hooks", "computer_use"):
            with patch.object(self, "feature", flag):
                self.assertRaises(adapter.AdapterError, adapter.run, consent=True)
        self.version = b"codex-cli 0.0.1"
        self.assertRaises(adapter.AdapterError, adapter.run, consent=True)
        self.assertEqual(self.sends, 0)

    def test_one_fixed_turn(self):
        with patch.dict(os.environ, dict.fromkeys(("CODEX_API_KEY", "OPENAI_API_KEY",
                                                  "HTTPS_PROXY", "OPENAI_BASE_URL"), "unused")):
            result = adapter.run(consent=True)
        self.assertEqual(self.sends, 1)
        self.assertFalse(self.schema.parent.exists())
        self.assertEqual(result.answer, ANSWER)
        self.assertNotIn("system", repr(result))
        self.assertEqual((result.input_tokens, result.cached_input_tokens,
                          result.output_tokens, result.reasoning_output_tokens), (8192, 5120, 384, 100))
        self.assertGreaterEqual(result.latency_ms, 0)

    def test_no_retry_or_raw_output(self):
        for failure in (subprocess.TimeoutExpired("private diagnostic", 120),
                        PermissionError("private diagnostic"), b"private diagnostic"):
            self.result = failure
            before = self.sends
            output = StringIO()
            with redirect_stdout(output), redirect_stderr(output), self.assertRaises(adapter.AdapterError) as caught:
                adapter.run(consent=True)
            self.assertNotIn("private", str(caught.exception))
            self.assertIsNone(caught.exception.__context__)
            self.assertEqual(output.getvalue(), "")
            self.assertEqual(self.sends, before + 1)

    def test_reject_tools_extra_turns_and_errors(self):
        for extra in (events()[1], events()[2], events()[3], {"type": "error"},
                      {"type": "turn.failed"}, {"type": "unknown"}):
            rows = events()
            rows.insert(2, extra)
            self.result = encode(rows)
            self.assertRaises(adapter.AdapterError, adapter.run, consent=True)
        for action in ("command_execution", "web_search", "mcp_tool_call", "file_change"):
            rows = events()
            rows.insert(2, {"type": "item.completed", "item": {"type": action}})
            self.result = encode(rows)
            self.assertRaises(adapter.AdapterError, adapter.run, consent=True)

    def test_strict_schema_size_and_json(self):
        for raw in ("", "{", "[]", "{}", json.dumps(dict(ANSWER, extra="x")),
                    json.dumps(dict(ANSWER, i2="other")), json.dumps(ANSWER) + " " * 1024,
                    '{"i0":"system",' + json.dumps(ANSWER)[1:]):
            rows = events()
            rows[2]["item"]["text"] = raw
            self.result = encode(rows)
            self.assertRaises(adapter.AdapterError, adapter.run, consent=True)
        before = self.sends
        with patch.object(cases, "prompt", return_value="x" * 3072):
            self.assertRaises(adapter.AdapterError, adapter.run, consent=True)
        self.assertEqual(self.sends, before)

    def test_official_nonfatal_warning_and_cache_writes(self):
        warning = {"type": "item.completed", "item": {
            "id": "private-id", "type": "error", "severity": "warning", "message": "private warning"}}
        rows = events()
        rows[2]["item"]["phase"] = "final_answer"
        rows[-1]["usage"]["cache_write_input_tokens"] = 128
        for index in (1, 2, 3):
            self.result = encode(rows[:index] + [warning] + rows[index:])
            result = adapter.run(consent=True)
            self.assertEqual(result.answer, ANSWER)
            self.assertEqual((result.warning_count, result.cache_write_input_tokens), (1, 128))
            observed = adapter.extract(self.result)
            self.assertEqual(observed.reason, "ok")
            self.assertEqual(observed.events["warning"], 1)
            self.assertNotIn("private", str((observed.events, observed.usage, observed.answer)))
        for field, value in (("severity", "fatal"), ("extra", True), ("message", 1)):
            modified = dict(warning, item=dict(warning["item"], **{field: value}))
            bad = encode(rows[:1] + [modified] + rows[1:])
            self.assertIsNone(adapter.extract(bad).answer)

    def test_offline_extraction_never_scores_and_suppresses_untrusted_content(self):
        with patch.object(cases, "score", side_effect=AssertionError) as score:
            for action in sorted(adapter._TOOLS | {"private action"}):
                rows = events()
                rows.insert(2, {"type": "item.started", "item": {"type": action}})
                record = adapter.extract(encode(rows))
                self.assertIsNone(record.answer)
                self.assertEqual(record.reason, "tool" if action in adapter._TOOLS else "envelope")
                self.assertEqual(record.usage["input_tokens"], 8192)
                self.assertNotIn("private", str(record.events))
            rows = events()
            rows[-1].pop("usage")
            record = adapter.extract(encode(rows))
            self.assertEqual(record.reason, "usage")
            self.assertEqual(record.answer, ANSWER)
            self.assertIsNone(record.usage)
            rows[-1]["usage"] = dict(events()[-1]["usage"], private=3)
            self.assertIsNone(adapter.extract(encode(rows)).usage)
            rows[2]["item"]["phase"] = "commentary"
            self.assertIsNone(adapter.extract(encode(rows)).answer)
            score.assert_not_called()
        self.process.assert_not_called()

    def test_exact_terminal_event_and_unambiguous_final(self):
        rows = events()
        for invalid in (rows[:-1], rows + [rows[-1]], rows + [{"type": "error"}],
                        rows[1:], rows + rows, rows[:2] + rows[2:] + rows[2:]):
            record = adapter.extract(encode(invalid))
            self.assertIsNone(record.answer)
            self.assertNotEqual(record.reason, "ok")
        for malformed in (b"", b"{}", b"\xff", b"\0", b"[]", b"x" * (128 * 1024 + 1)):
            self.assertIsNone(adapter.extract(malformed).answer)
        self.process.assert_not_called()

    def test_egress_pins(self):
        for method, changed in (("prompt", "edited"), ("schema", {"additional": "field"})):
            with patch.object(cases, method, return_value=changed), self.assertRaises(adapter.AdapterError):
                adapter.run(consent=True)
            self.assertEqual(self.sends, 0)

    def test_usage_counts(self):
        for key, value in (("cached_input_tokens", 9000), ("output_tokens", True),
                           ("reasoning_output_tokens", 400), ("input_tokens", -1)):
            rows = events()
            rows[-1]["usage"][key] = value
            self.result = encode(rows)
            self.assertRaises(adapter.AdapterError, adapter.run, consent=True)
        rows = events()
        rows[-1]["usage"].pop("reasoning_output_tokens")
        rows.insert(2, {"type": "item.completed", "item": {"type": "reasoning"}})
        self.result = encode(rows)
        self.assertIsNone(adapter.run(consent=True).reasoning_output_tokens)
        rows[-1]["usage"].pop("cached_input_tokens")
        self.result = encode(rows)
        self.assertRaises(adapter.AdapterError, adapter.run, consent=True)


class BoundedPipeTests(unittest.TestCase):
    def test_offline_children(self):
        # Fixed Python fixtures exercise real pipe pressure, without invoking the CLI.
        # 固定 Python 测试进程验证管道背压，不运行 CLI。
        with tempfile.TemporaryDirectory() as work:
            def call(code, timeout=5):
                return adapter._process([sys.executable, "-IBc", code], work,
                                        adapter._environment(work), data=b"A", timeout=timeout)

            self.assertEqual(call("import sys; print(sys.stdin.read())")[0].strip(), b"A")
            self.assertRaises(ValueError, call, "import time; time.sleep(3)", .15)
            self.assertRaises(ValueError, call, "print('x'*140000)")
            self.assertRaises(ValueError, call, "import sys;sys.stderr.write('x'*140000)")
            self.assertRaises(ValueError, call, "raise SystemExit(1)")
