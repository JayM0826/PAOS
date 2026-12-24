"""Each approved intent samples once. / 每种授权操作只采样一次。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from distribution.unified import async_task, journal, recovery_guest, shared_store
from distribution.inference.provider import Reply
from . import guest


class AsyncReading(unittest.TestCase):
    def test_unknown_projection_is_refused_before_admission(self):
        session = Mock()
        with self.assertRaises(guest.CoreError):
            guest._reading(session, "other")
        session.measure.assert_not_called()

    @unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
    def test_reopen_each_projection_and_deny_legacy_before_grant(self):
        for text, expected in (("show total memory", 1300), ("how much memory is free", 800),
                               ("show used memory", 500)):
            with self.subTest(text=text), TemporaryFile() as disk:
                fd = disk.fileno()
                os.pwrite(fd, journal.blank(), 0)
                session = Mock()
                session.measure.return_value = 1300, 800
                process = Mock()
                process.poll.return_value = Reply("system", 48, 1)

                def pages(extended=True):
                    return shared_store.Pages(fd, recovery_guest._METER, recovery_guest._PIN,
                                              Mock(), intelligence=True, extended=extended)

                def task():
                    return async_task.Service(pages(), lambda op: guest._reading(session, op), process)

                pages().commit("root", {"demo": text})
                with self.assertRaises(ValueError):
                    pages(False)
                with task() as service:
                    for key in "grpr":
                        self.assertTrue(service.handle(key))
                    self.assertEqual(service.snapshot()["result"], expected)
                with task() as restored:
                    self.assertFalse(restored.handle("r"))
                    self.assertEqual(restored.snapshot()["result"], expected)
                process.start.assert_called_once_with()
                session.measure.assert_called_once_with()
