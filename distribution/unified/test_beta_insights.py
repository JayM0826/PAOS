"""Standalone F3 uses guest snapshots only. / 独立 F3 仅读来宾快照。"""

import sys
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from . import insights
from .desk import Desk


class GuestAdvice(TestCase):
    def test_limit_and_origin(self):
        for available, percent, low in ((0, 0, True), (199, 19, True), (200, 20, False),
                                        (999, 99, False), (1000, 100, False)):
            state = dict(total=1000, available=available, tasks=0, core=True)
            before = state.copy()
            lines = insights.standalone_lines(state)
            self.assertEqual(state, before)
            self.assertEqual(lines[0], f"Boot sample - {percent}% available")
            self.assertEqual(lines[1].startswith("Low memory"), low)
            self.assertEqual(lines[2], "Offline - no model called.")
            self.assertIn("transfer consent and budget", lines[3])
            self.assertIn("capable hardware and opt-in", lines[4])
            self.assertTrue(all(len(line) <= 42 and line.isascii() for line in lines))
            self.assertEqual(len(lines), 5)

    def test_invalid_reading_and_core_failure(self):
        state = dict(total=30, available=10, tasks=1, core=True)
        for change in (dict(total=0), dict(total=True), dict(available=31), dict(available=-1),
                       dict(available=2.0), dict(tasks=10**10), dict(tasks=False), dict(core=1)):
            with self.assertRaises(ValueError):
                insights.standalone_lines(dict(state, **change))
        for disk in (True, False):
            lines = insights.standalone_lines(dict(state, core=False, local_disk=disk))
            self.assertIn("stale", lines[0])
            self.assertNotIn("%", "".join(lines))
            self.assertEqual("RAM" in lines[1], not disk)

    @skipUnless(sys.platform == "linux", "Linux guest keyboard")
    def test_guest_focus_and_refresh(self):
        from ..standalone import guest, panel

        for disk in (False, True):
            session, keys = Mock(), Mock()
            session.count = 0

            def measure():
                session.count += 1
                return 400, 79

            session.measure.side_effect = measure
            keys.read.side_effect = ["f3", "enter", "esc", "esc", "enter", "f3", "esc", "esc", "q"]
            desk = Desk()
            desk.local_disk = disk
            views = []

            def render(state, *, desk=None):
                if desk and desk["app"] == "insights":
                    views.append((state, desk))

            with (patch.object(guest, "memory", return_value=(400, 80)) as initial,
                  patch.object(guest, "event")):
                guest.console(session, render, keys, desk)
            initial.assert_called_once()
            session.measure.assert_called_once()
            self.assertEqual([state["tasks"] for state, _ in views], [0, 0, 1])
            self.assertEqual(views[0], views[1])
            for side in (800, 1200):
                frames = []
                with (patch.object(insights, "lines", side_effect=AssertionError) as saved,
                      patch.object(insights, "standalone_lines", wraps=insights.standalone_lines) as used):
                    for state, view in views[::2]:
                        frame = panel.pixels(state, side, desk=view)
                        self.assertEqual(len(frame), side * side * 3)
                        frames.append(frame)
                    saved.assert_not_called()
                    self.assertEqual(used.call_count, 2)
                self.assertNotEqual(frames[0], frames[1])
            self.assertEqual(insights.standalone_lines(views[-1][0])[0],
                             "Last Enter sample - 19% available")
