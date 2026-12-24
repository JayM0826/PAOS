"""Bounded bilingual actions share authorization policy. / 双语动作共用授权策略。"""
import sys
import unittest
from unittest.mock import Mock

from . import doc_task, home_text, meter_guest, task_queue


class HomeLanguage(unittest.TestCase):
    def test_constrained_intent(self):
        for pinyin, text, english, action in (
            ("cha wenjian", "查文件", "count files", "files"),
            ("qing xianshi yingyong de shuliang", "请显示应用的数量", "count apps", "apps"),
            ("chuliqi you duoshao", "处理器有多少", "show cpu count", "cpus"),
            ("cha yiyong neicun", "查已用内存", "show used memory", "used"),
            ("cha neicun zongliang", "查内存总量", "show total memory", "total"),
            ("cha neicun", "查内存", "show memory", "available"),
        ):
            self.assertEqual(home_text.compose(pinyin), text)
            for phrase in (text, english, "please " + english):
                self.assertEqual(doc_task.intent(phrase, events=True), action)
            self.assertIsNone(doc_task.intent(text))

    def test_reject(self):
        for phrase in ("请", "显示", "查文件应用", "查文件查内存", "查内存并执行", "查处理",
                       "please please count files", "count files and apps", "count files ", "查文件\n"):
            self.assertIsNone(doc_task.intent(phrase, events=True))
        self.assertEqual(home_text.compose("cha unknown"), "cha unknown")
        self.assertRaises(ValueError, home_text.validate_text, "文" * 91)
        self.assertRaises(ValueError, home_text.validate_text, "查文件\0")

    @unittest.skipUnless(sys.platform == "linux", "Linux memfd")
    def test_default_offline(self):
        with meter_guest.open_shared(intelligence=True, volatile=True) as (files, meter):
            files.save("a", "查文件")
            files.folder("work").save("b", "查内存")
            runner = Mock(return_value=2)
            with task_queue.Service(files._pages, runner) as q:
                self.assertTrue(q.select("work", "b"))
                self.assertFalse(q.handle("g"))
                self.assertTrue(q.select("root", "a"))
                self.assertTrue(q.handle("g"))
                self.assertTrue(q.handle("r"))
                self.assertEqual(q.snapshot()["result"], 2)
                runner.assert_called_once_with("files")
        with meter_guest.open_shared(intelligence=True, volatile=True) as (other, meter):
            self.assertEqual(other.load(), {})
