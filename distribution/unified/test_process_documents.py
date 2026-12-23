"""Selected saved text only, with no retry on failure. / 只处理选中的已存正文，失败不重试。"""
import subprocess
import unittest
from unittest.mock import Mock, patch

from . import app_process, documents, text_service


class ProcessDocuments(unittest.TestCase):
    def setUp(self):
        self.root = Mock(spec=["load", "folder"])
        self.root.load.return_value = {"root": "Other folder"}
        self.work = self.root.folder.return_value
        self.work.load.return_value = {"a": "Other document", "demo": "hello 42"}
        self.docs = documents.Documents(self.root)
        self.listing = self.press("w", "down")

    def press(self, *keys):
        for key in keys:
            self.docs.handle(key)
            documents.validate(self.docs.snapshot())
        return self.docs.snapshot()

    def test_child_receives_only_saved_selection(self):
        with (patch.object(app_process, "analyze", wraps=app_process.analyze) as child,
              patch.object(text_service, "analyze", side_effect=AssertionError("in-process fallback"))):
            self.press("o", *"draft", "s")
            child.assert_not_called()
            state = self.press("f7", "s")
            child.assert_called_once_with("hello 42")
            self.assertEqual(state["stats"], dict(characters=8, words=2, lines=1, digits=2))
            self.assertEqual(state["text"], "")
            self.assertEqual(self.press("f7"), self.listing)
            child.assert_called_once()
        self.work.save.assert_not_called()

    def test_failure_hides_content_and_preserves_selection(self):
        with (patch.object(app_process, "analyze", side_effect=ValueError("private")) as child,
              patch.object(text_service, "analyze", side_effect=AssertionError("in-process fallback"))):
            state = self.press("s")
            self.assertEqual(state, dict(mode="stats_error", status="stats_error", names=[],
                                         folder="work", index=0, text="", name="", cursor=0))
            self.assertEqual(self.press("s", "w", "o", "f6", "d", "y", "up"), state)
            self.assertEqual(self.press("f7"), self.listing)
            self.assertEqual(self.press("o")["text"], "hello 42")
            child.assert_called_once_with("hello 42")
        self.work.save.assert_not_called()
        self.work.remove.assert_not_called()
        self.work.rename.assert_not_called()

    def test_process_faults_and_manual_recovery(self):
        for fault in (OSError("unavailable"), subprocess.TimeoutExpired("private", 1)):
            with self.subTest(kind=type(fault)), patch.object(app_process, "_exchange", side_effect=fault) as send:
                self.assertEqual(self.press("s")["mode"], "stats_error")
                self.docs.cancel()
                self.assertEqual(self.press(), self.listing)
                send.assert_called_once()
        with patch.object(app_process, "analyze", wraps=app_process.analyze) as child:
            self.assertEqual(self.press("o")["text"], "hello 42")
            self.press("f7")
            child.assert_not_called()
            self.assertEqual(self.press("s")["mode"], "stats")
            child.assert_called_once_with("hello 42")

    def test_invalid_reply_never_reuses_previous_result(self):
        valid = self.press("s")["stats"]
        for result in (None, {}, dict(valid, characters=7), dict(valid, digits=True),
                       dict(valid, text="private")):
            with patch.object(app_process, "analyze", return_value=result):
                state = self.press("f7", "s")
                self.assertEqual(state["mode"], "stats_error")
                self.assertNotIn("stats", state)
                self.assertNotIn("private", str(state))

    def test_reject_data_in_failure_frame(self):
        with patch.object(app_process, "analyze", side_effect=ValueError):
            state = self.press("s")
        for change in (dict(text="hidden"), dict(name="demo"), dict(names=["demo"]),
                       dict(stats={}), dict(status="ready"), dict(mode="error")):
            self.assertRaises(ValueError, documents.validate, dict(state, **change))

    def test_storage_failure_remains_blocked(self):
        self.work.load.side_effect = OSError("private")
        with patch.object(app_process, "analyze") as child:
            self.assertEqual(self.press("s", "f7", "o", "s")["mode"], "error")
            child.assert_not_called()
