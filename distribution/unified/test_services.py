"""Offline lifecycle, clock and budget checks. / 生命周期、时钟和预算离线检查。"""

from contextlib import contextmanager
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import services


class Lifecycle(unittest.TestCase):
    def test_partial_start_unwinds_only_live_dependencies_in_reverse_order(self):
        trace = []

        @contextmanager
        def managed(name):
            trace.append("+" + name)
            try:
                yield name
            finally:
                trace.append("-" + name)

        with self.assertRaises(OSError), services.Session() as group:
            missing = Mock()
            self.assertRaises(RuntimeError, group.start, "panel", missing, "keyboard")
            self.assertEqual(group.start("core", lambda: managed("core")), "core")
            self.assertRaises(RuntimeError, group.start, "core", missing)
            missing.assert_not_called()
            group.start("keyboard", lambda: managed("keyboard"), "core")
            group.start("panel", Mock(side_effect=OSError), "keyboard")
        self.assertEqual(group.live, {})
        self.assertEqual(trace, ["+core", "+keyboard", "-keyboard", "-core"])

    def test_failed_recovery_not_repeated_on_each_tick(self):
        health = services.Health()
        restart = Mock(side_effect=OSError)
        self.assertRaises(OSError, health.check, "assistant", False, restart)
        for _ in range(10):
            self.assertFalse(health.check("assistant", False, restart))
        restart.assert_called_once_with()
        self.assertTrue(health.check("panel", False, Mock()))

    def test_bounded_independent_restart_counts(self):
        health = services.Health()
        for name in ("assistant", "panel"):
            restart = Mock()
            for _ in range(3):
                self.assertTrue(health.check(name, False, restart))
                self.assertFalse(health.check(name, True, restart))
            self.assertFalse(health.check(name, False, restart))
            self.assertEqual(restart.call_count, 3)

    def test_resources_before_session(self):
        with patch.object(services.os, "cpu_count", return_value=4) as cpu, \
             patch.object(services.os, "sysconf", create=True) as size:
            size.side_effect = [1024, 4096]
            self.assertEqual(services.resources(), (4, 4))
            for count, pages, page_size in ((None, 1, 1), (0, 1, 1), (1, 0, 1), (1, 1, -1)):
                cpu.return_value = count
                size.side_effect = [pages, page_size]
                self.assertRaises(RuntimeError, services.resources)


class Renewal(unittest.TestCase):
    def setUp(self):
        self.monotonic = Mock(return_value=10000)
        self.wall = self.enterContext(patch.object(services.time, "time", return_value=20000))
        self.worker = SimpleNamespace(restart=Mock(), remaining=620)
        self.rated = services.RatedWorker(self.worker, clock=self.monotonic)

    def test_strict_deadline_on_either_clock_and_clock_regression(self):
        for mono, wall in ((2399, 2399), (2400, 0), (0, 2400), (-1, 0), (0, -1)):
            with self.subTest(mono=mono, wall=wall):
                self.rated = services.RatedWorker(self.worker, clock=self.monotonic)
                self.worker.restart.reset_mock()
                self.monotonic.return_value += mono
                self.wall.return_value += wall
                self.rated.ensure()
                self.rated.ensure()
                expected = 0 if mono == wall == 2399 else 1
                self.assertEqual(self.worker.restart.call_count, expected)

    def test_insufficient_budget_or_failed_restart_never_advances_mark(self):
        original = self.rated.mark
        self.wall.return_value += 2400
        self.worker.remaining = 619
        self.assertRaises(RuntimeError, self.rated.ensure)
        self.worker.restart.assert_not_called()
        self.assertEqual(self.rated.mark, original)
        self.worker.remaining = 620
        self.worker.restart.side_effect = OSError
        self.assertRaises(OSError, self.rated.ensure)
        self.assertEqual(self.rated.mark, original)

    def test_projected_eight_hour_budget_on_synthetic_clock(self):
        # Analytical schedule only. This does not measure elapsed guest uptime.
        # 仅核算排期，不代表来宾已实际连续运行八小时。
        self.worker.remaining = 9700

        def renew():
            self.worker.remaining -= 300

        self.worker.restart.side_effect = renew
        for step in range(49):
            self.wall.return_value = 20000 + 600 * step
            self.monotonic.return_value = 10000 + 600 * step
            self.rated.ensure()
            self.assertGreaterEqual(self.worker.remaining, 320)
            self.worker.remaining -= 50
        self.assertEqual(self.worker.restart.call_count, 12)
        self.assertEqual(self.worker.remaining, 3650)
