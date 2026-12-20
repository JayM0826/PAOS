"""Public cases over loopback only. / 仅用公开样本及回环网络。"""

from contextlib import closing, nullcontext, redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import socket
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from ..inference import fixture, hardware, provider, ratings
from ..inference.budget import Ledger
from . import intelligence


COMPARE = "compare device memory"
SHOW = "show memory usage"


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux loopback")
class IntelligenceTests(TestCase):
    def setUp(self):
        self.root = self.enterContext(TemporaryDirectory(dir=Path("/dev/shm").resolve(strict=True)))
        self.path = Path(self.root) / "budget.db"
        self.book = Ledger(str(self.path), 1000)
        for module, method in ((socket, "getaddrinfo"), (hardware, "probe"),
                               (hardware, "classify_local")):
            guard = self.enterContext(patch.object(module, method, side_effect=AssertionError(method)))
            self.addCleanup(guard.assert_not_called)

    def test_exact_extra_case_outside_unchanged_rating_set(self):
        self.assertEqual(len(ratings.CASES), 6)
        self.assertNotIn(COMPARE, dict(ratings.CASES))
        with fixture.Fixture() as lab:
            for question, expected in ((COMPARE, "system"), (COMPARE + " ", "unknown"),
                                       ("Compare device memory", "unknown"), ("compare", "unknown")):
                reply = provider.classify(lab.endpoint, "sample", lab.api_key, question,
                                          context=lab.context)
                self.assertEqual(reply, provider.Reply(expected, 48, 1))

    def _successful(self, query, code):
        prompts = []
        classify = provider.classify

        def observe(endpoint, model, key, prompt, **options):
            prompts.append(prompt)
            return classify(endpoint, model, key, prompt, **options)

        output = StringIO()
        with patch.object(provider, "classify", observe), redirect_stdout(output), redirect_stderr(output):
            result = intelligence.route(query, self.root, lambda: True)
        self.assertEqual(result, (350, 650))
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(prompts, [q for q, _ in ratings.CASES] + [query])
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT invocation,ceiling,state,actual FROM intents ORDER BY invocation")
            ids = [f"assistant.eval.{n}" for n in range(1, 7)] + ["assistant." + code]
            self.assertEqual(rows.fetchall(), [(i, 320, "SETTLED", 50) for i in sorted(ids)])
        # Changing the command cannot turn a spent grant into a new task.
        # 变更指令不能将已经使用的授权变成新任务。
        with patch.object(intelligence, "Fixture") as setup:
            for replay in (SHOW, COMPARE):
                with self.assertRaises(ValueError):
                    intelligence.route(replay, self.root, lambda: True)
            setup.assert_not_called()
        self.assertEqual(self.book.remaining(), 650)

    def test_compare(self):
        self._successful(COMPARE, "compare")

    def test_show(self):
        self._successful(SHOW, "show")

    def test_reject_private_input_or_missing_approval_before_setup(self):
        with patch.object(intelligence, "Fixture") as setup:
            for value in (False, None, 1, "true", "y"):
                with self.assertRaises(ValueError):
                    intelligence.route(COMPARE, self.root, lambda: value)
            for query in (COMPARE.upper(), SHOW + "\n", "private sample", b"", None, True, []):
                with self.assertRaisesRegex(ValueError, "^assistant inference denied$"):
                    intelligence.route(query, self.root, lambda: True)
            setup.assert_not_called()
        self.assertEqual(self.book.remaining(), 1000)

    def test_canceled_or_missing_account_cannot_restart(self):
        self.book.reserve("assistant.eval.4", "a" * 64, 320)
        self.book.cancel("assistant.eval.4", "a" * 64)
        with patch.object(intelligence, "Fixture") as setup:
            with self.assertRaises(ValueError):
                intelligence.route(SHOW, self.root, lambda: True)
            self.path.unlink()
            with self.assertRaises(ValueError):
                intelligence.route(SHOW, self.root, lambda: True)
            setup.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_non_loopback_target_fails_before_evaluation(self):
        with patch.object(intelligence, "Fixture") as setup, patch.object(provider, "classify") as send:
            lab = setup.return_value.__enter__.return_value
            lab.endpoint = "https://example.invalid:443/v1/chat/completions"
            with self.assertRaises(ValueError):
                intelligence.route(COMPARE, self.root, lambda: True)
            send.assert_not_called()
        self.assertEqual(self.book.remaining(), 1000)

    def test_revoked_at_durable_start_blocks_task_and_preserves_hold(self):
        live = True
        start = Ledger.start

        def revoke(book, invocation, binding):
            nonlocal live
            start(book, invocation, binding)
            if invocation == "assistant.compare":
                live = False

        with patch.object(Ledger, "start", revoke), fixture.Fixture() as lab:
            # Reuse this one listener only to observe the number of requests.
            # 复用本次监听器，仅用于核对请求数量。
            with patch.object(intelligence, "Fixture", return_value=nullcontext(lab)):
                with self.assertRaises(ValueError):
                    intelligence.route(COMPARE, self.root, lambda: live)
            self.assertEqual(lab.calls, 6)
        self.assertEqual(self.book.state("assistant.compare"), "STARTED")
        self.assertEqual(self.book.remaining(), 380)

    def test_wrong_evaluation_stops_before_dispatch(self):
        classify = provider.classify

        def wrong_label(*args, **kwargs):
            classify(*args, **kwargs)
            return provider.Reply("unknown", 48, 1)

        with patch.object(provider, "classify", wrong_label):
            with self.assertRaises(ValueError):
                intelligence.route(SHOW, self.root, lambda: True)
        self.assertEqual(self.book.remaining(), 700)

    def test_unexpected_cost_stops_further_samples(self):
        classify = provider.classify

        def excess(*args, **kwargs):
            response = classify(*args, **kwargs)
            return provider.Reply(response.label, 49, 1)

        with patch.object(provider, "classify", excess):
            with self.assertRaises(ValueError):
                intelligence.route(SHOW, self.root, lambda: True)
        self.assertEqual(self.book.remaining(), 949)

    def test_wrong_task_label_or_same_price_wrong_usage(self):
        classify = provider.classify
        for bad in (provider.Reply("task", 48, 1), provider.Reply("system", 46, 2)):
            def alter(endpoint, model, key, prompt, **kwargs):
                result = classify(endpoint, model, key, prompt, **kwargs)
                return bad if prompt == COMPARE else result

            with TemporaryDirectory(dir=self.root) as root, patch.object(provider, "classify", alter):
                book = Ledger(str(Path(root) / "budget.db"), 1000)
                with self.assertRaises(ValueError):
                    intelligence.route(COMPARE, root, lambda: True)
                self.assertEqual(book.remaining(), 650)
