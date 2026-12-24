"""Resident document prompts and safe recovery. / 常驻文档任务提示及恢复。"""
import sys
import unittest
from unittest.mock import Mock, call

from . import desk, workspace

if sys.platform == "linux":
    from ..standalone import panel


class ResidentUI(unittest.TestCase):
    def setUp(self):
        self.service = Mock(resident=True)
        self.service.snapshot.return_value = dict(status="absent", denied=False, result=None,
                                                  input_tokens=0, output_tokens=0)
        self.files = Mock()
        self.files.load.return_value = {"demo": "show memory"}
        self.desk = desk.Desk(files=self.files, intelligence=self.service)

    def press(self, *keys):
        for key in keys:
            self.assertTrue(self.desk.handle(key))
        return dict(self.desk.snapshot([]), local_disk=True)

    def test_modal_keys_and_profile(self):
        self.assertTrue(self.press("f8")["resident"])
        view = self.press("a", "b", "g", "r", "r", "x")
        self.assertEqual(view["ai"], self.service.snapshot.return_value)
        self.assertNotIn("ai", self.press("f7"))
        self.assertNotIn("resident", self.press("f1"))
        self.service.resident = 1
        self.assertNotIn("resident", self.press("f8", "a"))
        self.assertEqual(self.service.handle.call_args_list, list(map(call, "bgrrx")))

    def test_prompts_and_recovery(self):
        for status, message in (("absent", "G Approve"), ("approved", "R Send"),
                                ("classified", "R Read"), ("queued", "No replay"),
                                ("uncertain", "No retry"), ("executing", "No retry"),
                                ("revoked", "Permission revoked"), ("done", "Saved reading: 1536 MiB")):
            c = Mock()
            workspace._resident_task(c, dict(status=status, denied=True,
                                             result=1536, input_tokens=4096, output_tokens=32))
            labels = [op.args[2] for op in c.text.call_args_list]
            self.assertIn(message, " ".join(labels))
            self.assertIn("F7 Back to documents", labels)
            for op in c.text.call_args_list:
                x, y, label, _, *size = op.args
                self.assertLessEqual(x + len(label) * 6 * (size or [2])[0], 772)
                self.assertLessEqual(y + 21, 600)

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_frames(self):
        state = dict(local_disk=True, shared=True, total=1536, available=750, page=1,
                     core=True, keyboard=True, tasks=0, cpus=1, status="ready")
        self.files.load.return_value = {}
        empty = desk.Desk(files=self.files, intelligence=self.service)
        empty.handle("f8")
        view = self.press("f8", "a")
        for width in panel.SIDES:
            for scene in (dict(empty.snapshot([]), local_disk=True), view,
                          dict(view, ai=dict(status="done", denied=True, input_tokens=4096,
                                             output_tokens=32, result=1536))):
                self.assertEqual(len(panel.pixels(state, width, desk=scene)), 3 * width * width)
        for flag in (False, 1, "yes"):
            with self.assertRaises(ValueError):
                panel.pixels(state, 800, desk=dict(view, resident=flag))
        del state["shared"]
        with self.assertRaises(ValueError):
            panel.pixels(state, 800, desk=view)
