"""Session note editing and snapshot checks. / 会话便签编辑与快照校验。"""
import unittest
from unittest.mock import Mock

from .notes import Notes, validate


class NoteTests(unittest.TestCase):
    def setUp(self):
        self.notes = Notes()

    def press(self, *keys):
        for key in keys:
            self.notes.handle(key)
            validate(self.notes.snapshot())

    def check(self, slot, text, cursor, counts):
        self.assertEqual(self.notes.snapshot(), dict(slot=slot, text=text, cursor=cursor, counts=counts))

    def test_edit_at_boundaries_and_in_middle(self):
        self.press("up", "backspace", "left", "right")
        self.check(1, "", 0, [0, 0, 0])
        self.press("A", "9", "right", "left", "space", "b")
        self.check(1, "A b9", 3, [4, 0, 0])
        self.press("backspace", "left", "left", "left", "backspace", "0")
        self.check(1, "0A 9", 1, [4, 0, 0])
        self.press("right", " ", "right", "right", "right")
        self.check(1, "0A  9", 5, [5, 0, 0])

    def test_independent_slots_cursors_and_snapshots(self):
        self.press("1", "a", "left", "down", "2", "down", "3", "down")
        self.check(3, "3", 1, [2, 1, 1])
        saved = self.notes.snapshot()
        self.press("up", "backspace", "up")
        self.check(1, "1a", 1, [2, 0, 1])
        self.assertEqual(saved["counts"], [2, 1, 1])
        saved["counts"][2] = 0
        self.press("b", "down", "down")
        self.check(3, "3", 1, [3, 0, 1])
        self.assertEqual(Notes().snapshot(), dict(slot=1, text="", cursor=0, counts=[0, 0, 0]))

    def test_each_slot_has_its_own_limit(self):
        for i, char in enumerate("abc", 1):
            self.press(*(char * 91), "space")
            counts = [90] * i + [0] * (3 - i)
            self.check(i, char * 90, 90, counts)
            self.press("left", "x")
            self.check(i, char * 90, 89, counts)
            self.press("backspace", "9")
            self.check(i, char * 88 + "9" + char, 89, counts)
            self.press("down")

    def test_ignore_unknown_keys(self):
        self.press("z", None, 1, True, [], {}, b"x", "", "ab", "f1", "esc", "enter",
                   "!", "é", "中", "１", "\x00", "\r", "\n", "\t", "\x1b", "\x7f")
        self.check(1, "z", 1, [1, 0, 0])

    def test_reject_malformed_snapshots(self):
        good = dict(slot=2, text="x", cursor=1, counts=[0, 1, 90])
        validate(good)
        for bad in (None, [], {}, dict(good, extra=False), {"slot": 1}):
            with self.assertRaises(ValueError):
                validate(bad)
        cases = {
            "slot": (0, 4, 2.0, "2", True, None),
            "cursor": (-1, 2, 1.0, "1", True, None),
            "text": (None, 1, b"x", [], "\x00", "\n", "\t", "\x7f", "!", "é", "１"),
            "counts": (None, (0, 1, 90), [0, 1], [0, 1, 0, 0], [0, 0, 0], [-1, 1, 0],
                       [0, 1, 91], [False, 1, 90], [0, 1.0, 90], [0, 1, "0"]),
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    validate({**good, field: value})
        with self.assertRaises(ValueError):
            validate(dict(good, text="x" * 91, counts=[0, 91, 0]))

    def test_invalid_load_quarantines_even_unfocused_slots(self):
        for loaded in (None, ["", "", ""], ("", ""), ("", "", "", ""),
                       ("private", "", "a" * 91), ("private", 1, ""), ("", "", "!")):
            with self.subTest(loaded=loaded):
                store = Mock()
                store.load.return_value = loaded
                self.check_quarantine(store)

    def test_load_failure_cannot_be_bypassed(self):
        store = Mock()
        store.load.side_effect = RuntimeError("private detail")
        self.check_quarantine(store)

    def check_quarantine(self, store):
        notes = Notes(store)
        for key in ("f7", "down", "x", "f6"):
            notes.handle(key)
            self.assertEqual(notes.storage, "error")
            self.assertEqual(notes.snapshot(), Notes().snapshot())
        store.load.assert_called_once_with()
        store.save.assert_not_called()
