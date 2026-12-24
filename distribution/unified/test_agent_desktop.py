"""Offline task viewer checks. No actual keyboard or framebuffer.
离线验证任务界面，不访问真实键盘或帧缓冲。
"""
import sys
import unittest
from unittest.mock import Mock, patch, call

from . import agent_desktop as ui


def row(n, status="draft"):
    return {"id": n, "name": "sample", "cap": "file.inspect", "status": status,
            "result": 17 if status == "done" else None}


def tasks(*items):
    return {"ok": True, "data": list(items)}


class Desktop(unittest.TestCase):
    def session(self, dispatch, *strokes):
        keys, paint = Mock(fd=21), Mock()
        keys.read.side_effect = strokes
        with patch.object(ui.select, "select", return_value=([21], [], [])):
            ui._session(dispatch, keys, paint)
        keys.set_local.assert_called_once_with(True)
        self.assertEqual(keys.arm.call_count, paint.call_count)
        return paint

    def test_actions_target_visible_id_and_ignore_old_positions(self):
        dispatch = Mock(side_effect=[
            tasks(row(3), row(9)), {"ok": True}, tasks(row(9, "approved"), row(3)),
            {"ok": True}, tasks(row(9, "done"), row(3)),
            {"ok": True}, tasks(row(9, "done"), row(3, "revoked"))])
        paint = self.session(dispatch, "r", "down", "g", "g", "r", "r", "right", "x", "x",
                             "left", "up", "esc")
        listing = call({"op": "task.list"})
        self.assertEqual(dispatch.call_args_list, [
            listing, call({"op": "task.approve", "id": 9}),
            listing, call({"op": "task.run", "id": 9}),
            listing, call({"op": "task.revoke", "id": 3}), listing])
        self.assertEqual(paint.call_args.args[1], 0)

    def test_uncertain_never_replayed(self):
        dispatch = Mock(side_effect=[tasks(row(2, "approved")), {"ok": False, "error": "uncertain"},
                                     tasks(row(2, "uncertain"))])
        paint = self.session(dispatch, "r", "r", "g", "x", "esc")
        self.assertEqual(dispatch.call_count, 3)
        self.assertIn("receipt", paint.call_args.args[2])

    def test_unavailable_or_invalid_rows_cannot_arm(self):
        for reply in ({"ok": False}, tasks(row(1), row(1)), tasks(row(129)), tasks(row(True)),
                      tasks(dict(row(1), name="../x")), tasks(dict(row(2), cap="unknown")),
                      tasks(dict(row(1), status="done")), tasks(dict(row(1), result=True)),
                      tasks(row(3, "bogus")), tasks(dict(row(2), cap="memory.read"))):
            keys = Mock()
            with self.assertRaises(ValueError):
                ui._session(Mock(return_value=reply), keys, Mock())
            keys.arm.assert_not_called()

    def test_memory_tasks_have_no_document(self):
        dispatch = Mock(return_value=tasks(dict(row(2), name="", cap="memory.read")))
        paint = self.session(dispatch, "esc")
        self.assertEqual(paint.call_args.args[0][0]["name"], "")

    def test_result_bounds_by_capability(self):
        memory = dict(row(1, "done"), name="", cap="memory.read")
        for item, valid, invalid in ((memory, (0, 2**63 - 1), (-1, 2**63)),
                                     (dict(row(3, "done"), cap="file.protect"), (1,), (-1, 0, 2)),
                                     (row(2, "done"), (1, 80), (0, 81))):
            for value in valid:
                receipt = dict(item, result=value)
                rows = ui._tasks(Mock(return_value=tasks(receipt)))
                self.assertEqual(rows, [receipt])
                ui._pixels(800, rows, 0, "")
            for value in (*invalid, None, True, False, 0.0, "1"):
                with self.subTest(cap=item["cap"], value=value), self.assertRaises(ValueError):
                    ui._tasks(Mock(return_value=tasks(dict(item, result=value))))

    def test_read_only_lock_cannot_be_removed_with_revoke(self):
        draft = dict(row(1), cap="file.protect")
        approved = dict(draft, status="approved")
        done = dict(draft, status="done", result=1)
        dispatch = Mock(side_effect=[tasks(draft), {"ok": True}, tasks(approved),
                                     {"ok": True}, tasks(done)])
        self.session(dispatch, "g", "r", "x", "esc")
        self.assertEqual(dispatch.call_count, 5)
        self.assertEqual(dispatch.call_args_list[-2], call({"op": "task.run", "id": 1}))
        for task in (draft, approved, done):
            with patch.object(ui, "Canvas") as canvas:
                ui._pixels(800, [task], 0, "")
                labels = [op.args[2] for op in canvas.return_value.text.call_args_list]
                self.assertTrue(any("Read-only lock" in label for label in labels))
                self.assertIn("Revoking a task cannot remove a lock.", labels)
                self.assertIn("Operator only: file unprotect sample", labels)

    def test_idle_and_empty(self):
        dispatch = Mock(return_value=tasks())
        self.session(dispatch, "down", "g", "x", "r", "esc")
        dispatch.assert_called_once_with({"op": "task.list"})
        keys = Mock(fd=1)
        with patch.object(ui.select, "select", return_value=([], [], [])):
            ui._session(dispatch, keys, Mock())
        keys.read.assert_not_called()

    def test_both_frame_sizes_and_pagination(self):
        rows = [row(i) for i in range(1, 129)]
        rows[0].update(name="a" * 12)
        rows[-1].update(cap="memory.read", name="", status="done", result=2**63 - 1)
        for width in (800, 1200):
            first = ui._pixels(width, rows, 0, "")
            self.assertEqual(len(first), width * width * 3)
            for i in (1, 6, 127):
                self.assertNotEqual(first, ui._pixels(width, rows, i, ""))
            self.assertNotEqual(first, ui._pixels(width, [], 0, ""))
            for status in ui._ACTIONS:
                ui._pixels(width, [row(1, status)], 0, "Check task and receipt.")

    @unittest.skipUnless(sys.platform == "linux", "guest device adapter")
    def test_framebuffer_cleared_and_keyboard_released(self):
        from ..standalone import panel
        keys = Mock(fd=8)
        keys.read.return_value = "esc"
        visible = []
        screen = bytearray(800 * 600 * 4)
        keys.arm.side_effect = lambda: visible.append(bytes(screen))
        with (patch.object(ui, "__file__", "/distribution/unified/agent_desktop.py"),
              patch.object(ui.os, "geteuid", return_value=1101),
              patch.object(panel, "Keyboard", return_value=keys),
              patch.object(panel.kb, "_get", return_value=b"\xff" * 96),
              patch.object(panel.fb, "geometry", return_value=(800, 600, 0, 3200, len(screen))),
              patch.object(ui.select, "select", return_value=([8], [], [])),
              patch("fcntl.ioctl"), patch("builtins.open"), patch("mmap.mmap") as mapping):
            mapping.return_value.__enter__.return_value = screen
            self.assertTrue(ui.desktop(Mock(return_value=tasks(row(1)))))
        self.assertEqual(visible, [ui._pixels(800, [row(1)], 0, "")])
        self.assertEqual(screen, ui.Canvas(800, ui._INK).image)
        keys.close.assert_called_once_with()

    @unittest.skipUnless(sys.platform == "linux", "guest device adapter")
    def test_missing_keyboard_fails_before_display_or_service(self):
        from ..standalone import panel
        dispatch = Mock()
        with (patch.object(ui, "__file__", "/distribution/unified/agent_desktop.py"),
              patch.object(ui.os, "geteuid", return_value=1101),
              patch.object(panel, "Keyboard", side_effect=FileNotFoundError),
              patch("builtins.open") as device):
            self.assertFalse(ui.desktop(dispatch))
            device.assert_not_called()
            dispatch.assert_not_called()
