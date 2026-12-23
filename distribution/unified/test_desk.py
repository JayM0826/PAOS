"""Focus isolation and read-only report selection. / 焦点隔离与只读报告选择。"""
import unittest
from unittest.mock import Mock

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


class StoredDeskTests(unittest.TestCase):
    def setUp(self):
        self.store = Mock(spec=["load", "save"])
        self.store.load.return_value = ("first", "second", "third")
        self.desk = Desk(self.store)

    def press(self, *keys):
        for key in keys:
            self.assertTrue(self.desk.handle(key))
        return self.desk.snapshot(())

    def test_explicit_save_of_selected_slot_only(self):
        self.assertEqual(self.press("f2")["storage"], "ready")
        self.assertEqual(self.press("x")["storage"], "dirty")
        self.assertEqual(self.press("down")["storage"], "ready")
        self.assertEqual(self.press("y", "left")["storage"], "dirty")
        self.store.save.assert_not_called()
        self.assertEqual(self.press("f6")["storage"], "saved")
        self.store.save.assert_called_once_with(2, "secondy")
        self.assertEqual(self.press("up")["storage"], "dirty")
        self.assertEqual(self.press("backspace")["storage"], "ready")
        self.assertEqual(self.press("down")["storage"], "saved")
        self.assertEqual(self.press("right", *(["backspace"] * 7), "f6")["storage"], "saved")
        self.store.save.assert_called_with(2, "")

    def test_suspended_service_retains_drafts_and_blocks_calls(self):
        before = self.press("f2", "down", "x", "left")
        hidden = dict(Desk().snapshot(()), app="notes", storage="disabled")
        self.assertEqual(self.press("f7"), hidden)
        self.assertEqual(self.press("q", "backspace", "down", "right", "f6"), hidden)
        self.assertEqual(self.press("esc", "esc", "f2"), hidden)
        self.assertEqual(self.press("f7"), before)
        self.store.load.assert_called_once_with()
        self.store.save.assert_not_called()
        self.press("f6")
        self.store.save.assert_called_once_with(2, "secondx")

    def test_no_disclosure_or_save_outside_notes(self):
        empty = Desk().snapshot(())
        self.assertEqual(self.press(), empty)
        self.press("f2", "x")
        for key, app in zip(("f1", "f3", "f4", "f5"), ("home", "insights", "devices", "files")):
            self.assertEqual(self.press(key, "f6", "f7"), dict(empty, app=app))
        self.assertEqual(self.press("f2")["notes"]["text"], "firstx")
        self.press("esc", "esc")
        self.store.save.assert_not_called()

    def test_save_failure_quarantines_all_slots(self):
        self.store.save.side_effect = RuntimeError("private detail")
        hidden = dict(Desk().snapshot(()), app="notes", storage="error")
        self.assertEqual(self.press("f2", "x", "f6"), hidden)
        self.assertEqual(self.press("f7", "f2", "down", "a", "f6"), hidden)
        self.store.save.assert_called_once_with(1, "firstx")
        self.store.load.assert_called_once_with()

    def test_ram_only_shortcuts_are_inert(self):
        self.desk = Desk()
        state = self.press("f2", "x", "f6", "f7", "y")
        self.assertNotIn("storage", state)
        self.assertEqual(state["notes"]["text"], "xy")
