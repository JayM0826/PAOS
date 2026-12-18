"""Offline integration checks / 离线集成检查。"""

import unittest
from unittest.mock import patch

from tools.placement.reservation import Ledger
from tools.service_directory import START, Client, settlement_history as history
from tools.service_directory.preflight import approve, checked_record
from tools.service_directory.settlement_demo import CLIENT, KEY, demo
from tools.service_directory.selection import PlacementReview


class SettlementHistoryTests(unittest.TestCase):
    def setUp(self):
        self.review = PlacementReview()
        self.ledger = Ledger(12000)
        self.args = dict(now=START, invocation=KEY, consent=(True, True))
        self.approval = approve(self.review, CLIENT, **self.args)
        self.handle = self.reserve()

    def reserve(self, **changes):
        return history.reserve_tracked(self.ledger, self.review, CLIENT, self.approval,
                                       **(self.args | changes))

    def read(self):
        return history.visible_settlement(self.ledger, KEY, self.handle, CLIENT)

    def test_original_record_and_read_only_projection(self):
        with patch.object(history, "project", wraps=history.project) as project:
            self.read().clear()
            first = project.call_args.args[0]
            self.assertEqual(first.now, START)
            self.assertIs(self.reserve(now=START + 1), self.handle)
            self.assertEqual(self.read()["state"], "HELD")
            self.ledger.unknown(KEY)
            with self.assertRaises(PermissionError):
                self.reserve(now=START + 1)
            self.assertEqual(self.read()["state"], "UNKNOWN")
            self.assertEqual((self.ledger.available, self.ledger.held), (6000, 6000))
            self.ledger.settle(KEY, "zero", 0)
            self.assertEqual(self.read()["settled_amount"], 0)
            self.assertEqual((self.ledger.available, self.ledger.held), (12000, 0))
            self.assertEqual(self.review.directory._last_time, START + 1)
            for call in project.call_args_list:
                self.assertIs(call.args[0], first)

    def test_even_an_identically_linked_ledger_is_denied(self):
        other = Ledger(12000)
        binding, ceiling, record = checked_record(self.review, CLIENT, self.approval, **self.args)
        other.hold_linked(KEY, binding, ceiling, self.handle)
        for args in ((other, KEY, self.handle, CLIENT),
                     (self.ledger, "other", self.handle, CLIENT),
                     (self.ledger, KEY, type(self.handle)(), CLIENT),
                     (self.ledger, KEY, record, CLIENT),
                     (self.ledger, KEY, self.handle, Client.BUILTIN),
                     (self.ledger, KEY, self.handle, CLIENT.value)):
            with self.assertRaisesRegex(PermissionError, "^history unavailable$"):
                history.visible_settlement(*args)
        with self.assertRaises(PermissionError):
            history.reserve_tracked(other, self.review, CLIENT, self.approval, **self.args)
        self.assertEqual(self.read()["state"], "HELD")

    def test_changed_binding_and_untracked_link(self):
        binding, ceiling, _ = checked_record(self.review, CLIENT, self.approval, **self.args)
        other = Ledger(12000)
        other.hold_linked(KEY, binding, ceiling, object())
        with self.assertRaises(PermissionError):
            history.reserve_tracked(other, self.review, CLIENT, self.approval, **self.args)
        self.review.narrow(denied_egress=["a-v1-fast"])
        self.approval = approve(self.review, CLIENT, **self.args)
        with self.assertRaises(PermissionError):
            self.reserve()
        self.assertEqual(self.read()["configuration"], "a-v1-fast")
        self.assertEqual((self.ledger.available, self.ledger.held), (6000, 6000))

    def test_demo_withdrawal_and_replay(self):
        rows = demo()
        decision = dict(result="SELECTED", configuration="a-v1-fast",
                        max_charge=6000, reason="economy")
        for label in ("initial hold", "later retry", "withdrawn", "uncertain"):
            state = "UNKNOWN" if label == "uncertain" else "HELD"
            self.assertEqual(rows[label], (dict(decision, state=state, settled_amount=None),
                                           6000, 6000))
        settled = dict(decision, state="SETTLED", settled_amount=4500)
        self.assertEqual(rows["settlement"], (settled, 7500, 0))
        self.assertEqual(rows["receipt replay"], rows["settlement"])
