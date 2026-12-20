"""The demo uses a private HTTPS endpoint and public status-v1 inputs only.
演示仅在回环 HTTPS 端点使用公开的 status-v1 样例。
"""
import json
import os
import sys
import unittest
from unittest.mock import patch

from . import demo, fixture, hardware, ratings


class InputTests(unittest.TestCase):
    def test_reject_invalid_path_before_setup(self):
        with patch.object(demo, "Fixture") as start:
            for value in (False, None, "relative", "/x\0y", "/" * 4097):
                with self.assertRaises(ValueError):
                    demo.run_demo(value)
            start.assert_not_called()


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux loopback")
class DemoTests(unittest.TestCase):
    def test_online_only_public_response(self):
        with patch.object(hardware, "probe") as probe:
            result = demo.run_demo()
            probe.assert_not_called()
        self.assertEqual(result, {
            "scope": "loopback-https",
            "ranking": "online-first",
            "online": {"label": "system", "state": "SETTLED",
                       "scores": {"en": 100, "zh": 100, "overall": 100}},
            "local": {"state": "NOT_REQUESTED"},
            "fixture_calls": 7, "denied_calls": 0, "duplicate_calls": 0,
            "budget_micro_usd": {"cap": 1000, "dispatch": 50, "evaluations": 300, "remaining": 650},
        })
        # Exact public schema, no endpoint, key or private path.
        self.assertEqual(json.loads(json.dumps(result)), result)

    def test_missing_or_insufficient_measurement(self):
        weak = hardware.Hardware("Linux", "x86_64", 1, 65535)
        with patch.object(hardware, "probe", side_effect=[weak, ValueError("unavailable")]), \
                patch.object(hardware, "classify_local") as classify:
            for _ in range(2):
                result = demo.run_demo("/trusted/paos")
                self.assertEqual(result["local"], {"state": "NOT_ADMITTED"})
                self.assertEqual(result["fixture_calls"], 7)
            classify.assert_not_called()

    def test_local_allowed_competes_then_wins_without_transfer(self):
        # A unit-test double. Test the reviewed CLI separately on measured hardware.
        measured = hardware.Hardware("Linux", "x86_64", 1, 65536)
        labels = dict(ratings.CASES)
        with patch.object(hardware, "probe", return_value=measured), \
                patch.object(hardware, "classify_local", side_effect=lambda _, p: labels[p]) as classify:
            result = demo.run_demo("/trusted/paos")
        self.assertEqual(classify.call_count, 7)
        self.assertEqual(result["local"], result["online"])
        self.assertEqual(result["fixture_calls"], 7)
        self.assertEqual(result["budget_micro_usd"]["remaining"], 650)

    def test_reject_unexpected_evaluation_charges(self):
        reply = fixture._reply

        def shifted(body):
            data = json.loads(reply(body))
            data["usage"].update(prompt_tokens=49, total_tokens=50)
            return json.dumps(data).encode("ascii")

        with patch.object(fixture, "_reply", shifted), \
                self.assertRaisesRegex(ValueError, "demonstration failed"):
            demo.run_demo()

    def test_no_dispatch_on_partial_quality(self):
        reply = fixture._reply

        def incorrect(body):
            data = json.loads(reply(body))
            data["choices"][0]["message"]["content"] = "unknown"
            return json.dumps(data).encode("ascii")

        with patch.object(fixture, "_reply", incorrect), \
                patch.object(demo.runtime, "dispatch") as dispatch:
            with self.assertRaises(ValueError):
                demo.run_demo()
            dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
