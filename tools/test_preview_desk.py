"""Offline preview checks without a window. / 无需窗口的离线预览检查。"""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import unittest

if __package__:
    from . import preview_desk as preview
else:
    import preview_desk as preview


class TestPreview(unittest.TestCase):
    def test_screen_selection(self):
        for value in ("", "localhost:10.0", "remote:0", ":0/extra"):
            self.assertRaises(SystemExit, preview.local_screen, "linux", value)
        self.assertEqual(preview.local_screen("linux", ":0.0"), ":0.0")
        self.assertIsNone(preview.local_screen("win32", ""))

    def setUp(self):
        self.desk = preview.Desk()
        self.press("F1")

    def press(self, *keys):
        for key in keys:
            self.assertTrue(self.desk.handle(preview.key_for(key)))

    def test_host_frame_matches_bgrx(self):
        for side in (800, 1200):
            image = preview.frame(self.desk, side)
            header = f"P6\n{side} {side*3//4}\n255\n".encode("ascii")
            self.assertTrue(image.startswith(header))
            body = image[len(header):]
            source = preview.workspace.render(side, self.desk.snapshot(preview.ROWS),
                                              preview.STATE, preview.ROWS)
            self.assertEqual(len(body), side*(side*3//4)*3)
            for i in range(3):
                self.assertEqual(body[i::3], source[2-i::4])

    def test_session_only_typing_and_exit(self):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.press("F2", "Q", "y", "space", "9", "0", "Left", "BackSpace", "Right")
            self.press("Down", "b", "Up")
            preview.frame(self.desk, 800)
            self.press("Escape", "Escape")
        self.assertEqual(output.getvalue(), "")
        self.assertFalse(self.desk.active)
        self.assertEqual(self.desk.snapshot(preview.ROWS)["notes"]["text"], "qy 0")
        self.assertEqual(preview.Desk().snapshot(preview.ROWS)["notes"]["text"], "")

    def test_synthetic_pages(self):
        self.assertFalse(preview.STATE["approval"])
        self.assertFalse(preview.STATE["allowed"])
        for i, app in enumerate(("notes", "insights", "devices", "files"), 1):
            self.press("F1", str(i))
            self.assertEqual(self.desk.snapshot(preview.ROWS)["app"], app)
            first = preview.frame(self.desk, 800)
            self.press("F" + str(i+1))
            self.assertEqual(first, preview.frame(self.desk, 800))
        self.press("Left")
        self.assertNotEqual(first, preview.frame(self.desk, 800))

    def test_documents_and_app_controls(self):
        self.press("F8", "n", *"test", "F6", *"paos", "F6", "d", "F9")
        self.assertEqual(self.desk.snapshot([])["app"], "apps")
        self.press(*(["Down"] * 4), "x", "y", "F8")
        self.assertEqual(self.desk.snapshot([])["apps"]["states"][-1], "absent")
        self.press("i", "F8", "y", "o")
        self.assertEqual(self.desk.snapshot([])["documents"]["text"], "paos")
        self.press("F7", "r", *"name", "F6")
        self.assertEqual(self.desk.snapshot([])["documents"]["names"], ["name"])
        for side in (800, 1200):
            self.assertTrue(preview.frame(self.desk, side).startswith(b"P6"))

    def test_unmapped_keys(self):
        for key in ("F10", "F12", "Return", "Control_L", "!", "a1", "eacute", "文", ""):
            self.assertIsNone(preview.key_for(key))


if __name__ == "__main__":
    unittest.main()
