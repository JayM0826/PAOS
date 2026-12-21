"""Regression report boundaries. / 局部证据边界。"""

from contextlib import redirect_stderr
from io import StringIO
import json
import unittest

from cts import unified


class Evidence(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads(unified.CATALOG.read_bytes())

    def test_reviewed_subset(self):
        rows = unified.links(self.catalog)
        self.assertEqual({row["id"] for row in rows}, {"CTS-001", "CTS-052", "CTS-049", "CTS-041"})
        self.assertTrue(all(row["coverage"] == "partial" and row["status"] == "not_run" for row in rows))
        selected = [name for row in rows for name in row["tests"]] + list(unified.LIFECYCLE)
        self.assertEqual(len(set(selected)), len(selected))
        self.assertEqual(len(selected), 13)

    def test_catalog_drift(self):
        first, *others = self.catalog["cases"]
        for delta in ({"version": "0.6"}, {"cases": others}, {"cases": [first, first, *others[1:]]},
                      {"cases": [first | {"status": "pass"}, *others]},
                      {"cases": [first | {"expected": "changed"}, *others]}):
            with self.assertRaises(RuntimeError):
                unified.links(self.catalog | delta)

    def test_no_silent_omission(self):
        # Only the local harness is exercised here. / 此处仅测试执行器本身。
        cases = []

        class Fixture(unittest.TestCase):
            def runTest(self):
                if cases:
                    self.skipTest("missing fixture")
                cases.append(self.id())

        name = Fixture().id()
        with redirect_stderr(StringIO()):
            for selection in ([], ["cts.unified.missing_method"], [name, name]):
                with self.assertRaises(RuntimeError):
                    unified.execute(selection)
            from unittest.mock import patch
            with patch.object(unittest.TestLoader, "loadTestsFromNames",
                              side_effect=lambda _: unittest.TestSuite([Fixture()])):
                with self.assertRaisesRegex(RuntimeError, "incomplete"):
                    unified.execute(["other"])
                self.assertEqual(cases, [name])
                with self.assertRaisesRegex(RuntimeError, "incomplete"):
                    unified.execute([name])
