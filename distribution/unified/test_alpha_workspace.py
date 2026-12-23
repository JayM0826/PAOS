"""Local statistics process views. / 本地统计应用进程画面。"""
import sys
import unittest
from unittest.mock import patch

from . import workspace


class StatisticsViews(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "linux", "Linux panels")
    def test_statistics_failure_requires_local_disk(self):
        from ..standalone import panel as standalone
        from . import notes, panel
        from .test_desk_boundary import frame

        state = dict(page=1, total=8000, available=4000, cpus=2, tasks=0,
                     core=True, keyboard=True, status="ready")
        doc = dict(mode="stats_error", status="stats_error", names=[], index=0,
                   name="", text="", cursor=0)
        for item in (doc, dict(doc, folder="work")):
            view = dict(app="documents", notes=notes.Notes().snapshot(), documents=item, offset=0)
            with patch.object(workspace, "render") as render:
                self.assertRaises(ValueError, standalone.pixels, state, 800, desk=view)
                self.assertRaises(ValueError, panel.pixels, dict(frame(), desk=view), 800)
                render.assert_not_called()
            for side in (800, 1200):
                actual = standalone.pixels(dict(state, local_disk=True), side,
                                           desk=dict(view, local_disk=True))
                self.assertEqual(actual, self.draw(side, item)[0])

    def draw(self, side, doc):
        desk = dict(app="documents", local_disk=True, documents=doc)
        image = workspace.render(side, desk, {}, [])
        self.assertEqual(len(image), 3*side*side)
        with patch.object(workspace.Canvas, "text") as text:
            workspace.render(side, desk, {}, [])
        labels = [call.args[2] for call in text.call_args_list]
        self.assertIn("F7 Back to list", labels)
        self.assertNotIn("S Statistics", labels)
        return image, labels

    def test_saved_counts_identify_separate_process(self):
        doc = dict(mode="stats", status="ready", names=["demo"], index=0,
                   name="", text="", cursor=0, stats=dict(characters=8, words=2, lines=1, digits=2))
        for side in (800, 1200):
            _, labels = self.draw(side, doc)
            self.assertIn("Counted by a separate app process.", labels)
            self.assertNotIn("Statistics unavailable", labels)
            self.assertEqual([s for s in labels if s.isdigit()], ["8", "2", "1", "2"])

    def test_failure_never_draws_document_or_stale_counts(self):
        doc = dict(mode="stats_error", status="stats_error", names=[], index=0,
                   name="", text="", cursor=0)
        for side in (800, 1200):
            for folder in ({}, {"folder": "work"}):
                state = dict(doc, **folder)
                image, labels = self.draw(side, state)
                self.assertIn("Statistics unavailable", labels)
                self.assertIn("Your document was not changed.", labels)
                self.assertNotIn("Saved document statistics", labels)
                self.assertNotIn("Characters", labels)
                # Defensive check even if the caller retained stale editor fields.
                # 即使调用方残留旧编辑器内容，错误页也只显示固定信息。
                stale = dict(state, names=["private"], text="private", name="private",
                             stats=dict(characters=7, words=1, lines=1, digits=0))
                self.assertEqual(image, self.draw(side, stale)[0])
