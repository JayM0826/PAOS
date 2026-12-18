"""Offline selection history / 离线选择记录。"""

import unittest
from unittest.mock import Mock, patch

from tools.placement import planner
from tools.service_directory import START, Client
from tools.service_directory.capture import replay
from tools.service_directory.preflight import approve, checked_record, reserve
from tools.service_directory.selection import PlacementReview


class CheckedRecordTests(unittest.TestCase):
    def setUp(self):
        self.review = PlacementReview()
        self.client = Client.THIRD_PARTY
        self.args = dict(now=START, invocation="patch-1", consent=(True, True))
        self.approval = approve(self.review, self.client, **self.args)

    def check(self, **changes):
        return checked_record(self.review, self.client, self.approval, **(self.args | changes))

    def test_one_lookup_and_stable_retry(self):
        directory = self.review.directory
        with (patch.object(directory, "placement_request", wraps=directory.placement_request) as lookup,
              patch.object(planner, "load_evidence", wraps=planner.load_evidence) as evidence):
            binding, ceiling, record = self.check()
            lookup.assert_called_once()
            evidence.assert_called_once()
        self.assertEqual(replay(record), "MATCH")
        self.assertIs(record.client, self.client)
        self.assertEqual((record.now, record.max_charge, ceiling), (START, 6000, 6000))
        retry = self.check(now=START + 1)
        self.assertEqual(retry[:2], (binding, ceiling))
        self.assertEqual(retry[2].now, START + 1)
        self.assertEqual(replay(retry[2]), "MATCH")
        ledger = Mock(spec=["hold"])
        reserve(ledger, self.review, self.client, self.approval, **(self.args | dict(now=START + 1)))
        ledger.hold.assert_called_once_with("patch-1", binding, ceiling)

    def test_reselection_needs_fresh_approval(self):
        self.review.narrow(denied_egress=["a-v1-fast"])
        with self.assertRaises(PermissionError):
            self.check()
        self.approval = approve(self.review, self.client, **self.args)
        _, ceiling, record = self.check()
        self.assertEqual((ceiling, record.denied_egress), (9000, ("a-v1-fast",)))
        self.assertEqual(replay(record), "MATCH")

    def test_consent_clock_and_revocation(self):
        with self.assertRaises(PermissionError):
            self.check(consent=(True, False))
        self.check(now=START + 1)
        with self.assertRaises(ValueError):
            self.check()
        self.review.directory.revoke(self.client)
        with self.assertRaises(PermissionError):
            self.check(now=START + 1)

    def test_altered_evidence(self):
        with patch.object(planner, "load_evidence", return_value={}):
            with self.assertRaisesRegex(ValueError, "unreviewed patch inputs"):
                self.check()
