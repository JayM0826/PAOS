"""Automatic notices never change focus or grant a task. / 主动通知不改变焦点或授权任务。"""
import sys
import unittest
from unittest.mock import Mock

from . import desk, workspace

if sys.platform == "linux":
    from ..standalone import panel
    from ..standalone.test_panel import _artwork


class EventUI(unittest.TestCase):
    def setUp(self):
        self.service = Mock(resident=True, asynchronous=True, events=True)
        self.empty = dict(status="absent", denied=False, result=None, input_tokens=0, output_tokens=0)
        self.service.snapshot.return_value = self.empty
        self.state = dict(local_disk=True, shared=True, total=1536, available=960, page=1,
                          core=True, keyboard=True, tasks=0, cpus=1, status="ready")

    def open(self, phrase="show total memory"):
        files = Mock()
        files.load.return_value = {"demo": phrase}
        self.desktop = desk.Desk(files=files, intelligence=self.service)
        return self.press("f8", "a")

    def press(self, *keys):
        for key in keys:
            self.assertTrue(self.desktop.handle(key))
        return dict(self.desktop.snapshot([]), local_disk=True)

    def test_notice_preserves_editor_and_opens_only_on_request(self):
        self.open()
        view = self.press("f2", "a", "b")
        self.desktop.notify("classified")
        self.assertEqual(self.press(), dict(view, notice="classified"))
        self.assertEqual(self.press("c")["notice"], "classified")
        self.assertEqual(self.press("f8")["notice"], "classified")
        self.assertNotIn("notice", self.press("a", "p"))
        self.service.handle.assert_not_called()
        for invalid in ("done", "pending", None, []):
            with self.assertRaises(ValueError):
                self.desktop.notify(invalid)

    def test_local_counts_are_explicit_and_offline(self):
        for phrase, action in (("count files", "files"), ("count apps", "apps"),
                               ("show cpu count", "cpus")):
            self.assertEqual(self.open(phrase)["action"], action)
            c = Mock()
            workspace._resident_task(c, self.empty, action, events=True)
            labels = [op.args[2] for op in c.text.call_args_list]
            self.assertIn("Local only. No data sent.", labels)
            self.assertFalse(any("Paratera" in label for label in labels))
        self.service.events = False
        self.assertNotIn("ai", self.open("count files"))
        with self.assertRaises(ValueError):
            self.desktop.notify("uncertain")

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_notification_does_not_cover_application(self):
        self.open()
        for status in ("classified", "uncertain"):
            self.service.snapshot.return_value = dict(self.empty, status=status,
                **({"input_tokens": 48, "output_tokens": 1} if status == "classified" else {}))
            view = self.press("f8", "a")
            self.desktop.notify(status)
            for scene in (self.press(), self.press("f7"), self.press("f1")):
                quiet = scene.copy()
                self.assertEqual(quiet.pop("notice"), status)
                for side in panel.SIDES:
                    a = panel.pixels(self.state, side, desk=scene)
                    b = panel.pixels(self.state, side, desk=quiet)
                    self.assertNotEqual(a, b)
                    for y in range(side * 3 // 4):
                        start = (side * y + side * 184 // 800) * 4
                        end = (y + 1) * side * 4
                        self.assertEqual(a[start:end], b[start:end])
            with self.assertRaises(ValueError):
                panel.pixels(self.state, 800, desk=dict(view, notice="done"))

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_dashboard_notice_and_invalid_states(self):
        with _artwork():
            for side in panel.SIDES:
                before = panel.pixels(self.state, side)
                for status in ("classified", "uncertain"):
                    after = panel.pixels(dict(self.state, notice=status), side)
                    self.assertNotEqual(before, after)
                    self.assertEqual(before[side*side:], after[side*side:])
            with self.assertRaises(ValueError):
                panel.pixels(dict(self.state, notice="done"), 800)

    @unittest.skipUnless(sys.platform == "linux", "Linux framebuffer")
    def test_counts_have_no_usage_or_pending_state(self):
        for phrase, maximum in (("count files", 16), ("count apps", 5), ("show cpu count", 1536)):
            view = self.open(phrase)
            done = dict(self.empty, status="done", result=maximum)
            panel.pixels(self.state, 800, desk=dict(view, ai=done))
            for invalid in (dict(done, input_tokens=1, output_tokens=1), dict(done, result=0),
                            dict(done, result=maximum+1), dict(self.empty, status="pending")):
                with self.assertRaises(ValueError):
                    panel.pixels(self.state, 800, desk=dict(view, ai=invalid))
