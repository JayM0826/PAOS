"""USB focus and confirmation regressions. / USB 焦点与确认回归。"""
import sys
import unittest
from unittest.mock import patch

if sys.platform == "linux":
    from ..resident import panel
    from . import desk_keys


@unittest.skipUnless(sys.platform == "linux", "Linux input events")
class Controls(unittest.TestCase):
    def setUp(self):
        kb = panel.kb
        self.events = []
        self.enterContext(patch.object(kb, "_open_keyboard", return_value=99))
        self.enterContext(patch.object(kb, "_neutral"))
        self.enterContext(patch.object(kb, "_now", side_effect=lambda: self.now))
        self.enterContext(patch.object(kb.os, "read", side_effect=self.pop))
        self.enterContext(patch.object(kb.select, "select",
                                       side_effect=lambda *_: ([99] if self.events else [], [], [])))
        self.now = 100
        self.keys = desk_keys.Keyboard()

    def pop(self, fd, size):
        if not self.events:
            raise BlockingIOError
        return self.events.pop(0)

    def press(self, code):
        self.now += 1
        for kind, scan, value in ((1, code, 1), (0, 0, 0), (1, code, 0), (0, 0, 0)):
            self.events.append(panel.kb._EVENT.pack(0, self.now, kind, scan, value))

    def stroke(self, code, approval=False):
        self.keys.arm()
        self.press(code)
        return self.keys.read(approval)

    def test_local_mapping(self):
        self.keys.local = True
        for first, row in ((2, "1234567890"), (16, "qwertyuiop"), (30, "asdfghjkl"),
                           (44, "zxcvbnm"), (59, tuple(f"f{i}" for i in range(1, 10)))):
            for code, key in enumerate(row, first):
                self.assertEqual(self.stroke(code), key)
        for code, key in ((1, "esc"), (14, "backspace"), (28, "enter"), (57, "space"),
                          (103, "up"), (105, "left"), (106, "right"), (108, "down"),
                          (68, "invalid"), (42, "invalid")):
            self.assertEqual(self.stroke(code), key)

    def test_storage_keys_cannot_cross_focus_or_approve(self):
        for code in (64, 65):
            self.keys.arm()
            self.press(code)
            self.keys.local = True
            self.assertRaises(PermissionError, self.keys.read)
            self.keys.arm()
            self.assertIsNone(self.keys.read(timeout=0))
            self.press(code)
            self.assertRaises(PermissionError, self.keys.read, True)
            self.keys.local = False
            self.keys.arm()
            self.assertEqual(self.keys.read(True), "n")

    def test_exact_console_and_approval(self):
        expected = {**panel.KEYS, 10: "9", 24: "o", 66: "f8", 67: "f9"}
        expected.update(enumerate(("f1", "f2", "f3", "f4", "f5"), 59))
        self.keys.local = True
        self.keys.local = False
        for code in range(128):
            key = expected.get(code, "invalid")
            self.assertEqual(self.stroke(code), "invalid" if code == 21 else key)
            self.assertEqual(self.stroke(code, True), "y" if code == 21 else "n")

    def test_focus_change_requires_new_frame_and_drains_old_y(self):
        self.keys.local = True
        self.keys.arm()
        self.press(21)
        self.keys.local = False
        self.assertRaises(PermissionError, self.keys.read, True)
        self.keys.arm()
        self.assertEqual(self.keys.read(True), "n")
        self.assertRaises(PermissionError, self.keys.read, True)
        self.assertEqual(self.stroke(21, True), "y")

    def test_local_input_cannot_confirm(self):
        self.keys.local = True
        for approval in (True, 1, 0, None):
            self.keys.arm()
            self.press(21)
            self.assertRaises(PermissionError, self.keys.read, approval)
            self.assertRaises(PermissionError, self.keys.read)
        self.assertEqual(self.stroke(21), "y")
        self.keys.arm()
        self.assertRaises(PermissionError, setattr, self.keys, "local", 0)
        self.assertRaises(PermissionError, self.keys.read)

    def test_queued_key_prevents_confirmation_and_idle_preserves_arm(self):
        self.keys.arm()
        self.assertIsNone(self.keys.read(timeout=0))
        self.press(60)
        self.assertEqual(self.keys.read(), "f2")
        self.keys.arm()
        self.press(21)
        self.press(60)
        self.assertEqual(self.keys.read(True), "n")
