"""Desk focus through the real guest dispatcher. / 桌面经实际客体控制器的焦点隔离。"""
import sys
import unittest
from unittest.mock import patch

from . import notes, test_guest


@unittest.skipUnless(sys.platform == "linux", "Linux guest controller")
class DeskGuest(unittest.TestCase):
    # Share the isolated fixture without inheriting its tests.
    # 复用隔离环境，不重复执行原控制器测试。
    setUp = test_guest.Controller.setUp
    start = test_guest.Controller.start

    def press(self, *keys):
        for key in keys:
            self.assertIs(self.console.dispatch(key), True, key)
        return self.screen.render.call_args.args[0]

    def test_typing_never_dispatches_or_echoes_console_commands(self):
        self.device.allowed = False
        self.keys.read.return_value = "y"
        before = self.log.getvalue()
        text = "qayrwtp9on123"
        with patch.object(test_guest.resident.os, "kill", side_effect=AssertionError):
            frame = self.press("f2", *text, "enter")
        self.assertIs(self.keys.local, True)
        self.assertEqual(frame["desk"]["notes"]["text"], text)
        self.assertEqual(self.log.getvalue()[len(before):].splitlines(),
                         ["RESIDENT DESK notes"] * (len(text) + 2))
        self.keys.read.assert_not_called()
        self.screen.restart.assert_not_called()
        self.assertEqual(self.device.mock_calls, [])
        self.assertEqual(self.peer.mock_calls, [])
        self.assertEqual(self.worker.mock_calls, [])
        self.write.assert_not_called()
        self.press("esc", "esc")
        self.assertTrue(self.log.getvalue().endswith("RESIDENT DESK home\nRESIDENT DESK closed\n"))
        self.assertIs(self.keys.local, False)
        self.assertFalse(self.console.dispatch("q"))
        self.peer.shutdown.assert_called_once()

    def test_notes_stay_out_of_other_apps_and_approval(self):
        text = "session72"
        self.press("f2", *text)
        pending = self.console.snapshot("pending", True)
        self.assertNotIn("desk", pending)
        self.assertNotIn("rows", pending)
        self.assertIsNone(pending["report"])
        for key, app in (("f1", "home"), ("f3", "insights"), ("f4", "devices"), ("f5", "files")):
            frame = self.press(key)
            self.assertEqual(frame["desk"]["app"], app)
            self.assertEqual(frame["desk"]["notes"], notes.Notes().snapshot())
            self.assertNotIn(text, repr(frame))
        self.assertEqual(self.press("f2")["desk"]["notes"]["text"], text)
        self.press("esc", "esc")
        self.device.allowed = False
        self.keys.read.return_value = "n"
        self.screen.render.reset_mock()
        self.press("a")
        self.keys.read.assert_called_once_with(approval=True, timeout=30)
        approval = self.screen.render.call_args_list[0].args[0]
        self.assertTrue(approval["approval"])
        self.assertNotIn("desk", approval)
        self.assertNotIn("rows", approval)
        self.assertNotIn(text, repr(self.screen.render.call_args_list))
        self.assertNotIn(text, self.log.getvalue())
        self.device.allow.assert_not_called()

    def test_files_are_read_only_and_keep_selection_across_switches(self):
        self.start((("desktop", 300, 100, (False, True)), ("edge", 90, 100, (True, True))))
        expected = [{k: row[k] for k in test_guest.panel.PUBLIC} for row in self.user._records]
        self.read.reset_mock()
        for keys, offset in ((("f5",), 0), (("left", "left"), 1),
                             (("f2", "right", "f5"), 1), (("right", "right"), 0)):
            frame = self.press(*keys)
            self.assertEqual(frame["desk"]["app"], "files")
            self.assertEqual(frame["desk"]["offset"], offset)
            self.assertEqual(frame["rows"], expected)
        self.press("enter", "r", "q")
        self.read.assert_not_called()
        self.write.assert_not_called()
        self.user.publish.assert_not_called()
        self.device.revoke.assert_not_called()
        self.assertEqual(self.peer.mock_calls, [])
        self.assertEqual(self.worker.mock_calls, [])

    def test_failed_frame_has_no_success_marker(self):
        self.press("f2")
        before = self.log.getvalue()
        self.screen.render.side_effect = OSError
        self.press("q")
        self.assertEqual(self.log.getvalue()[len(before):].splitlines(), ["RESIDENT DISPLAY_DOWN"])
        self.peer.shutdown.assert_not_called()
        self.screen.alive = False
        self.press("r", "esc", "esc")
        self.assertFalse(self.console.desk.active)
        self.device.revoke.assert_not_called()
        self.press("r")
        self.device.revoke.assert_called_once()
        self.assertFalse(self.console.dispatch("q"))

    def test_panel_recovery_preserves_note_and_focus(self):
        self.press("f2", "x")
        self.screen.alive = False
        self.screen.restart.side_effect = lambda: setattr(self.screen, "alive", True)
        self.screen.render.reset_mock()
        self.console.recover()
        self.screen.restart.assert_called_once()
        frame = self.screen.render.call_args.args[0]
        self.assertEqual(frame["desk"]["app"], "notes")
        self.assertEqual(frame["desk"]["notes"]["text"], "x")
        self.assertEqual(self.press("q")["desk"]["notes"]["text"], "xq")
        self.peer.shutdown.assert_not_called()
        self.worker.decide.assert_not_called()
