"""Explicit asynchronous controls and bounded local memory intents.
验证异步操作需用户确认及本地内存请求边界。
"""
import sys
import unittest
from unittest.mock import Mock, call

from . import desk, workspace

if sys.platform == "linux":
    from ..standalone import panel


class AsyncUI(unittest.TestCase):
    def setUp(self):
        self.service = Mock(resident=True, asynchronous=True)
        self.service.snapshot.return_value = dict(status="pending", denied=False, result=None,
                                                  input_tokens=0, output_tokens=0)

    def open(self, phrase):
        files = Mock()
        files.load.return_value = {"demo": phrase}
        self.desk = desk.Desk(files=files, intelligence=self.service)
        return self.press("f8", "a")

    def press(self, *keys):
        for key in keys:
            self.assertTrue(self.desk.handle(key))
        return dict(self.desk.snapshot([]), local_disk=True)

    def test_navigation_never_polls_or_replays(self):
        self.assertEqual(self.open("show total memory")["action"], "total")
        for view in (self.press("f7", "p", "x"), self.press("f2", "p"), self.press("f8")):
            self.assertNotIn("ai", view)
            self.assertNotIn("action", view)
        self.assertEqual(self.press("a")["ai"]["status"], "pending")
        self.service.handle.assert_not_called()
        self.press("p", "x")
        self.assertEqual(self.service.handle.call_args_list, [call("p"), call("x")])

    def test_only_bound_phrases_in_extended_profile(self):
        self.assertNotIn("ai", self.open("show memory and open files"))
        self.assertEqual(self.open("how much memory is free")["action"], "available")
        self.assertEqual(self.open("show used memory")["action"], "used")
        self.service.asynchronous = False
        self.assertNotIn("ai", self.open("show used memory"))
        self.assertNotIn("action", self.open("show memory"))
        self.press("p")
        self.service.handle.assert_not_called()

    def test_pending_controls_disclose_fixed_query_and_local_operation(self):
        for action in ("available", "total", "used"):
            c = Mock()
            data = self.service.snapshot.return_value
            workspace._resident_task(c, data, action)
            workspace._resident_task(c, dict(data, status="done", result=1536,
                                            input_tokens=4096, output_tokens=32), action)
            labels = [op.args[2] for op in c.text.call_args_list]
            self.assertIn('Only query sent: "show memory"', labels)
            self.assertIn(f"Local task: {action} memory", labels)
            self.assertIn("P Check status    X Cancel locally", labels)
            self.assertIn(f"Saved {action}: 1536 MiB", labels)
            for op in c.text.call_args_list:
                x, y, label, _, *size = op.args
                self.assertLessEqual(x + len(label) * 6 * (size or [2])[0], 772)
                self.assertLessEqual(y + 21, 600)

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_pending_frame_and_legacy_rejection(self):
        state = dict(local_disk=True, shared=True, total=1536, available=750, page=1,
                     core=True, keyboard=True, tasks=0, cpus=1, status="ready")
        view = self.open("show total memory")
        listing = self.press("f7")
        for side in panel.SIDES:
            for scene in (view, listing):
                self.assertEqual(len(panel.pixels(state, side, desk=scene)), 3 * side * side)
        legacy = view.copy()
        del legacy["action"]
        for invalid in (legacy, dict(view, action="other"), dict(view, resident=False),
                        dict(view, asynchronous=True), dict(listing, action="total"),
                        dict(view, ai=dict(view["ai"], input_tokens=1, output_tokens=1))):
            with self.assertRaises(ValueError):
                panel.pixels(state, 800, desk=invalid)
