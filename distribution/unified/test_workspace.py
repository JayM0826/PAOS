"""Workspace framebuffer tests. / 桌面帧缓冲测试。"""
import unittest
from unittest.mock import patch

from . import workspace
from .notes import Notes


def _reports():
    return [dict(number=i, winner="desktop", desktop_mib=768,
                 edge_mib=768 if i == 512 else 1, desktop_low=False,
                 edge_low=i != 512) for i in range(505, 513)]


def _state():
    return dict(edge=False, allowed=False, blocked=True, remaining=10**16-1,
                credit=10**16-1, worker=0, status="rotated", approval=False,
                generation=1, boots=1, completed=512, page=1, device="a"*16,
                latest="desktop", route="online-fixture")


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.rows = _reports()
        self.state = _state()
        self.desk = dict(app="home", notes=Notes().snapshot(), offset=0)

    def frame(self, app, side=800):
        return workspace.render(side, dict(self.desk, app=app), self.state, self.rows)

    def test_frame_sizes_and_navigation(self):
        for side in (800, 1200):
            for i, app in enumerate(("home", "notes", "insights", "devices", "files"), 1):
                with self.subTest(side=side, app=app):
                    image = self.frame(app, side)
                    self.assertIsInstance(image, bytearray)
                    self.assertEqual(len(image), 3*side*side)
                    # Sample the selected key's highlight in BGR order.
                    # 以 BGR 顺序检查当前应用按键的高亮。
                    start = ((92 + i*58)*side//800 * side + 16*side//800)*4
                    self.assertEqual(image[start:start+3], bytes.fromhex("cae67a"))

    def test_note_storage_labels_and_controls(self):
        for side in (800, 1200):
            for storage, status in ((None, "RAM only"), ("ready", "Ready to save"),
                                    ("dirty", "Unsaved changes"), ("saved", "Saved"),
                                    ("disabled", "Notes disabled"), ("error", "Storage error")):
                with self.subTest(side=side, storage=storage):
                    if storage is not None:
                        self.desk["storage"] = storage
                    else:
                        self.desk.pop("storage", None)
                    self.assertEqual(len(self.frame("notes", side)), 3*side*side)
                    with patch.object(workspace.Canvas, "text") as text:
                        self.frame("notes", side)
                    labels = [call.args[2] for call in text.call_args_list]
                    editable = storage not in ("disabled", "error")
                    self.assertIn(status, labels)
                    self.assertEqual("RAM only" in labels, storage is None)
                    self.assertEqual("Note 1" in labels, editable)
                    self.assertEqual("F6 Save note" in labels, editable and storage is not None)
                    self.assertEqual("F7 Disable" in labels, editable and storage is not None)
                    self.assertEqual("F7  Restore notes" in labels, storage == "disabled")

    def test_cursor_wrap_and_end(self):
        note = self.desk["notes"]
        note.update(text="m"*90, counts=[90, 0, 0])
        for pos, x, y in ((0, 247, 222), (23, 661, 222), (24, 247, 271),
                          (72, 247, 369), (90, 571, 369)):
            note["cursor"] = pos
            image = self.frame("notes")
            start = (y*800+x)*4
            self.assertEqual(image[start:start+3], bytes.fromhex("646b00"))

    def test_note_stays_in_editor(self):
        for app in ("home", "devices", "files", "insights", "notes"):
            self.desk["notes"] = Notes().snapshot()
            before = self.frame(app)
            self.desk["notes"].update(text="sample", counts=[6, 0, 0], cursor=6)
            self.assertEqual(before == self.frame(app), app != "notes")

    def test_file_selection_and_tied_display_values(self):
        with patch.object(workspace.Canvas, "text") as text:
            self.frame("files")
            labels = [call.args[2] for call in text.call_args_list]
            self.assertIn("Report 512", labels)
            self.assertEqual(labels.count("768 MiB"), 2)
            self.assertEqual(labels.count("Desktop"), 2)
            self.assertNotIn("Right  Newer", labels)
            text.reset_mock()
            self.desk["offset"] = 7
            self.frame("files")
            labels = [call.args[2] for call in text.call_args_list]
            self.assertIn("Report 505", labels)
            self.assertIn("Below 20%", labels)
            self.assertNotIn("Left  Older", labels)

    def test_empty_reports(self):
        for app in ("files", "insights"):
            self.rows = _reports()
            before = self.frame(app)
            self.rows = []
            self.assertNotEqual(before, self.frame(app))


if __name__ == "__main__":
    unittest.main()
