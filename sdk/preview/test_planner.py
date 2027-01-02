"""Closed planning contract / 封闭规划契约。"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import paos
    import planner
    import pinyin
finally:
    sys.path.pop(0)


def tools():
    return [dict(id=f"org.test.{cap.split('.')[0]}", tool="custom." + cap.split(".")[0],
                 cap=cap, pin=f"{i:064x}") for i, cap in enumerate(paos.CAPABILITIES, start=1)]


class Plans(unittest.TestCase):
    def test_native_vocabulary(self):
        for text in ("查看内存和进程", "请帮我查询一下可用内存", "统计进程数量", "进程以及内存"):
            keys = pinyin.encode(text)
            self.assertEqual(pinyin.decode(keys), text)
            self.assertEqual(pinyin.decode(keys.replace(" ", "")), text)
            self.assertTrue(planner.plan(tools(), text))
        for text in ("", "不要查询内存", "内存;删除", "内存\n", "内存" * 30):
            with self.assertRaises(ValueError):
                pinyin.encode(text)
        for keys in ("neicunx", "bu yao neicun", "neicun y", "he"*25):
            with self.assertRaises(ValueError):
                pinyin.decode(keys)

    def test_requests(self):
        rows = tools()
        for goal, order in [
            ("查看内存和进程数量", [1, 3]),
            ("检查文档，然后查看网卡和设备", [0, 4, 5]),
            ("Count processes and show memory", [3, 1]),
            ("查看进程数量和可用内存", [3, 1]),
            ("How much memory is available?", [1]),
            ("How many processes are running?", [3]),
            ("Please inspect the selected file, then check write events.", [2, 6]),
            ("读取单个文件、文档集合、系统资源、进程、网络状态、块设备、写入事件。", [2, 0, 1, 3, 4, 5, 6]),
        ]:
            with self.subTest(goal=goal):
                self.assertEqual(planner.plan(rows, goal), [rows[i] for i in order])

    def test_reject_partial(self):
        for goal in ("", " ", "不要查看内存", "delete file", "delete memory and show devices",
                     "read file, delete file", "read document and", "memory and memory",
                     "内存或进程", "memory\nprocess", "内存" * 257, [], None):
            with self.subTest(goal=goal), self.assertRaises(ValueError):
                planner.plan(tools(), goal)
        with self.assertRaises(ValueError):
            planner.plan(tools()[:2], "查看内存和进程")

    def test_no_fallback(self):
        for selected in (None, True, {}, [], ["process.read"], ["resources.read"] * 2,
                         ["files.write"], ["system.foo"], "resources.read", [[]]):
            with self.subTest(selected=selected), self.assertRaises(ValueError):
                planner.plan(tools()[:2], "show memory", lambda goal, caps: selected)

        def offline(*args):
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            planner.plan(tools(), "show memory", offline)

    def test_model_receives_only_goal_and_unambiguous_capabilities(self):
        rows = tools()
        rows = [rows[1], rows[3], rows[0], dict(rows[2], cap=rows[0]["cap"])]
        with self.assertRaises(ValueError):
            planner.plan(rows, "inspect documents")

        def choose(goal, caps):
            self.assertEqual(goal, "How much memory is available?")
            self.assertEqual(caps, ("process.read", "resources.read"))
            return ["resources.read"]

        result = planner.plan(rows, "How much memory is available?", choose)
        self.assertEqual(result, rows[:1])
        self.assertIsNot(result[0], rows[0])

    def test_stale(self):
        rows = tools()

        def change(goal, caps):
            rows[1]["pin"] = "a" * 64
            return ["resources.read"]

        with self.assertRaises(ValueError):
            planner.plan(rows, "show memory", change)

    def test_invalid_catalog_before_selection(self):
        row, other = tools()[:2]
        for bad in ([], None, [row] * 257, [row, row], [row, None],
                    *([row, dict(other, **{key: value})] for key, value in [
                        ("cap", "files.write"), ("tool", "tool one"), ("pin", "abcdef"),
                        ("id", ".."), ("extra", "data"), ("id", row["id"]),
                        ("pin", row["pin"]), ("tool", row["tool"]), ("cap", [])])):
            with self.assertRaises(ValueError):
                planner.plan(bad, "inspect documents", lambda *args: self.fail("unexpected call"))


if __name__ == "__main__":
    unittest.main()
