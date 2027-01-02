"""Viewer shortcuts follow guest state. / 查看器快捷按钮遵守来宾状态。"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import view450 as view
finally:
    sys.path.pop(0)


class Controls(unittest.TestCase):
    def test_no_authorization_button(self):
        self.assertTrue(set("gy").isdisjoint(view.BUTTONS))
        self.assertEqual(set(view.BUTTONS), set("12rhvtq\r\x1b"))

    def test_navigation_only_at_home(self):
        for mode in view.HOME:
            self.assertEqual(set(view.controls(mode)), set("12rhvtq"))
        for mode in ("PLAN", "RESULT", "FAILED", "IGNORED"):
            self.assertEqual(view.controls(mode), "\x1b")
        for mode in ("EDIT", "INVALID"):
            self.assertEqual(view.controls(mode), "\r\x1b")
        for mode in ("", "BOOT", "EXIT", "UNKNOWN"):
            self.assertFalse(view.controls(mode))

    def test_failed_back_then_refresh(self):
        mode = "FAILED"
        for refresh in (False, True, True):
            mode = view.display_mode(mode, "IGNORED", refresh)
            self.assertEqual(mode, "READY")
        self.assertEqual(view.display_mode("PLAN", "IGNORED", True), "IGNORED")

    def test_check_exercises_toolbar(self):
        keys = {key for state, key in view.TEST if key in view.controls(state)}
        self.assertEqual(keys | {"q"}, set(view.BUTTONS))
