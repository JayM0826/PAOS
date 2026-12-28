"""Local goal expansion and recovery. / 本地目标展开与恢复。"""
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from . import goal_planner as planner


class GoalPlanner(TestCase):
    def test_every_prefix_and_deviation(self):
        # Independent oracle, including interrupted plans and excess receipts.
        # 独立预期覆盖中途停止和额外回执。
        memory, inspect, protect = "memory.read", "file.inspect", "file.protect"
        for goal, steps in (
            ("audit", [memory, inspect]),
            ("guard", [inspect, protect]),
            ("survey", [memory, inspect, protect]),
        ):
            self.assertEqual(planner.compile_goal(goal, "doc1"), steps)
            for size in range(5):
                for history in product((memory, inspect, protect), repeat=size):
                    done = list(history)
                    with self.subTest(goal=goal, done=done):
                        if done == steps[:size]:
                            expected = steps[size] if size < len(steps) else None
                            self.assertEqual(planner.next_step(goal, "doc1", done), expected)
                        else:
                            with self.assertRaises(ValueError):
                                planner.next_step(goal, "doc1", done)
                        self.assertEqual(done, list(history))

    def test_invalid_inputs(self):
        for bad in (None, 0, False, [], {}, "", "audit ", "Guard", "file.protect"):
            with self.assertRaises(ValueError):
                planner.compile_goal(bad, "note")
        for bad in (None, 1, [], "", "a" * 13, "../note", "note\n", "A"):
            with self.assertRaises(ValueError):
                planner.next_step("guard", bad, [])
        for bad in (None, False, (), {}, "file.inspect", [None], [[]], ["owner"]):
            with self.assertRaises(ValueError):
                planner.next_step("guard", "note", bad)

    def test_fresh_plan(self):
        planner.compile_goal("guard", "a" * 12).clear()
        self.assertEqual(planner.next_step("guard", "a" * 12, []), "file.inspect")

    def test_missing_or_cyclic_dependency(self):
        for dependency in ("missing", "protected"):
            with patch.dict(planner._RULES, {"size_known": ("file.inspect", (dependency,))}):
                with self.assertRaises(ValueError):
                    planner.compile_goal("guard", "note")
