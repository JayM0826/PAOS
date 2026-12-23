"""Only synthetic report records and in-process doubles. / 仅用合成报告和进程内替身。"""
from dataclasses import replace
from hashlib import sha256
import unittest
from unittest.mock import patch

from . import advice as a, reports


class AdviceTest(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch.object(a, "monotonic_ns", return_value=100))
        self.scope, self.raw, self.history = a._example(True)
        self.review = a.Review(self.scope)

    def propose(self):
        return self.review.propose(self.scope, self.raw, self.history)

    def grant(self):
        self.review.grant_indicator(self.scope, self.propose(), "LOW")

    def test_offline_demo(self):
        with (patch("socket.socket", side_effect=AssertionError),
              patch("socket.getaddrinfo", side_effect=AssertionError),
              patch.object(a.report_service.trial.operator, "_read_key", side_effect=AssertionError),
              patch.object(a.report_service.provider, "advise_memory", side_effect=AssertionError),
              patch.object(a, "_indicator_double", wraps=a._indicator_double) as show):
            demo = a.run_demo()
        self.assertEqual(demo["device_writes"], 0)
        self.assertEqual(demo["external_calls"], 0)
        self.assertEqual(demo["results"], [
            dict(memory="LOW", suggestion="review_memory", simulated_indicator="matched"),
            dict(memory="NORMAL", suggestion="monitor", simulated_indicator="revoked")])
        show.assert_called_once_with(self.scope.session, 1, "LOW")

    def test_latest_edge_only(self):
        rows = (("desktop", 300, 50, (False, True)), ("edge", 20, 200, (True, False)))
        raw = reports.encode(self.scope.domain, self.scope.enrollment, rows)
        scope = replace(self.scope, number=2, digest=sha256(raw).hexdigest())
        review = a.Review(scope)
        with (patch.object(a.report_service, "run_report", wraps=a.report_service.run_report) as quote,
              patch.object(a, "_provider_double", wraps=a._provider_double) as provider):
            result = review.propose(scope, raw, ("desktop", "edge"))
        quote.assert_called_once_with(a._TARGET, "normal")
        provider.assert_called_once_with("normal")
        self.assertIs(result.advice, a.Advice.MONITOR)
        self.assertEqual(result.config, a.report_service.run_report(a._TARGET, "normal")["config"])
        self.assertNotEqual(result.config, self.propose().config)
        self.assertRaises(PermissionError, review.deliver, scope)
        review.grant_indicator(scope, result, "NORMAL")
        self.assertEqual(review.deliver(scope)[0], f"ACK {scope.session} 00000002 NORMAL")

    def test_wrong_binding_or_snapshot(self):
        with patch.object(a, "_provider_double") as provider:
            for change in (dict(domain="1"*64), dict(enrollment="1"*64), dict(edge_device="2"*16),
                           dict(session="3"*32), dict(number=2), dict(digest="f"*64), dict(sampled_ns=99)):
                other = replace(self.scope, **change)
                self.assertRaises(PermissionError, a.Review(self.scope).propose, other, self.raw, self.history)
            self.assertRaises(PermissionError, self.review.propose, self.scope, self.raw+b" ", self.history)
            self.assertRaises(reports.ReportError, a.Review(self.scope).propose, self.scope, self.raw, ("edge",))
            other = replace(self.scope, number=2)
            self.assertRaises(PermissionError, a.Review(other).propose, other, self.raw, self.history)
            provider.assert_not_called()
        for change in (dict(number=True), dict(sampled_ns=False), dict(session=""), dict(domain="a"*63)):
            self.assertRaises(PermissionError, replace, self.scope, **change)

    def test_expired_future_rollback(self):
        for now in (99, 100+a._FRESH_NS, True):
            self.clock.return_value = now
            self.assertRaises(PermissionError, a.Review(self.scope).propose, self.scope, self.raw, self.history)
        self.clock.return_value = 110
        self.grant()
        self.clock.return_value = 105
        self.assertRaises(PermissionError, self.review.deliver, self.scope)

    def test_double_cannot_command_or_authorize(self):
        for reply in ("SHOW LOW", "monitor\n", False, {"grant": True}):
            with patch.object(a, "_provider_double", return_value=reply):
                self.assertRaises(ValueError, a.Review(self.scope).propose, self.scope, self.raw, self.history)
        with patch.object(a, "_provider_double", return_value="monitor"):
            result = self.propose()
        self.assertIs(result.advice, a.Advice.MONITOR)
        self.assertRaises(PermissionError, self.review.deliver, self.scope)
        self.assertRaises(PermissionError, self.review.grant_indicator, self.scope, result, "NORMAL")

    def test_foreign_suggestion_and_replay(self):
        result = self.propose()
        other = a.Review(self.scope)
        other.propose(self.scope, self.raw, self.history)
        self.assertRaises(PermissionError, other.grant_indicator, self.scope, result, "LOW")
        self.review.grant_indicator(self.scope, result, "LOW")
        self.review.deliver(self.scope)
        self.assertRaises(PermissionError, self.review.deliver, self.scope)
        self.assertRaises(PermissionError, self.propose)

    def test_revoke_or_expire_before_delivery(self):
        with patch.object(a, "_indicator_double") as show:
            for cause in ("revoke", "scope", "expire"):
                scope = self.scope
                self.review = a.Review(scope)
                self.grant()
                if cause == "revoke":
                    self.review.revoke()
                elif cause == "scope":
                    scope = replace(scope, session="1"*32)
                else:
                    self.clock.return_value += a._FRESH_NS
                self.assertRaises(PermissionError, self.review.deliver, scope)
                self.assertRaises(PermissionError, self.review.deliver, self.scope)
            show.assert_not_called()

    def test_interrupted_or_revoked_provider(self):
        def revoked(_):
            self.review.revoke()
            return "monitor"

        for fault, error in ((KeyboardInterrupt, KeyboardInterrupt), (revoked, PermissionError)):
            self.review = a.Review(self.scope)
            with patch.object(a, "_provider_double", side_effect=fault):
                self.assertRaises(error, self.propose)
            self.assertRaises(PermissionError, self.propose)
            self.assertRaises(PermissionError, self.review.deliver, self.scope)

    def test_revoked_while_receiving(self):
        double = a._indicator_double

        def revoke(*args):
            self.review.revoke()
            return double(*args)

        self.grant()
        with patch.object(a, "_indicator_double", side_effect=revoke):
            self.assertRaises(PermissionError, self.review.deliver, self.scope)
        self.assertEqual(self.review.phase, "uncertain")
        self.assertRaises(PermissionError, self.review.deliver, self.scope)

    def test_bad_receipts_or_interruption_latch_uncertainty(self):
        valid = a._indicator_double(self.scope.session, 1, "LOW")
        wrong = a._indicator_double("1"*32, 1, "LOW")
        failures = [dict(side_effect=KeyboardInterrupt), dict(return_value=valid[:2])]
        failures.extend(dict(return_value=valid[:i] + (wrong[i],) + valid[i+1:]) for i in range(3))
        for failure in failures:
            self.review = a.Review(self.scope)
            self.grant()
            with patch.object(a, "_indicator_double", **failure) as show:
                self.assertRaises((PermissionError, KeyboardInterrupt), self.review.deliver, self.scope)
                self.assertEqual(self.review.phase, "uncertain")
                self.assertRaises(PermissionError, self.review.deliver, self.scope)
                show.assert_called_once()
