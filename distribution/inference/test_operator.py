"""Operator consent and accounting with a disposable file and mocked provider.
仅使用临时测试文件与模拟推理，检查操作员授权及费用边界。
"""

from contextlib import chdir, contextmanager, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from . import __main__ as operator
from . import provider, ratings
from .budget import Ledger
from .runtime import Target


ENDPOINT = "https://api.example.org/v1/chat/completions"
SENTINEL = "disposable-operator-test-input"
TARGET = Target(ENDPOINT, "sample", "v1", 1000, 2000)


def args(command, **overrides):
    fields = dict(endpoint=ENDPOINT, model="sample", revision="v1", input_rate=1000, output_rate=2000)
    fields.update(overrides)
    argv = [command]
    for key, value in fields.items():
        if value is not None:
            argv.extend(("--" + key.replace("_", "-"), str(value)))
    return argv


class Offline(TestCase):
    def setUp(self):
        # No path in this suite is allowed to contact a real provider or resolver.
        # 本套检查禁止访问任何线上推理服务或解析器。
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError("network")))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(operator, "_read_key", wraps=operator._read_key))
        self.send = self.enterContext(patch.object(provider, "classify"))
        self.send.side_effect = self.answer

    @staticmethod
    def answer(endpoint, model, api_key, prompt, **kwargs):
        if endpoint != ENDPOINT or model != "sample" or api_key != SENTINEL:
            raise ValueError("unexpected request")
        return provider.Reply(dict(ratings.CASES).get(prompt, "unknown"), 48, 1)

    def call(self, argv, *, success=False):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = operator.main(argv)
        self.assertIs(type(code), int)
        self.assertEqual(code == 0, success, (out.getvalue(), err.getvalue()))
        for text in (out.getvalue(), err.getvalue()):
            self.assertNotIn(SENTINEL, text)
            self.assertNotIn("Traceback", text)
            self.assertNotIn("private-key-test", text)
            self.assertNotIn("check memory usage", text)
            for prompt, _ in ratings.CASES:
                self.assertNotIn(prompt, text)
        return out.getvalue()


class QuoteTests(Offline):
    def test_quote_offline_reproducible_and_bound(self):
        base = json.loads(self.call(args("quote"), success=True))
        self.assertEqual(base["config"], TARGET.config)
        self.assertEqual(base["ceiling"], 320)
        explicit = args("quote", input_limit=256, max_tokens=32)
        self.assertEqual(json.loads(self.call(explicit, success=True))["config"], TARGET.config)
        for changed in (dict(input_rate=999), dict(output_rate=2001), dict(input_limit=255),
                 dict(max_tokens=31), dict(revision="v2"), dict(model="org/sample")):
            quote = json.loads(self.call(args("quote", **changed), success=True))
            self.assertNotEqual(quote["config"], TARGET.config)
        self.read.assert_not_called()
        self.send.assert_not_called()

    def test_malformed_options_are_redacted_without_exit(self):
        for argv in (args("quote", endpoint=ENDPOINT + "?key=" + SENTINEL),
                     args("quote", endpoint="http://api.example.org/chat/completions"),
                     args("quote", input_rate=SENTINEL), args("quote", output_rate=-1),
                     args("quote", model=None), args("quote", max_tokens=257),
                     args("quote", input_limit=0), args("quote", api_key=SENTINEL),
                     args("online", prompt=SENTINEL), [SENTINEL]):
            self.call(argv)
        self.read.assert_not_called()
        self.send.assert_not_called()


@skipUnless(sys.platform == "linux", "Linux credential ownership and private ledger")
class OnlineTests(Offline):
    def setUp(self):
        super().setUp()
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.key = self.root / "private-key-test"
        self.key.write_text(SENTINEL + "\n", encoding="ascii")
        self.key.chmod(0o600)
        self.ledger = self.root / "account.db"

    def online(self, **changes):
        fields = dict(approve_config=TARGET.config, invocation="operator1",
                      ledger=self.ledger, cap=1000, key_file=self.key, case="single")
        return args("online", **{**fields, **changes})

    def test_preflight_denials_do_not_read_credential(self):
        cases = (dict(approve_config=None), dict(approve_config="0" * 64),
                 dict(approve_config=SENTINEL), dict(model="changed"), dict(revision="v2"),
                 dict(endpoint=ENDPOINT.replace("api.", "new.")), dict(cap=319),
                 dict(max_tokens=31), dict(input_limit=255), dict(output_rate=1),
                 dict(invocation="bad/id"), dict(case=SENTINEL),
                 dict(prompt=SENTINEL), dict(key_file=None), dict(invocation="i" * 57),
                 dict(ledger=self.key))
        for i, changed in enumerate(cases):
            self.ledger = self.root / f"account-{i}"
            self.call(self.online(**changed))
        self.read.assert_not_called()
        self.send.assert_not_called()

    def test_ledger_requires_absolute_path(self):
        with chdir(self.root):
            self.call(self.online(ledger="relative.db"))
            self.assertFalse(Path("relative.db").exists())
        self.read.assert_not_called()
        self.send.assert_not_called()

    def test_private_file_required(self):
        linked = self.root / "alias"
        linked.symlink_to(self.key)
        opened = []
        original = os.fdopen

        @contextmanager
        def trace(*args, **kwargs):
            with original(*args, **kwargs) as source:
                view = Mock(wraps=source)
                opened.append(view)
                yield view

        with chdir(self.root), patch.object(os, "fdopen", trace):
            for path in (linked, self.root, Path("relative-key-file"), self.root / "absent"):
                with self.assertRaises((OSError, ValueError)):
                    operator._read_key(str(path))
            self.key.chmod(0o640)
            with self.assertRaises((OSError, ValueError)):
                operator._read_key(str(self.key))
            self.key.chmod(0o600)
            os.link(self.key, self.root / "hard-link")
            with self.assertRaises((OSError, ValueError)):
                operator._read_key(str(self.key))
            for source in opened:
                source.read.assert_not_called()
        self.send.assert_not_called()

    def test_unsafe_key_denied_and_reservation_not_spent(self):
        self.key.chmod(0o604)
        self.call(self.online())
        self.send.assert_not_called()
        if self.ledger.exists():
            self.assertEqual(Ledger(str(self.ledger), 1000).remaining(), 1000)

    def test_key_material_errors_are_redacted(self):
        for i, body in enumerate((b"", b"bad\nkey", b"x" * 513, b"x\x00", b"\xff")):
            self.key.write_bytes(body)
            self.call(self.online(invocation=f"credential-{i}"))
        self.send.assert_not_called()

    def test_single_settled_once_without_repeat_key_access(self):
        self.call(self.online(), success=True)
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(self.send.call_args.args[3], ratings.CASES[0][0])
        self.assertEqual(Ledger(str(self.ledger), 1000).state("operator1.eval.1"), "SETTLED")
        self.assertEqual(Ledger(str(self.ledger), 1000).remaining(), 950)
        self.read.reset_mock()
        self.call(self.online())
        self.call(self.online(cap=1001, invocation="changed-cap"))
        self.read.assert_not_called()
        self.assertEqual(self.send.call_count, 1)
        data = self.ledger.read_bytes()
        self.assertNotIn(SENTINEL.encode(), data)
        for prompt, _ in ratings.CASES:
            self.assertNotIn(prompt.encode(), data)

    def test_rated_preflight_covers_seven_calls(self):
        self.call(self.online(case="rated", cap=7 * TARGET.ceiling - 1))
        self.read.assert_not_called()
        self.send.assert_not_called()

    def test_rated_fixed_six_then_one_only(self):
        approved = self.online(case="rated", cap=7 * TARGET.ceiling)
        self.call(approved, success=True)
        prompts = [call.args[3] for call in self.send.call_args_list]
        self.assertEqual(prompts[:6], [q for q, _ in ratings.CASES])
        self.assertEqual(len(prompts), 7)
        self.assertEqual(prompts[-1], "check memory usage")
        self.assertEqual(Ledger(str(self.ledger), 2240).remaining(), 2240 - 350)
        self.assertEqual(Ledger(str(self.ledger), 2240).state("operator1.task"), "SETTLED")
        self.read.reset_mock()
        self.call(approved)
        self.read.assert_not_called()
        self.assertEqual(self.send.call_count, 7)

    def test_case_switch_cannot_reuse_a_settled_invocation(self):
        self.call(self.online(case="single", cap=4000), success=True)
        self.read.reset_mock()
        self.call(self.online(case="rated", cap=4000))
        self.assertEqual(self.send.call_count, 1)
        self.read.assert_not_called()
        self.assertEqual(Ledger(str(self.ledger), 4000).remaining(), 3950)

    def test_interrupted_rating_does_not_attempt_followups(self):
        self.send.side_effect = [provider.Reply("system", 48, 1), provider.ProviderError(SENTINEL)]
        self.call(self.online(case="rated", cap=4000))
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(Ledger(str(self.ledger), 4000).remaining(), 4000 - 50 - 320)
        self.read.reset_mock()
        self.call(self.online(case="single", cap=4000))
        self.assertEqual(self.send.call_count, 2)
        self.read.assert_not_called()

    def test_uncertainty_holds_the_ceiling_no_retry(self):
        self.send.side_effect = provider.ProviderError(SENTINEL)
        self.call(self.online())
        self.assertEqual(Ledger(str(self.ledger), 1000).remaining(), 680)
        self.read.reset_mock()
        self.call(self.online())
        self.read.assert_not_called()
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(Ledger(str(self.ledger), 1000).remaining(), 680)
