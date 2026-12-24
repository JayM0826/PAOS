"""Home task selection, source locks and script rendering. / 任务选择、源文件保护及字形。"""
import sys
import unittest
from unittest.mock import Mock, call

from . import desk, home_text, raster, workspace

if sys.platform == "linux":
    from ..standalone import panel


class HomeUI(unittest.TestCase):
    def setUp(self):
        self.files = Mock(home=True)
        self.files.load.return_value = {"read": "count files", "todo": "personal"}
        self.files.folder.return_value = Mock(home=True)
        self.files.folder.return_value.load.return_value = {}
        self.service = Mock(home=True, resident=True, asynchronous=True, events=True, action="files")
        self.service.locked.return_value = False
        self.service.history.return_value = dict(id=0, count=0, folder="root", name="read")
        self.service.snapshot.return_value = dict(status="absent", denied=False, result=None,
                                                  input_tokens=0, output_tokens=0)
        self.desktop = desk.Desk(files=self.files, intelligence=self.service)
        self.state = dict(total=1536, available=960, page=1, core=True, keyboard=True,
                          tasks=0, cpus=1, status="ready")

    def press(self, *keys):
        for key in keys:
            self.assertTrue(self.desktop.handle(key))
        return self.desktop.snapshot([])

    def test_task_keys_are_scoped_to_panel(self):
        self.assertNotIn("ai", self.press("f8", "down", "a"))
        self.service.select.assert_not_called()
        self.service.select.return_value = False
        self.assertNotIn("ai", self.press("up", "a"))
        self.service.select.return_value = True
        self.assertEqual(self.press("a")["history"]["id"], 0)
        self.service.select.assert_called_with("root", "read")
        self.service.handle.assert_not_called()
        self.press("left", "right", "n", "g", "r", "x", "p", "f7")
        self.assertEqual(self.service.handle.call_args_list,
                         [call(k) for k in ("left", "right", "n", "g", "r", "x")])

    def test_locked_document_does_not_block_other_edits(self):
        self.service.locked.return_value = True
        view = self.press("f8", "o", "r", "d")
        self.assertTrue(view["ai_locked"])
        self.assertEqual(view["documents"]["mode"], "list")
        self.service.locked.assert_called_with("root", "read")
        self.assertEqual(self.press("down", "o")["documents"]["mode"], "edit")
        self.service.locked.return_value = False
        self.assertEqual(self.press("f7", "up", "o")["documents"]["mode"], "edit")

    def test_chinese_in_work_folder(self):
        view = self.press("f8", "w", "n", "t", "f6", *"cha wenjian", "tab")
        self.assertEqual(view["documents"]["text"], "查文件")
        self.assertTrue(self.press("f6")["ai_ready"])
        self.assertEqual(self.files.folder.return_value.save.call_args_list,
                         [call("t", ""), call("t", "查文件")])
        self.press("a")
        self.service.select.assert_called_once_with("work", "t")

    def test_editor_character_coverage(self):
        self.assertEqual(home_text.GLYPHS, raster._HAN.keys())
        for side in (800, 1200):
            canvas = raster.Canvas(side, 0)
            images = set()
            for char, strokes in raster._HAN.items():
                self.assertTrue(all(len(path) >= 4 and not len(path) % 2 for path in strokes.split()))
                canvas.rect(0, 0, 18, 21, 0)
                canvas.text(0, 0, char, 0xffffff, 3)
                tile = b"".join(canvas.image[y * side * 4:(y * side + side * 18 // 800) * 4]
                                for y in range(side * 21 // 800))
                self.assertIn(b"\xff" * 4, tile)
                images.add(tile)
            self.assertEqual(len(images), len(home_text.GLYPHS))

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_history_after_removal_and_concurrent_notice(self):
        self.service.history.return_value.update(id=128, count=128)
        self.service.snapshot.return_value.update(status="done", result=2)
        self.press("f8", "d", "y", "d", "y")
        view = self.press("h")
        self.service.handle.assert_called_once_with("h")
        self.assertEqual(view["documents"]["names"], [])
        self.desktop.notify("classified")
        self.assertEqual(self.press(), dict(view, notice="classified"))
        disk = dict(self.state, local_disk=True, shared=True)
        for width in panel.SIDES:
            panel.pixels(disk, width, desk=dict(self.press(), local_disk=True))
        for invalid in (dict(id=0), dict(count=129), dict(id=True), dict(folder="tmp"), dict(name="../")):
            history = dict(view["history"], **invalid)
            with self.assertRaises(ValueError):
                panel.pixels(disk, 800, desk=dict(view, local_disk=True, history=history))

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_ram_workflow(self):
        self.desktop.home_ram = True
        for scene in (self.press("f8"), self.press("a"), self.press("f7", "w"),
                      self.press("n", "a", "f6", *"cha wenjian", "tab")):
            for width in panel.SIDES:
                panel.pixels(self.state, width, desk=scene)
            with self.assertRaises(ValueError):
                panel.pixels(dict(self.state, local_disk=True, shared=True), 800,
                             desk=dict(scene, local_disk=True))
        canvas = Mock()
        workspace._history_task(canvas, self.service.snapshot(), "files", self.service.history(), True)
        labels = [op.args[2] for op in canvas.text.call_args_list]
        self.assertIn("RAM only", labels)
        self.assertIn("Local only. No data sent.", labels)
        self.assertIn("Source  /read", labels)
