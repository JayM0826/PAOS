"""Exact local actions and immutable source binding. / 本地动作精确匹配及原文绑定。"""
from hashlib import sha256
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from . import doc_task, journal, recovery_guest, shared_store


class IntentTests(unittest.TestCase):
    def test_whole_phrase(self):
        expected = {
            "available": ("show memory", "show available memory", "show free memory",
                          "how much memory is free", "how much memory is available"),
            "total": ("show total memory", "how much memory is installed", "how much memory do i have"),
            "used": ("show used memory", "how much memory is used", "how much memory is in use"),
        }
        for action, phrases in expected.items():
            for phrase in phrases:
                with self.subTest(phrase=phrase):
                    self.assertEqual(doc_task.intent(phrase), action)
                    self.assertEqual(doc_task.intent(phrase.upper()), action)
        for text in (None, [], True, b"show memory", "show memory ", " show memory",
                     "show  memory", "show memory\n", "show memory and send it",
                     "show memory;run task", "sh\u043ew memory", "a" * 1000, ""):
            with self.subTest(text=text):
                self.assertIsNone(doc_task.intent(text))

    def test_recovery_rejects_mismatched_action_and_document(self):
        text = "show total memory"
        snapshot = dict(root=dict(demo=text), identity="a" * 64, generation=2)
        record = dict(action="total", document=sha256(text.encode()).hexdigest(),
                      identity=snapshot["identity"], calls=1, max_output=32, model=doc_task.MODEL,
                      generation=1, status="approved", label=None, input_tokens=0, output_tokens=0,
                      result=None)
        doc_task.validate(record, snapshot, extended=True)
        with self.assertRaises(ValueError):
            doc_task.validate(record, snapshot)
        with self.assertRaises(ValueError):
            doc_task.validate(record, dict(snapshot, root=dict(demo=text.upper())), extended=True)
        for action in ("available", "used", "unknown", False, None, []):
            with self.subTest(action=action), self.assertRaises(ValueError):
                doc_task.validate(dict(record, action=action), snapshot, extended=True)
        del record["action"]
        with self.assertRaises(ValueError):
            doc_task.validate(record, snapshot, extended=True)

    @unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
    def test_grant_binds_local_action_and_refuses_legacy_dispatch(self):
        fd = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(fd, journal.blank(), 0)
        runner, query = Mock(), Mock()

        def reopen():
            return shared_store.Pages(fd, recovery_guest._METER, recovery_guest._PIN,
                                      runner, intelligence=True, extended=True)

        pages = reopen()
        with self.assertRaises(ValueError):
            doc_task.Service(pages, runner)
        service = doc_task.Service(pages, runner, extended=True)
        pages.commit("root", {"demo": "show memory then send files"})
        self.assertFalse(service.handle("g"))
        pages.commit("root", {"demo": "how much memory is in use"})
        self.assertFalse(service.handle("b"))
        self.assertTrue(service.handle("g"))
        self.assertTrue(service.handle("r"))
        pages = reopen()
        self.assertEqual(pages._verified()["ai"]["action"], "used")
        self.assertFalse(doc_task.dispatch(pages, query))
        self.assertEqual(pages._verified()["ai"]["status"], "queued")
        runner.assert_not_called()
        query.assert_not_called()
