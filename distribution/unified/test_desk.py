"""Focus isolation and read-only report selection. / 焦点隔离与只读报告选择。"""
import unittest

from .desk import Desk


APPS = ("home", "notes", "insights", "devices", "files")
CONSOLE_KEYS = (*"qraypwtno123456789", "enter")


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.desk = Desk()

    def press(self, *keys):
        for key in keys:
            self.assertIs(self.desk.handle(key), True, key)

    def test_launch_and_back(self):
        for i, app in enumerate(APPS, 1):
            self.assertIs(self.desk.active, False)
            for key in (*CONSOLE_KEYS, "esc", "f6"):
                self.assertIs(self.desk.handle(key), False)
            self.press(f"f{i}")
            self.assertIs(self.desk.active, True)
            self.assertEqual(self.desk.snapshot(())["app"], app)
            if app != "home":
                self.press("esc")
                self.assertIs(self.desk.active, True)
                self.assertEqual(self.desk.snapshot(())["app"], "home")
            self.press("esc")
            self.assertIs(self.desk.active, False)

    def test_home_shortcuts_and_direct_switch(self):
        for i, app in enumerate(APPS[1:], 1):
            self.press("f1", str(i))
            self.assertEqual(self.desk.snapshot(())["app"], app)
        self.press("f2", "1", "2", "3", "4", "f4")
        state = self.desk.snapshot(())
        self.assertEqual(state["app"], "devices")
        self.assertEqual(state["notes"]["text"], "1234")

    def test_no_console_key_leaks(self):
        for i in range(1, 6):
            for key in (*CONSOLE_KEYS, "", "unknown", None, []):
                with self.subTest(app=i, key=key):
                    self.press(f"f{i}", key)
                    self.assertIs(self.desk.active, True)

    def test_note_focus_and_session_isolation(self):
        self.press("f2", "q", "y", "enter", "r", "esc", "esc")
        self.assertIs(self.desk.handle("q"), False)
        self.press("f3", "a", "f4", "b", "f5", "c", "f2")
        state = self.desk.snapshot(())
        self.assertEqual(state, dict(app="notes", offset=0,
                                     notes=dict(slot=1, text="qyr", cursor=3, counts=[3, 0, 0])))
        state["notes"]["counts"][0] = 99
        self.assertEqual(self.desk.snapshot(())["notes"]["counts"], [3, 0, 0])
        self.assertEqual(Desk().snapshot(())["notes"]["text"], "")

    def test_report_selection_bounds_and_focus(self):
        rows = tuple(dict(number=i) for i in (1, 2, 3))
        self.press("f5", "left")
        self.assertEqual(self.desk.snapshot(())["offset"], 0)
        self.assertEqual(self.desk.snapshot(rows)["offset"], 0)
        self.press("right", "left", "left", "left")
        self.assertEqual(self.desk.snapshot(rows)["offset"], 2)
        self.press("right", "f3", "left", "f4", "right", "f2", "right", "f5")
        state = self.desk.snapshot(rows)
        self.assertEqual(state["offset"], 1)
        self.assertEqual(set(state), {"app", "notes", "offset"})
        self.assertEqual(self.desk.snapshot(rows[:1])["offset"], 0)
        self.assertEqual(self.desk.snapshot(rows)["offset"], 0)
        self.assertEqual(rows, ({"number": 1}, {"number": 2}, {"number": 3}))
