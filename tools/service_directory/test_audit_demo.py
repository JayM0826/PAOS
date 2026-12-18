"""Regression checks for the offline history demonstration."""

import unittest
from unittest.mock import patch

from tools.service_directory import Directory
from tools.service_directory.audit_demo import demo


class AuditDemoTests(unittest.TestCase):
    def test_restricted_history(self):
        with patch.object(Directory, "check_invocation", side_effect=AssertionError) as invoke:
            report = demo()
            invoke.assert_not_called()
        self.assertEqual(report["sends"], 0)
        self.assertEqual(set(report["clients"]), {"BUILTIN", "THIRD_PARTY"})
        for history in report["clients"].values():
            for stage, choice, ceiling in (("before", "a-v1-fast", 6000),
                                           ("cloud_denied", "a-v1-high", 9000)):
                self.assertEqual(history[stage], {
                    "original": {"result": "SELECTED", "configuration": choice,
                                 "max_charge": ceiling, "reason": "economy"},
                    "other_viewer": "denied",
                    "replay": "MATCH",
                })
            self.assertEqual(history["current"], "denied")
            self.assertEqual(history["current_after_replay"], "denied")
            self.assertEqual(history["changed_egress"], "UNVERIFIABLE")
            self.assertEqual(history["missing_fixture"], "UNVERIFIABLE")

    def test_repeatable(self):
        self.assertEqual(demo(), demo())
