"""Desktop controller and renderer boundaries. / 桌面控制器与渲染边界。"""
import json
import sys
import unittest
from unittest.mock import Mock, patch

if sys.platform == "linux":
    from . import catalog, documents, notes, panel


def frame():
    limit = 10**16 - 1
    rows = [dict(number=i, winner="desktop", desktop_mib=768, edge_mib=767,
                 desktop_low=False, edge_low=False) for i in range(505, 513)]
    note = dict(slot=3, text="Z" * 90, cursor=90, counts=[90, 90, 90])
    return dict(page=1, status="rotated", approval=False, allowed=False, edge=False,
                device="a" * 16, boots=limit, generation=limit, blocked=False,
                worker=limit, credit=limit, remaining=limit, completed=512,
                latest="desktop", route="online-fixture", report=None, rows=rows,
                desk=dict(app="notes", notes=note, offset=7))


@unittest.skipUnless(sys.platform == "linux", "Linux panel")
class DeskBoundary(unittest.TestCase):
    def setUp(self):
        self.screen = object.__new__(panel.Panel)

    def reject(self, state):
        with self.assertRaises(ValueError):
            self.screen.snapshot(state)
        with patch.object(panel.workspace, "render") as render:
            with self.assertRaises(ValueError):
                panel.pixels(state, 800)
            render.assert_not_called()

    def test_eight_rows_and_full_note_fit_one_wire_frame(self):
        state = frame()
        state["desk"]["storage"] = "ready"
        self.check_wire(state)

    def test_maximum_document_and_catalog_wire_frames(self):
        state = frame()
        doc = dict(mode="edit", names=["a"*11+str(i) for i in range(8)], index=7,
                   name="", text="Z"*90, cursor=90, status="dirty")
        for app, item in (("documents", doc), ("apps", catalog.Catalog().snapshot())):
            state["desk"] = dict(app=app, notes=notes.Notes().snapshot(), offset=7, **{app: item})
            self.check_wire(state)
            for side in (800, 1200):
                self.assertEqual(len(panel.pixels(state, side)), 3*side*side)

    def check_wire(self, state):
        process = self.screen.process = Mock()
        process.stdin.write.side_effect = len
        process.stdout.read.return_value = b"+"
        self.screen.first_frame = True
        with patch.object(panel.base.select, "select", return_value=([process.stdout], [], [])):
            self.screen.render(state)
        process.stdin.write.assert_called_once()
        wire = process.stdin.write.call_args.args[0]
        self.assertEqual(panel.Panel.frame_limit, 2048)
        self.assertEqual(panel.base.Panel.frame_limit, 512)
        self.assertLessEqual(len(wire), 2048)
        self.assertTrue(wire.endswith(b"\n"))
        self.assertEqual(wire.count(b"\n"), 1)
        self.assertEqual(json.loads(wire), state)

    def test_reject_mixed_views_and_unexpected_fields(self):
        state = frame()
        for changes in (dict(approval=True), dict(approval=0), dict(page=9),
                        dict(status="pending"), dict(latest="edge"),
                        dict(report=state["rows"][-1]), dict(extra="private"),
                        dict(rows=None)):
            with self.subTest(change=next(iter(changes))):
                self.reject(dict(state, **changes))
        for changes in (dict(app="approval"), dict(offset=True), dict(offset=-1),
                        dict(offset=8), dict(hidden="text")):
            with self.subTest(changes=changes):
                self.reject(dict(state, desk=dict(state["desk"], **changes)))

    def test_hidden_note_content_and_metadata_rejected(self):
        for app in ("home", "insights", "devices", "files"):
            with self.subTest(app=app):
                state = frame()
                state["desk"]["app"] = app
                self.reject(state)
                note = state["desk"]["notes"] = notes.Notes().snapshot()
                note["counts"][1] = 1
                self.reject(state)
                note["counts"][1] = 0
                self.assertEqual(self.screen.snapshot(state), state)

    def test_storage_only_in_notes_and_never_during_approval(self):
        state = frame()
        desk = state["desk"]
        for storage in ("ready", "saved", "dirty", "disabled", "error"):
            with self.subTest(storage=storage):
                desk.update(app="notes", storage=storage, notes=notes.Notes().snapshot())
                self.assertEqual(self.screen.snapshot(state), state)
                self.reject(dict(state, approval=True))
                for app in ("home", "insights", "devices", "files"):
                    self.reject(dict(state, desk=dict(desk, app=app)))
        for storage in (None, True, 1, [], {}, "", "RAM", "Ready", "saved ", "error\n"):
            with self.subTest(storage=storage):
                self.reject(dict(state, desk=dict(desk, storage=storage)))

    def test_inactive_notes_require_blank_snapshot(self):
        state = frame()
        for storage in ("disabled", "error"):
            state["desk"]["storage"] = storage
            for change in (dict(slot=2), dict(counts=[0, 1, 0]),
                           dict(text="a", counts=[1, 0, 0]), dict(cursor=False)):
                with self.subTest(storage=storage, change=change):
                    state["desk"]["notes"] = dict(notes.Notes().snapshot(), **change)
                    self.reject(state)

    def test_app_snapshots_never_cross_focus(self):
        state = frame()
        for app, item in (("documents", documents.Documents(None).snapshot()),
                          ("apps", catalog.Catalog().snapshot())):
            desk = dict(app=app, notes=notes.Notes().snapshot(), offset=0)
            self.reject(dict(state, desk=desk))
            desk[app] = item
            self.reject(dict(state, desk=desk, approval=True))
            for change in (dict(storage="saved"), dict(notes=state["desk"]["notes"]),
                           {app: dict(item, index=True)}, {app: dict(item, text="hidden")}):
                self.reject(dict(state, desk=dict(desk, **change)))
            for other in ("home", "notes", "insights", "devices", "files", "documents", "apps"):
                if other != app:
                    self.reject(dict(state, desk=dict(desk, app=other)))

    def test_only_latest_contiguous_public_window(self):
        state = frame()
        rows = state["rows"]
        old = [dict(row, number=row["number"] - 1) for row in rows]
        for bad in ([], rows[1:], old, old[:1] + rows, rows[::-1], rows[:-1] + rows[-2:-1]):
            with self.subTest(numbers=[row["number"] for row in bad]):
                self.reject(dict(state, rows=bad))
        for changes in (dict(notification="private"), dict(edge_mib=True),
                        dict(desktop_low=0), dict(winner="edge")):
            with self.subTest(changes=changes):
                self.reject(dict(state, rows=[dict(rows[0], **changes)] + rows[1:]))
