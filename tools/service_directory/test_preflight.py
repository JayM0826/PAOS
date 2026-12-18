"""Synthetic consent regression tests / 模拟同意与重新选择。"""

import unittest
from unittest.mock import Mock, patch

from tools.placement import planner
from tools.service_directory import DIRECTORY, EDITOR, OPERATION, REVISION, START, Client
from tools.service_directory.capture import capture
from tools.service_directory.preflight import approve, reserve
from tools.service_directory.selection import PlacementReview


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.review = PlacementReview()
        self.client = Client.THIRD_PARTY
        self.args = dict(now=START, invocation="patch-1", consent=(True, True))
        self.approval = approve(self.review, self.client, **self.args)
        self.ledger = Mock(spec=["hold"])
        self.ledger.hold.return_value = "HELD"

    def denied(self, **changes):
        args = dict(review=self.review, client=self.client, approval=self.approval, **self.args)
        with self.assertRaises((PermissionError, ValueError)):
            reserve(self.ledger, **(args | changes))
        self.ledger.hold.assert_not_called()

    def test_retry_without_invocation_rights(self):
        for now in (START, START + 1):
            self.assertEqual(reserve(self.ledger, self.review, self.client, self.approval,
                                     **(self.args | dict(now=now))), "HELD")
        first, retry = self.ledger.hold.call_args_list
        self.assertEqual(first, retry)
        invocation, binding, amount = first.args
        self.assertEqual((invocation, amount), ("patch-1", 6000))
        self.assertRegex(binding, r"^[0-9a-f]{64}$")
        with self.assertRaises(PermissionError):
            self.review.directory.check_invocation(self.client, DIRECTORY, EDITOR, REVISION,
                                                   OPERATION, now=START + 1)

    def test_independent_consents(self):
        for consent in (None, (), (True,), (False, True), (True, False), (1, True),
                        (True, 1), [True, True], (True, True, True)):
            with self.assertRaises(PermissionError):
                approve(self.review, self.client, **(self.args | dict(consent=consent)))
            self.denied(consent=consent)

    def test_scope_and_forgery(self):
        for invocation in ("patch-2", "", "x" * 65, "bad id", True, None):
            self.denied(invocation=invocation)
        self.denied(client=Client.BUILTIN)
        self.denied(client=self.client.value)
        self.denied(review=PlacementReview())
        self.denied(approval=type(self.approval)())
        self.denied(approval=capture(self.review, self.client, now=START))
        self.denied(now=True)
        self.denied(now=START - 1)

    def test_new_destination_requires_new_approval(self):
        self.review.narrow(denied_egress=["a-v1-fast"])
        self.denied()
        fresh = approve(self.review, self.client, **self.args)
        reserve(self.ledger, self.review, self.client, fresh, **self.args)
        self.assertEqual(self.ledger.hold.call_args.args[2], 9000)

    def test_expired_evidence(self):
        self.denied(now=START + 60)
        self.denied(now=START)

    def test_withdrawal(self):
        self.review.directory.withdraw(Client.PUBLISHER, DIRECTORY, EDITOR, REVISION, now=START)
        self.denied()

    def test_revocation(self):
        self.review.directory.revoke(self.client)
        self.denied()

    def test_same_winner_changed_inputs(self):
        with patch.dict(planner.FIXTURE["profiles"]["a-v1-fast"], max_charge=6001):
            self.denied()
        policy = planner.FIXTURE["policy"]
        with patch.dict(policy, cap=policy["cap"] + 1):
            self.denied()
        with patch.object(planner, "load_evidence", return_value={}):
            self.denied()
