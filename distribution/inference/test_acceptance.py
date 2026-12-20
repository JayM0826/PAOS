"""Cross-module denial, accounting and uncertain delivery on loopback.
仅在回环接口联验拒绝派发、预算和未知交付。无需真实服务、凭据或消费。
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase, skipUnless
from unittest.mock import patch

from . import fixture
from .budget import BudgetError, Ledger
from .ratings import measure
from .runtime import Entry, Target, dispatch, evaluate, observe
from .schedule import Policy


@skipUnless(sys.platform == "linux", "isolated Linux HTTPS fixture")
class DispatchAcceptance(TestCase):
    """Local operator grants, deterministic status-v1 observations, no external API."""

    @classmethod
    def setUpClass(cls):
        cls.lab = cls.enterClassContext(fixture.Fixture())

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = str(self.root / "ledger")
        self.book = Ledger(self.path, 1000)
        self.initial = self.lab.calls
        self.now = 20000
        self.target = Target(self.lab.endpoint, "sample", "v1", 1000, 2000)
        self.entry = self.rated(self.target)
        self.entries = (self.entry,)
        self.policy = Policy(
            execute=True, spend=True, transfers=(self.target.config,), local_opt_in=False,
            minimum={"zh": 80, "en": 80, "overall": 80}, cap=320,
            revision="approved-1", ranking="online-first",
        )
        self.lookups = []

    def rated(self, target, answers=("system", "service", "task") * 2):
        return Entry(target, measure(target.config, target.revision, answers, self.now))

    def update(self, **fields):
        return replace(self.policy, minimum=dict(self.policy.minimum), **fields)

    def key(self, config):
        self.lookups.append(config)
        return self.lab.api_key

    def invoke(self, token, prompt="show memory usage", *, book=None):
        return dispatch(token, prompt, lambda: self.entries, lambda: self.policy,
                        self.book if book is None else book, self.key,
                        clock=lambda: self.now, context=self.lab.context)

    def test_execution_spending_transfer_and_price_each_required(self):
        approved = self.policy
        for n, fields in enumerate((dict(execute=False), dict(spend=False),
                                    dict(transfers=()), dict(cap=319))):
            self.policy = self.update(**fields)
            self.assertEqual(self.invoke(f"deny-{n}").state, "DENIED")
            self.assertEqual(self.book.remaining(), 1000)
            self.policy = approved
        self.assertEqual(self.lookups, [])
        self.assertEqual(self.lab.calls, self.initial)
        result = self.invoke("boundary")
        self.assertEqual((result.state, result.label, result.charge), ("SETTLED", "system", 50))
        self.assertEqual(self.book.remaining(), 950)
        self.assertEqual(self.lab.calls, self.initial + 1)
        self.assertEqual(self.lookups, [self.target.config])

    def test_transfer_grant_cannot_follow_another_model_or_quote(self):
        for n, fields in enumerate((dict(model="changed"), dict(revision="v2"),
                                    dict(output_rate=1000), dict(max_tokens=16))):
            target = replace(self.target, **fields)
            self.assertNotEqual(target.config, self.target.config)
            self.entries = (self.rated(target),)
            self.assertEqual(self.invoke(f"changed-{n}").state, "DENIED")
        self.assertEqual(self.lookups, [])
        self.assertEqual(self.lab.calls, self.initial)
        self.assertEqual(self.book.remaining(), 1000)

    def test_rating_must_meet_each_dimension(self):
        # Overall 83 passes. Chinese 66 fails. / 总分 83 达标，中文 66 未达标。
        self.entries = (self.rated(self.target, ("system", "service", "task",
                                                 "system", "service", "unknown")),)
        self.assertEqual(self.invoke("weak-zh").state, "DENIED")
        self.assertEqual(self.lookups, [])
        self.assertEqual(self.lab.calls, self.initial)

    def test_rerating_does_not_authorize_a_different_endpoint(self):
        with fixture.Fixture() as other:
            target = replace(self.target, endpoint=other.endpoint)
            self.assertNotEqual(target.config, self.target.config)
            self.entries = (self.rated(target),)
            self.assertEqual(self.invoke("retarget").state, "DENIED")
            self.assertEqual(other.calls, 0)
        self.assertEqual(self.lookups, [])
        self.assertEqual(self.lab.calls, self.initial)

    def after_reserve(self, token, **changes):
        reserve = Ledger.reserve

        def interleave(book, *args, **kwargs):
            result = reserve(book, *args, **kwargs)
            vars(self).update(changes)
            return result

        with patch.object(Ledger, "reserve", interleave):
            self.assertEqual(self.invoke(token).state, "DENIED")
        self.assertEqual(self.book.state(token), "CANCELED")
        self.assertEqual(self.book.remaining(), 1000)
        self.assertEqual(self.lab.calls, self.initial)

    def test_transfer_revoked_after_reservation(self):
        self.after_reserve("revoked", policy=self.update(transfers=()))

    def test_revoke_immediately_after_durable_start_prevents_delivery(self):
        start = Ledger.start

        def revoke(book, *args, **kwargs):
            result = start(book, *args, **kwargs)
            self.policy = self.update(transfers=())
            return result

        with patch.object(Ledger, "start", revoke):
            self.assertEqual(self.invoke("late").state, "UNCERTAIN")
        reopened = Ledger(self.path, 1000)
        self.assertEqual(reopened.state("late"), "STARTED")
        self.assertEqual(reopened.remaining(), 680)
        self.policy = self.update(transfers=(self.target.config,))
        self.assertEqual(self.invoke("late", book=reopened).state, "DENIED")
        self.assertEqual(self.lab.calls, self.initial)

    def test_now_at_expiry_after_reservation(self):
        self.after_reserve("expired", now=self.now + 3600)

    def test_registry_withdrawn_after_reservation(self):
        self.after_reserve("withdrawn", entries=())

    def test_policy_revision_changed_after_reservation(self):
        self.after_reserve("revised", policy=self.update(revision="approved-2"))

    def test_one_reservation_wins_across_independent_handles(self):
        path = str(self.root / "shared")
        ledger = Ledger(path, 320)
        gate = Barrier(2, timeout=10)

        def compete(token):
            handle = Ledger(path, 320)
            gate.wait()
            return self.invoke(token, book=handle).state

        with ThreadPoolExecutor(max_workers=2) as workers:
            states = list(workers.map(compete, ("race-a", "race-b")))
        self.assertCountEqual(states, ["SETTLED", "DENIED"])
        self.assertEqual(ledger.remaining(), 270)
        self.assertEqual(self.lab.calls, self.initial + 1)

    def test_bad_remote_receipt_keeps_hold_and_blocks_retry(self):
        # A second eligible model is no reason to retry an uncertain delivery.
        # 即使还有符合条件的模型，也不自动重发结果未知的任务。
        alternate = replace(self.target, model="other")
        self.entries += (self.rated(alternate),)
        self.policy = self.update(transfers=(self.target.config, alternate.config))
        original = fixture._reply

        def excess(body):
            data = json.loads(original(body))
            data["usage"].update(prompt_tokens=321, total_tokens=322)
            return json.dumps(data).encode("ascii")

        with patch.object(fixture, "_reply", excess):
            self.assertEqual(self.invoke("uncertain").state, "UNCERTAIN")
        reopened = Ledger(self.path, 1000)
        self.assertEqual(reopened.state("uncertain"), "STARTED")
        self.assertEqual(reopened.remaining(), 680)
        # Ample funds remain, but neither replay nor rebinding may send again.
        # 可用余额充足，仍禁止用原编号重发或改参再发。
        for prompt in ("show memory usage", "show running tasks"):
            self.assertEqual(self.invoke("uncertain", prompt, book=reopened).state, "DENIED")
        self.assertEqual(reopened.remaining(), 680)
        self.assertEqual(self.lab.calls, self.initial + 1)
        self.assertEqual(len(self.lookups), 1)

    def test_no_prompt_or_disposable_credential_in_receipts_or_ledger(self):
        prompt = "synthetic-private-marker-5511"
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            reply = self.invoke("privacy", prompt)
            replay = self.invoke("privacy", prompt, book=Ledger(self.path, 1000))
        self.assertEqual((reply.state, replay.state), ("SETTLED", "DENIED"))
        self.assertEqual(self.lab.calls, self.initial + 1)
        data = (repr((reply, replay)) + output.getvalue()).encode()
        data += b"".join(file.read_bytes() for file in self.root.iterdir() if file.is_file())
        self.assertFalse(prompt.encode() in data)
        self.assertFalse(self.lab.api_key.encode() in data)

    def test_settlement_interrupted_after_send_holds_the_ceiling(self):
        with patch.object(Ledger, "settle", side_effect=BudgetError("unavailable")):
            self.assertEqual(self.invoke("interrupted").state, "UNCERTAIN")
        resumed = Ledger(self.path, 1000)
        self.assertEqual(resumed.state("interrupted"), "STARTED")
        self.assertEqual(resumed.remaining(), 680)
        self.assertEqual(self.invoke("interrupted", book=resumed).state, "DENIED")
        self.assertEqual(self.lab.calls, self.initial + 1)

    def evaluate(self, prefix, *, policy=None, book=None):
        return evaluate(self.target, policy or (lambda: self.update(evaluate=True)),
                        self.book if book is None else book, self.key, prefix,
                        clock=lambda: self.now, context=self.lab.context)

    def test_ordinary_execution_grants_do_not_authorize_evaluation(self):
        result = observe(self.target, lambda: self.policy, self.book, self.key, "single", 0,
                         context=self.lab.context)
        self.assertEqual(result.state, "DENIED")
        with self.assertRaises(ValueError):
            self.evaluate("unapproved", policy=lambda: self.policy)
        self.assertEqual(self.lab.calls, self.initial)
        self.assertEqual(self.lookups, [])
        self.assertEqual(self.book.remaining(), 1000)

    def test_evaluation_sends_only_fixed_samples_and_accounts_for_each(self):
        # Independent oracle from the six Rust holdouts, never user prompts.
        # 按 Rust 留出样本独立核对出站内容，不能把用户请求当成评测。
        observed = []
        reply = fixture._reply

        def record(body):
            observed.append(json.loads(body)["messages"][1]["content"])
            return reply(body)

        with patch.object(fixture, "_reply", record):
            report = self.evaluate("assess")
        self.assertEqual(observed, [
            "show memory usage", "list registered services", "show running tasks",
            "显示内存用量", "查看服务列表", "查看任务进度",
        ])
        self.assertEqual(report, self.entry.report)
        self.assertEqual(self.lookups, [self.target.config] * 6)
        self.assertEqual(self.lab.calls, self.initial + 6)
        self.assertEqual(self.book.remaining(), 700)
        for number in range(1, 7):
            self.assertEqual(self.book.state(f"assess.{number}"), "SETTLED")
        with self.assertRaises(ValueError):
            self.evaluate("assess", book=Ledger(self.path, 1000))
        self.assertEqual(self.lab.calls, self.initial + 6)
        self.assertEqual(self.book.remaining(), 700)

    def test_evaluation_revoked_after_three_dispatches(self):
        granted = self.update(evaluate=True)

        def current():
            return self.policy if self.lab.calls >= self.initial + 3 else granted

        with self.assertRaises(ValueError):
            self.evaluate("midway", policy=current)
        self.assertEqual(self.book.remaining(), 850)
        self.assertEqual(self.lab.calls, self.initial + 3)
        self.assertEqual(self.lookups, [self.target.config] * 3)
        with self.assertRaises(ValueError):
            self.evaluate("midway")
        self.assertEqual(self.lab.calls, self.initial + 3)

    def test_five_settled_samples_cannot_produce_a_rating(self):
        # The fifth sees exactly 320. The sixth sees 270, below the ceiling.
        # 第五次恰有 320 可预留，第六次仅剩 270，不得据五次结果生成评级。
        partial = Ledger(str(self.root / "partial"), 520)
        with self.assertRaises(ValueError):
            self.evaluate("short", book=partial)
        self.assertEqual(partial.remaining(), 270)
        self.assertEqual(self.lab.calls, self.initial + 5)
        self.assertEqual(self.lookups, [self.target.config] * 5)
        self.assertEqual(partial.state("short.5"), "SETTLED")

    def test_nonpublic_text_cannot_enter_the_evaluation_path(self):
        self.entries = ()
        self.assertEqual(self.invoke("unrated", "synthetic private input").state, "DENIED")
        for index in ("synthetic private input", False, True, -1, 6, 1.0, None):
            with self.subTest(index=index), self.assertRaises(ValueError):
                observe(self.target, lambda: self.update(evaluate=True), self.book, self.key, "bad-index",
                        index, context=self.lab.context)
        self.assertEqual(self.lab.calls, self.initial)
        self.assertEqual(self.lookups, [])
        self.assertEqual(self.book.remaining(), 1000)
