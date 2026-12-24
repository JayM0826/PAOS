"""F8 sample focus, receipt validation and rendering. / F8 样本焦点、回执校验与渲染。"""
import sys
import unittest
from unittest.mock import Mock, call

from .desk import Desk

if sys.platform == "linux":
    from ..standalone import panel


class DocumentTaskUI(unittest.TestCase):
    def setUp(self):
        self.files = Mock()
        self.files.load.return_value = {"demo": "show memory", "other": "show memory"}
        self.files.folder.return_value.load.return_value = {"demo": "show memory"}
        self.service = Mock()
        self.receipt = dict(status="absent", denied=False, result=None, input_tokens=0, output_tokens=0)
        self.service.snapshot.return_value = self.receipt
        self.desk = Desk(files=self.files, intelligence=self.service)

    def press(self, *keys):
        for key in keys:
            self.assertTrue(self.desk.handle(key))
        return dict(self.desk.snapshot([]), local_disk=True)

    def test_only_selected_saved_sample_in_root(self):
        self.assertNotIn("ai", self.press("f8", "down", "a"))
        self.assertNotIn("ai", self.press("w", "a"))
        self.assertNotIn("ai", self.press("w", "o", "a"))
        self.assertNotIn("ai", self.press("f6", "a"))
        self.service.handle.assert_not_called()
        self.desk = Desk(files=self.files)
        self.assertNotIn("ai_ready", self.press("f8", "a"))

    def test_focus_and_lock(self):
        self.assertTrue(self.press("f8")["ai_ready"])
        self.assertEqual(self.press("a", "g", "n", "d", "b", "r", "x")["ai"], self.receipt)
        self.receipt["status"] = "revoked"
        state = self.press("f7", "r", "o", "d", "g")
        self.assertTrue(state["ai_locked"])
        self.assertEqual(state["documents"]["mode"], "list")
        self.assertNotIn("ai", self.press("a", "f1", "f8", "g"))
        self.assertEqual(self.service.handle.call_args_list, list(map(call, "gbrx")))
        self.assertEqual(self.press("down", "o")["documents"]["mode"], "edit")

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_frames_and_invalid_receipts(self):
        state = dict(local_disk=True, shared=True, total=1536, available=750, page=1,
                     core=True, keyboard=True, tasks=0, cpus=1, status="ready")
        view = self.press("f8", "a")
        for status in ("absent", "approved", "queued", "uncertain", "classified",
                       "executing", "done", "revoked"):
            if status == "classified":
                self.receipt.update(input_tokens=4096, output_tokens=32)
            self.receipt.update(status=status, result=1536 if status == "done" else None, denied=True)
            for width in panel.SIDES:
                self.assertEqual(len(panel.pixels(state, width, desk=view)), 3 * width * width)
        for invalid in (dict(result=12), dict(output_tokens=True), dict(input_tokens=0),
                        dict(output_tokens=33), dict(status="done"), dict(status="approved"),
                        dict(denied=1), dict(secret="no")):
            with self.assertRaises(ValueError):
                panel.pixels(state, 800, desk=dict(view, ai=dict(self.receipt, **invalid)))
        del state["shared"]
        with self.assertRaises(ValueError):
            panel.pixels(state, 800, desk=view)
