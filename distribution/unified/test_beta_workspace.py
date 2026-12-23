"""Local document navigation and saved counts. / 本地文档导航和已保存内容统计。"""
import sys
import unittest
from unittest.mock import patch

from . import workspace


class DiskViews(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "linux", "Linux panels")
    def test_disk_fields_rejected_before_rendering_on_other_panels(self):
        from ..standalone import panel as standalone
        from . import notes, panel
        from .test_desk_boundary import frame

        state = dict(page=1, total=8000, available=4000, cpus=2, tasks=0,
                     core=True, keyboard=True, status="ready")
        base = dict(mode="list", status="ready", names=["demo"], index=0,
                    name="", text="", cursor=0)
        stats = dict(characters=8, words=2, lines=1, digits=2)
        for doc in (dict(base, folder="work"), dict(base, mode="stats", stats=stats),
                    dict(base, mode="stats", stats=stats, folder="work")):
            view = dict(app="documents", offset=0, notes=notes.Notes().snapshot(), documents=doc)
            with patch.object(workspace, "render") as render:
                self.assertRaises(ValueError, standalone.pixels, state, 800, desk=view)
                self.assertRaises(ValueError, panel.pixels, dict(frame(), desk=view), 800)
                render.assert_not_called()
            image = standalone.pixels(dict(state, local_disk=True), 800,
                                      desk=dict(view, local_disk=True))
            self.assertEqual(len(image), 3*800*800)

    def frame(self, side, doc, *, disk=True, ram=False):
        desk = dict(app="documents", documents=doc)
        if disk:
            desk["local_disk"] = True
        state = dict(ram_only=ram)
        image = workspace.render(side, desk, state, [])
        self.assertEqual(len(image), 3*side*side)
        with patch.object(workspace.Canvas, "text") as text:
            workspace.render(side, desk, state, [])
        labels = []
        for call in text.call_args_list:
            x, y, label, _, *size = call.args
            scale = size[0] if size else 2
            self.assertLessEqual(x + len(label)*6*scale, 800)
            self.assertLessEqual(y + 7*scale, 600)
            labels.append(label)
        return labels

    def test_folder_and_selected_document_actions(self):
        for side in (800, 1200):
            doc = dict(mode="list", status="ready", names=[], index=0, name="", text="", cursor=0)
            labels = self.frame(side, doc)
            self.assertIn("Folder /", labels)
            self.assertIn("W Open /work", labels)
            self.assertNotIn("S Statistics", labels)
            doc.update(names=["a"*11+str(i) for i in range(8)], index=7, status="full")
            labels = self.frame(side, dict(doc, folder="work"))
            self.assertIn("Folder /work", labels)
            self.assertIn("W Open root /", labels)
            self.assertIn("S Statistics", labels)
            for ram in (False, True):
                labels = self.frame(side, doc, disk=False, ram=ram)
                self.assertNotIn("S Statistics", labels)
                self.assertNotIn("Folder /", labels)
                self.assertNotIn("W Open /work", labels)

    def test_saved_statistics_without_editor(self):
        for side in (800, 1200):
            doc = dict(mode="stats", status="ready", names=["a", "demo"], index=1,
                       name="", text="", cursor=0, folder="work",
                       stats=dict(characters=8, words=2, lines=1, digits=2))
            labels = self.frame(side, doc)
            for label in ("demo", "Folder /work", "Saved document statistics",
                          "Characters", "Words", "Lines", "Digits", "F7 Back to list"):
                self.assertIn(label, labels)
            self.assertEqual([s for s in labels if s.isdigit()], ["8", "2", "1", "2"])
            self.assertNotIn("a", labels)
            self.assertNotIn("S Statistics", labels)
            self.assertNotIn("W Open root /", labels)
