"""Offline integration regressions / 离线集成回归。"""

import unittest

from tools.placement.reservation import Ledger
from tools.service_directory import START, Client
from tools.service_directory.preflight import approve, reserve
from tools.service_directory.preflight_demo import demo
from tools.service_directory.selection import PlacementReview


class DemoTests(unittest.TestCase):
    def test_trace(self):
        self.assertEqual(demo(), {
            "initial": (12000, 0),
            "cloud concurrent": (6000, 6000),
            "cloud retry": (6000, 6000),
            "invocation denied": (6000, 6000),
            "unknown retry denied": (6000, 6000),
            "settled": (7500, 0),
            "receipt replay": (7500, 0),
            "stale cloud denied": (9000, 0),
            "peer over budget denied": (8999, 0),
            "peer reapproved": (0, 9000),
            "expired denied": (6000, 0),
            "withdrawn denied": (6000, 0),
        })

    def test_reapproval_cannot_replace_unresolved_hold(self):
        review = PlacementReview()
        client = Client.THIRD_PARTY
        ledger = Ledger(15000)
        args = dict(now=START, invocation="patch-2", consent=(True, True))
        cloud = approve(review, client, **args)
        reserve(ledger, review, client, cloud, **args)
        ledger.unknown("patch-2")
        review.narrow(denied_egress=["a-v1-fast"])
        peer = approve(review, client, **args)
        with self.assertRaises(PermissionError):
            reserve(ledger, review, client, peer, **args)
        self.assertEqual((ledger.available, ledger.held), (9000, 6000))

    def test_consent_loss_and_revocation(self):
        review = PlacementReview()
        client = Client.THIRD_PARTY
        ledger = Ledger(6000)
        args = dict(now=START, invocation="patch-3", consent=(True, True))
        approval = approve(review, client, **args)
        for consent in ((False, True), (True, False)):
            with self.assertRaises(PermissionError):
                reserve(ledger, review, client, approval, **(args | dict(consent=consent)))
        review.directory.revoke(client)
        with self.assertRaises(PermissionError):
            reserve(ledger, review, client, approval, **args)
        self.assertEqual((ledger.available, ledger.held), (6000, 0))
