"""Workspace framebuffer tests. / 桌面帧缓冲测试。"""
import unittest
from unittest.mock import patch

from . import catalog, documents, workspace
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
            for i, app in enumerate(("home", "notes", "insights", "devices", "files", "documents", "apps")):
                with self.subTest(side=side, app=app):
                    if app == "documents":
                        self.desk[app] = documents.Documents(None).snapshot()
                    elif app == "apps":
                        self.desk[app] = catalog.Catalog().snapshot()
                    image = self.frame(app, side)
                    if app in ("documents", "apps"):
                        self.desk.pop(app)
                    self.assertIsInstance(image, bytearray)
                    self.assertEqual(len(image), 3*side*side)
                    # Sample the selected key's highlight in BGR order.
                    # 以 BGR 顺序检查当前应用按键的高亮。
                    start = ((150 + i*52)*side//800 * side + 16*side//800)*4
                    self.assertEqual(image[start:start+3], bytes.fromhex("cae67a"))

    def labels(self, app):
        with patch.object(workspace.Canvas, "text") as text:
            self.frame(app)
        return [entry.args[2] for entry in text.call_args_list]

    def test_shortcuts_and_offline_status(self):
        labels = self.labels("home")
        for key in ("F8", "Documents", "F9", "Apps"):
            self.assertIn(key, labels)
        self.assertIn("Offline view - AI off", self.labels("insights"))

    def test_document_modes(self):
        for side in (800, 1200):
            docs = documents.Documents(None)
            for keys, marker in (
                ("", "N New"), ("n", "New document"), (("f6",), "Enter a name"),
                ((*"abcdefghijkl", "f6"), "Editing"), ("Z"*90, "Unsaved changes"),
                (("f6",), "Saved"), ("r", "Rename abcdefghijkl"),
                ((*"abcdefghijkl", "f6"), "Name in use"), (("f7", "d"), "Y Delete    N Keep"),
                ("y", "Deleted"),
            ):
                for key in keys:
                    docs.handle(key)
                self.desk["documents"] = docs.snapshot()
                self.assertIn(marker, self.labels("documents"))
                self.assertEqual(len(self.frame("documents", side)), 3*side*side)
                if marker == "Saved":
                    self.assertNotIn("Z"*24, self.labels("documents"))

    def test_apps_session_and_confirmation(self):
        for side in (800, 1200):
            apps = catalog.Catalog()
            for key, marker in (("d", "Disabled"), ("x", "Uninstall Notes?"),
                                ("y", "I Reinstall"), ("i", "D Disable    X Uninstall")):
                apps.handle(key)
                self.desk["apps"] = apps.snapshot()
                self.assertIn(marker, self.labels("apps"))
                self.assertIn("This session only", self.labels("apps"))
                self.assertEqual(len(self.frame("apps", side)), 3*side*side)

    def test_ram_documents_and_session_only_uninstall(self):
        self.state = dict(ram_only=True)
        self.assertIn("Documents in RAM only", self.labels("home"))
        docs = documents.Documents(None)
        for key in ("n", "a", "f6", "x", "f6", "r", "f7", "d"):
            docs.handle(key)
            doc = self.desk["documents"] = docs.snapshot()
            labels = self.labels("documents")
            self.assertIn("RAM only", labels)
            self.assertNotIn("Saved", labels)
            if doc["mode"] == "edit":
                self.assertIn("F6 Save to RAM     F7 Cancel", labels)
            if doc["status"] == "saved":
                self.assertIn("Saved to RAM", labels)
            for side in (800, 1200):
                self.assertEqual(len(self.frame("documents", side)), 3*side*side)
        self.desk.pop("documents")
        self.desk["apps"] = dict(index=4, states=["enabled"]*5, confirm=True)
        self.assertIn("Data stays in RAM this session.", self.labels("apps"))

    def test_only_documents_persist_on_standalone_disk(self):
        self.desk["local_disk"] = True
        self.state = dict(local_disk=True, ram_only=False)
        self.rows = []
        self.assertIn("F8 Documents on local disk", self.labels("home"))
        self.assertIn("Other apps in RAM only", self.labels("home"))
        self.assertIn("RAM only", self.labels("notes"))
        for app in ("insights", "files"):
            self.assertIn("F8 opens documents on the local disk.", self.labels(app))
        for index in (0, 4):
            self.desk["apps"] = dict(index=index, states=["enabled"]*5, confirm=True)
            self.assertEqual("Saved data will be kept." in self.labels("apps"), index == 4)
        self.desk.pop("apps")
        docs = documents.Documents(None)
        for key in ("n", "a", "f6", "x", "f6", "r", "f7", "d"):
            docs.handle(key)
            doc = self.desk["documents"] = docs.snapshot()
            labels = self.labels("documents")
            self.assertIn("Local disk", labels)
            self.assertNotIn("RAM only", labels)
            self.assertEqual("Saved to disk" in labels, doc["status"] == "saved")
            if doc["mode"] == "edit":
                self.assertIn("F6 Save to disk     F7 Cancel", labels)
            for side in (800, 1200):
                self.assertEqual(len(self.frame("documents", side)), 3*side*side)

    def test_ram_local_device_and_preview_reports(self):
        self.state = dict(ram_only=True)
        self.assertIn("Device readings unavailable in preview.", self.labels("devices"))
        self.assertIn("Report 512", self.labels("files"))
        self.assertIn("Available MiB in saved reports 505 to 512", self.labels("insights"))
        self.state.update(total=9999999999, available=9999999998, cpus=9999999999,
                          tasks=9999999999, core=False, keyboard=False, status="denied")
        self.rows = []
        labels = self.labels("devices")
        self.assertIn("Available memory  9999999998 MiB", labels)
        self.assertIn("Core unavailable   Keyboard unavailable", labels)
        self.assertIn("Offline view - AI off", self.labels("insights"))
        for app in ("devices", "files", "insights"):
            if app != "devices":
                self.assertIn("No comparison reports in RAM mode.", self.labels(app))
            for side in (800, 1200):
                self.assertEqual(len(self.frame(app, side)), 3*side*side)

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
