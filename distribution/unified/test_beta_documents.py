"""Local folders and saved-only statistics. / 本地目录与已保存文档统计。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock, patch

from . import documents, app_process


class Folder:
    def __init__(self, **files):
        self.files = files

    def load(self):
        return self.files.copy()

    def save(self, name, text):
        self.files[name] = text

    def rename(self, old, new):
        self.files[new] = self.files.pop(old)

    def remove(self, name):
        del self.files[name]


class LocalDocuments(unittest.TestCase):
    def setUp(self):
        self.root = Folder(demo="Root", other="Second")
        self.work = Folder(demo="hello 42")
        self.root.folder = Mock(return_value=self.work)
        self.docs = documents.Documents(self.root)

    def press(self, *keys):
        for key in keys:
            self.docs.handle(key)
            documents.validate(self.docs.snapshot())
        return self.docs.snapshot()

    def test_legacy_root_and_no_store(self):
        initial = dict(mode="list", names=["demo", "other"], index=0,
                       name="", text="", cursor=0, status="ready")
        self.assertEqual(self.press(), initial)
        with patch.object(app_process, "analyze") as analyze:
            for store in (None, Folder(**self.root.files)):
                self.docs = documents.Documents(store)
                before = self.press()
                self.assertEqual(self.press("w", "s"), before)
            analyze.assert_not_called()

    def test_same_name_isolated_and_index_reset(self):
        self.assertEqual(self.press("down", "w")["index"], 0)
        self.root.folder.assert_called_once_with("work")
        self.assertEqual(self.press("o")["text"], "hello 42")
        self.assertEqual(self.press("w", "s")["text"], "hello 42ws")
        self.assertEqual(self.press("f6")["folder"], "work")
        self.assertEqual(self.work.files, {"demo": "hello 42ws"})
        self.assertEqual(self.press("w", "o")["text"], "Root")
        self.assertNotIn("folder", self.press("f7"))
        self.press("w", "r", "b", "f6", "d", "y")
        self.assertEqual(self.work.files, {})
        self.assertEqual(self.root.files, {"demo": "Root", "other": "Second"})
        self.assertEqual(self.press("s")["mode"], "list")

    def test_saved_selection_only_and_no_text_in_stats(self):
        with patch.object(app_process, "analyze", wraps=app_process.analyze) as analyze:
            self.press("down", "o", *"secret", "s", "w")
            analyze.assert_not_called()
            state = self.press("f7", "s")
            analyze.assert_called_once_with("Second")
            self.assertEqual(state, dict(mode="stats", index=1, names=["demo", "other"],
                                         status="ready", name="", text="", cursor=0,
                                         stats=dict(characters=6, words=1, lines=1, digits=0)))
            self.assertEqual(self.press("s", "d", "f6", "w", "down", "o"), state)
            analyze.assert_called_once()
            state["stats"]["words"] = 100
            self.assertEqual(self.press()["stats"]["words"], 1)
            self.assertEqual(self.press("f7")["index"], 1)
            self.assertNotIn("stats", self.press())
            state = self.press("w", "s")
            self.assertEqual(state["folder"], "work")
            self.assertEqual(state["stats"], dict(characters=8, words=2, lines=1, digits=2))
            self.docs.cancel()
            self.assertEqual(self.press()["mode"], "list")
            self.assertNotIn("stats", self.press())

    def test_names_and_confirmations_are_not_shortcuts(self):
        with patch.object(app_process, "analyze") as analyze:
            self.assertEqual(self.press("n", "s", "w")["name"], "sw")
            self.assertEqual(self.press("f6", "w", "s", "f6", "d", "s", "w")["mode"], "delete")
            self.assertEqual(self.press("n", "r", "w", "s")["name"], "ws")
            self.root.folder.assert_not_called()
            analyze.assert_not_called()
            self.assertEqual(self.root.files["sw"], "ws")

    def test_empty_spaces_and_maximum(self):
        for text, words, lines, digits in (("", 0, 0, 0), ("   ", 0, 1, 0),
                                           ("1" * 90, 1, 1, 90), ("a " * 45, 45, 1, 0)):
            self.work.files["demo"] = text
            self.assertEqual(self.press("w", "s")["stats"],
                             dict(characters=len(text), words=words, lines=lines, digits=digits))
            self.press("f7", "w")

    def test_stale_or_bad_content_not_analyzed(self):
        for changed in ({}, {"demo": "changed"}, {"demo": "!"}):
            self.work.files = {"demo": "saved"}
            self.docs = documents.Documents(self.root)
            self.press("w")
            self.work.files = changed
            with patch.object(app_process, "analyze") as analyze:
                state = self.press("s")
                self.assertEqual(state["mode"], "error")
                self.assertEqual(state["names"], [])
                self.assertNotIn("stats", state)
                analyze.assert_not_called()

    def test_failures_do_not_leak_or_retry(self):
        with patch.object(app_process, "analyze", side_effect=ValueError("private")) as analyze:
            state = self.press("s", "s")
            self.assertEqual(state["mode"], "stats_error")
            self.assertEqual(self.press("f7", "w")["mode"], "list")
            self.assertNotIn("private", str(state))
            analyze.assert_called_once()
        self.docs = documents.Documents(self.root)
        self.root.folder.reset_mock()
        self.root.folder.side_effect = OSError("private")
        self.assertEqual(self.press("w", "s", "w")["mode"], "error")
        self.root.folder.assert_called_once_with("work")

    def test_invalid_stats_and_folder_fields(self):
        state = self.press("w", "s")
        stats = state["stats"]
        for extra in (dict(folder="root"), dict(folder="../work"), dict(folder=True),
                      dict(mode="list"), dict(name="a"), dict(names=[]), dict(text="hidden"),
                      dict(stats=None), dict(stats={}), dict(stats=dict(stats, secret="text"))):
            self.assertRaises(ValueError, documents.validate, dict(state, **extra))
        for field, value in (("words", 5), ("digits", 8), ("lines", 2), ("lines", False),
                             ("characters", 91), ("words", -1), ("digits", "2")):
            bad = dict(stats, **{field: value})
            self.assertRaises(ValueError, documents.validate, dict(state, stats=bad))
        with patch.object(app_process, "analyze", return_value=dict(stats, characters=9)):
            self.assertEqual(self.press("f7", "s")["mode"], "stats_error")

    @unittest.skipUnless(sys.platform == "linux", "Linux synthetic file")
    def test_saved_work_document_after_reopening(self):
        from ..standalone import disk

        with TemporaryFile() as image:
            image.write(disk.encode({"demo": "Root"}))
            image.flush()
            self.docs = documents.Documents(disk._Store(image.fileno()))
            self.press("w", "n", *"demo", "f6", *"hello", "space", "4", "2", "f6")
            raw = os.pread(image.fileno(), disk.SIZE, 0)
            self.assertEqual(disk.decode_folders(raw), {"root": {"demo": "Root"},
                                                       "work": {"demo": "hello 42"}})
            self.docs = documents.Documents(disk._Store(image.fileno()))
            self.assertEqual(self.press("w", "s")["stats"],
                             dict(characters=8, words=2, lines=1, digits=2))
            self.assertEqual(os.pread(image.fileno(), disk.SIZE, 0), raw)
