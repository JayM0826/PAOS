"""Durable task queue and recovery on disposable media. / 临时虚拟盘上的任务日志与恢复。"""
from hashlib import sha256
import json
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from . import doc_task, journal, recovery_guest, shared_store, task_store


_RAW, _PIN = recovery_guest._METER, recovery_guest._PIN


def _approval(pages, text):
    remote = text == "show memory"
    return dict(identity=pages._current()["identity"], document=sha256(text.encode()).hexdigest(),
                action=doc_task.intent(text, events=True), generation=1, status="approved",
                calls=int(remote), model=doc_task.MODEL if remote else None,
                max_output=32 if remote else 0, input_tokens=0, output_tokens=0,
                label=None, result=None)


def _next(record, status, **changes):
    return dict(record, generation=record["generation"] + 1, status=status, **changes)


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class Tasks(unittest.TestCase):
    def pages(self, **options):
        return task_store.Pages(self.fd, _RAW, _PIN, self.runner, **options)

    def setUp(self):
        self.runner = Mock(return_value=200)
        self.fd = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(self.fd, journal.blank(), 0)

    def test_volume_identity_and_strict_profiles(self):
        self.assertTrue(task_store.is_home(self.fd))
        legacy = shared_store.Pages(self.fd, _RAW, _PIN, self.runner, intelligence=True,
                                    extended=True, events=True)
        legacy.commit("root", {"demo": "show memory"})
        self.assertFalse(task_store.is_home(self.fd))
        with self.assertRaises(ValueError):
            self.pages()

    def test_full_history_and_other_views(self):
        pages = self.pages()
        files = {"doc": "count files"}
        pages.commit("root", files)
        approved = _approval(pages, files["doc"])
        executing = _next(approved, "executing")
        done = _next(executing, "done", result=1)
        for i in range(1, task_store.MAX_TASKS + 1):
            self.assertEqual(pages.append("root", "doc", files["doc"], approved), i)
            pages.update(i, executing)
            pages.update(i, done)
        with self.assertRaises(ValueError):
            pages.append("root", "doc", files["doc"], approved)
        pages.commit("root", {"doc": "changed"})
        pages.commit("work", {"note": "saved"})
        self.assertTrue(pages.meter.handle("i"))
        self.assertTrue(task_store.is_home(self.fd))
        recovered = self.pages()._verified()
        self.assertEqual(recovered["meter"]["status"], "installed")
        self.assertEqual(recovered["root"]["doc"], "changed")
        self.assertEqual(recovered["work"]["note"], "saved")
        self.assertEqual(len(recovered["tasks"]), 128)
        for i, task in enumerate(recovered["tasks"], 1):
            self.assertEqual(task, dict(id=i, folder="root", name="doc", text="count files", record=done))

    def test_full_utf8_capacity_including_receipts(self):
        pages = self.pages()
        files = {str(n).zfill(12): "文" * 90 for n in range(8)}
        pages.commit("root", files)
        pages.commit("work", files)
        self.assertTrue(pages.meter.handle("i"))
        state = pages._verified()
        text = "请显示可用内存"
        record = dict(_approval(pages, text), status="done", generation=6,
                      model=doc_task.MODEL, calls=1, max_output=32, label="system",
                      input_tokens=4096, output_tokens=32, result=1536)
        state = dict(state, generation=2**64 - 1, tasks=[
            dict(id=i, name="z" * 12, folder="work", text=text, record=record)
            for i in range(1, task_store.MAX_TASKS + 1)])
        data = task_store.encode(state)
        self.assertEqual(task_store.decode(data, state["generation"]), state)
        # Reserve room even if all future supported phrases occupy 32 Chinese characters.
        # 即使所有受支持短语都扩展到 32 个汉字，仍保留回执空间。
        self.assertLess(len(data) + (32-len(text)) * 3 * task_store.MAX_TASKS, journal.MAX_BYTES)

    def test_binding_receipt_and_interleaving(self):
        pages = self.pages()
        text = "show memory"
        pages.commit("work", {"q": text})
        approved = _approval(pages, text)
        for folder, name, source, record in (
                ("root", "q", text, approved), ("work", "q", "count apps", approved),
                ("work", "q", text, dict(approved, document="0" * 64)),
                ("work", "q", text, _next(approved, "queued"))):
            with self.assertRaises(ValueError):
                pages.append(folder, name, source, record)
        pages.append("work", "q", text, approved)
        with self.assertRaises(ValueError):
            pages.append("work", "q", text, approved)
        approved["calls"] = 0
        with self.assertRaises(ValueError):
            pages.commit("work", {})
        pages.commit("work", {"q": text, "other": "changed"})
        self.assertTrue(task_store.locked(pages._verified(), "work", "q"))
        queued = _next(_approval(pages, text), "queued")
        for task_id in (0, 2, False, True, 1.0):
            with self.assertRaises(ValueError):
                pages.update(task_id, queued)
        pages.update(1, queued)
        uncertain = _next(queued, "uncertain")
        pages.update(1, uncertain)
        classified = _next(uncertain, "classified", label="system", input_tokens=64, output_tokens=1)
        with self.assertRaises(ValueError):
            self.pages().update(1, classified)
        pages.update(1, classified)
        with self.assertRaises(ValueError):
            pages.update(1, _next(classified, "executing", input_tokens=2))
        revoked = _next(classified, "revoked")
        pages.update(1, revoked)
        self.assertFalse(task_store.locked(pages._verified(), "work", "q"))
        pages.commit("work", {})
        with self.assertRaises(ValueError):
            pages.update(1, _next(revoked, "done", result=8))
        self.assertEqual(self.pages()._verified()["tasks"][0]["record"], revoked)

    def test_noncanonical_and_corrupt_history(self):
        pages = self.pages()
        text = "count apps"
        pages.commit("root", {"q": text})
        pages.append("root", "q", text, _approval(pages, text))
        generation, data = journal.read(self.fd)
        for invalid in (data + b" ", data.replace(b'"id":1', b'"id":true'),
                        data.replace(b'"id":1', b'"id":2'), data.replace(b'"id":1', b'"id":1,"id":1'),
                        data.replace(b'"profile":"home-v1"', b'"profile":"events-290"'),
                        data.replace(b'"count apps"', b'"count files"'), data[:-1],
                        b"[]" * journal.MAX_BYTES):
            with self.assertRaises(ValueError):
                task_store.decode(invalid, generation)
        failed = json.loads(data)
        failed["generation"] += 1
        failed["tasks"][0]["record"].pop()
        journal.commit(self.fd, generation, (json.dumps(failed, sort_keys=True,
                                                        separators=(",", ":")) + "\n").encode())
        with self.assertRaises(ValueError):
            self.pages()

    def test_stale_writer_and_publication_failure(self):
        def fail(stage):
            if stage == barrier:
                raise OSError("cut")

        active = self.pages()
        text = "count files"
        active.commit("root", {"q": text})
        stale = self.pages()
        approved = _approval(active, text)
        active.append("root", "q", text, approved)
        with self.assertRaises(ValueError):
            stale.append("root", "q", text, approved)
        executing = _next(approved, "executing")
        for barrier in ("prepared", "committed"):
            target = self.pages(hook=fail)
            with self.assertRaises(OSError):
                target.update(1, executing)
            with self.assertRaises(ValueError):
                target.load("root")
            restored = self.pages()
            actual = restored._verified()["tasks"][0]["record"]
            self.assertEqual(actual, executing if barrier == "committed" else approved)
        with self.assertRaises(ValueError):
            restored.update(1, _next(executing, "done", result=1))
        self.runner.assert_not_called()
