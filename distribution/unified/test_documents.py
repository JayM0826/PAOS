"""Document workflow and display boundary. / 文档操作和显示边界。"""
import unittest
from unittest.mock import Mock, call

from .documents import Documents, validate


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.store = Mock(spec=["load", "save", "rename", "remove"])
        self.store.load.return_value = {"z": "private", "a": "first"}
        self.docs = Documents(self.store)

    def press(self, *keys):
        for key in keys:
            self.docs.handle(key)
            validate(self.docs.snapshot())
        return self.docs.snapshot()

    def test_create_edit_save_and_reopen(self):
        self.assertEqual(self.press()["names"], ["a", "z"])
        self.assertEqual(self.press("n", *"demo", "enter")["mode"], "new")
        self.assertEqual(self.store.mock_calls, [call.load()])
        self.assertEqual(self.press("f6", *"paos"), dict(mode="edit", names=["a", "demo", "z"],
                         index=1, name="", text="paos", cursor=4, status="dirty"))
        self.assertEqual(self.store.mock_calls, [call.load(), call.save("demo", "")])
        self.assertEqual(self.press("f6"), dict(mode="list", names=["a", "demo", "z"],
                         index=1, name="", text="", cursor=0, status="saved"))
        self.store.save.assert_called_with("demo", "paos")
        self.assertEqual(self.press("o")["text"], "paos")
        self.assertNotIn("private", str(self.docs.snapshot()))

    def test_cursor_spaces_and_cancel(self):
        self.assertEqual(self.press("up", "o", "left", "backspace", "S", "space", "spc",
                                    "right", "right")["text"], "firS  t")
        state = self.docs.snapshot()
        self.docs.cancel()
        self.assertEqual(state, self.docs.snapshot())
        self.assertEqual(self.press("f7", "o")["text"], "first")
        self.assertEqual(self.press("x", "backspace")["status"], "ready")
        self.assertEqual(self.press(*(["left"] * 8), "backspace")["cursor"], 0)
        self.assertEqual(self.store.mock_calls, [call.load()])

    def test_rename_preserves_selected_text_and_sort_order(self):
        self.assertEqual(self.press("down", "down", "r", "z", "f6")["status"], "exists")
        self.assertEqual(self.press("backspace", "a", "f6")["status"], "exists")
        self.assertEqual(self.press("backspace", "0", "f6")["status"], "renamed")
        self.assertEqual(self.docs.snapshot()["names"], ["0", "a"])
        self.assertEqual(self.press("o")["text"], "private")
        self.assertEqual(self.store.mock_calls, [call.load(), call.rename("z", "0")])

    def test_delete_confirmation_cannot_survive_blur(self):
        self.assertEqual(self.press("d", "enter", "f6", "down")["mode"], "delete")
        self.docs.cancel()
        self.press("y", "d", "n", "y", "d", "f7", "y")
        self.assertEqual(self.store.mock_calls, [call.load()])
        self.assertEqual(self.press("down", "d", "y")["index"], 0)
        self.assertEqual(self.press("d", "y")["names"], [])
        self.assertEqual(self.press("r", "o", "d", "y", "up", "down")["mode"], "list")
        self.assertEqual(self.store.mock_calls, [call.load(), call.remove("z"), call.remove("a")])

    def test_name_bounds_and_collision(self):
        self.assertEqual(self.press("n", "A", " ", ".", "/", "!", "é", "１", "f6")["status"],
                         "invalid")
        self.assertEqual(self.press("a", "f6")["status"], "exists")
        self.assertEqual(self.press(*"0123456789xyz")["name"], "a0123456789x")
        self.press("f7", "r", "b", "f7")
        self.assertEqual(self.store.mock_calls, [call.load()])

    def test_capacity_and_text_limits(self):
        self.store.load.return_value = {str(i): "a" * 90 for i in range(8)}
        self.docs = Documents(self.store)
        self.assertEqual(self.press("n")["status"], "full")
        self.assertEqual(self.press("o", "left", "!", "x", "space", None, [], "ab", "é",
                                    "enter", "esc")["status"], "ready")
        self.assertEqual(self.press("backspace", "X")["text"], "a" * 88 + "Xa")
        self.press("f6")
        self.store.save.assert_called_once_with("0", "a" * 88 + "Xa")

    def test_preview_is_instance_local(self):
        self.docs = Documents(None)
        self.press("n", "a", "f6", "X", "f6", "r", "b", "f6")
        self.assertEqual(self.press("o")["text"], "X")
        self.assertEqual(Documents(None).snapshot()["names"], [])
        self.assertEqual(self.press("f7", "d", "y")["names"], [])

    def assert_quarantined(self):
        calls = self.store.mock_calls.copy()
        self.assertEqual(self.press("n", "a", "f6", "f7", "d", "y", "o", "f6"),
                         dict(mode="error", names=[], index=0, name="", text="", cursor=0,
                              status="error"))
        self.assertEqual(calls, self.store.mock_calls)

    def test_bad_load_hides_everything(self):
        for data in (None, [], {"a": 1}, {"a": "x" * 91}, {"a": "!"}, {"": ""},
                     {"Z": ""}, {"a" * 13: ""}, {str(i): "" for i in range(9)}):
            self.store.load.return_value = data
            self.docs = Documents(self.store)
            self.assert_quarantined()

    def test_store_errors_never_retry_or_expose_private_detail(self):
        for method, keys in (("load", ()), ("save", ("n", "x", "f6")), ("save", ("o", "f6")),
                             ("rename", ("r", "x", "f6")), ("remove", ("d", "y"))):
            with self.subTest(method=method):
                self.store.reset_mock(side_effect=True)
                operation = getattr(self.store, method)
                operation.side_effect = RuntimeError("private")
                self.docs = Documents(self.store)
                self.press(*keys)
                operation.assert_called_once()
                self.assert_quarantined()

    def test_reject_hidden_or_inconsistent_fields(self):
        base = self.docs.snapshot()
        validate(base)
        base["names"].append("zz")
        self.assertEqual(self.docs.snapshot()["names"], ["a", "z"])
        base = self.docs.snapshot()
        for change in (dict(extra=1), dict(index=True), dict(index=2), dict(cursor=True),
                       dict(mode=[]), dict(status="dirty"), dict(names=("a",)),
                       dict(names=["a", "a"]), dict(names=["z", "a"]), dict(names=[".."]),
                       dict(name="a"), dict(text="private"), dict(status="full"),
                       dict(mode="error", status="error"), dict(mode="edit", names=[]),
                       dict(mode="edit", text="\n"), dict(mode="edit", text="abc", cursor=4),
                       dict(mode="new", names=list("abcdefgh")), dict(mode="rename", status="exists"),
                       dict(mode="delete", text="private")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dict(base, **change))
