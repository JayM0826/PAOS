"""Offline catalog checks. / 应用目录离线检查。"""
from unittest import TestCase

from . import catalog


class CatalogTests(TestCase):
    def setUp(self):
        self.apps = catalog.Catalog()

    def press(self, *keys):
        for key in keys:
            self.apps.handle(key)
            catalog.validate(self.apps.snapshot())
        return self.apps.snapshot()

    def test_only_builtin_descriptors(self):
        expected = ("notes", "insights", "devices", "files", "documents")
        self.assertEqual(catalog.APPS, expected)
        self.assertEqual(tuple(catalog.CAPABILITIES), expected)
        for app in expected:
            label = catalog.CAPABILITIES[app]
            self.assertTrue(0 < len(label) <= 20 and label.isascii() and label.isprintable())
            self.assertTrue(self.apps.enabled(app))
        with self.assertRaises(TypeError):
            catalog.CAPABILITIES["extra"] = "external"
        for app in ("Notes", "notes ", "../notes", "home", "", "catalog", None, [], {}, True):
            self.assertFalse(self.apps.enabled(app))

    def test_all_rows_and_session_reset(self):
        self.assertEqual(self.press("up"), dict(index=0, states=["enabled"]*5, confirm=False))
        for i, app in enumerate(catalog.APPS):
            with self.subTest(app=app):
                self.assertEqual(self.press("d", "i", "d")["states"][i], "disabled")
                self.assertFalse(self.apps.enabled(app))
                self.press("e")
                self.assertTrue(self.apps.enabled(app))
                self.assertTrue(self.press("x")["confirm"])
                self.assertEqual(self.press("y", "d", "e", "x")["states"][i], "absent")
                self.assertFalse(self.apps.enabled(app))
                self.assertTrue(catalog.Catalog().enabled(app))
                self.assertTrue(all(self.apps.enabled(a) for a in catalog.APPS if a != app))
                self.assertEqual(self.press("i", "i")["states"], ["enabled"]*5)
                self.press("down")
        self.assertEqual(self.press("down")["index"], 4)
        self.assertEqual(self.press("up")["index"], 3)

    def test_confirmation_cannot_move_or_survive_blur(self):
        initial = self.press("down", "d")
        pending = self.press("x")
        self.assertEqual(pending, dict(initial, confirm=True))
        for key in ("down", "up", "x", "i", "e", "d", "Y", "yes", "y\n", 1, None, ["y"]):
            self.assertEqual(self.press(key), pending)
        self.assertEqual(self.press("n", "y"), initial)
        self.press("x")
        self.apps.cancel()
        self.assertEqual(self.press("y"), initial)
        self.assertEqual(self.press("x", "y")["states"][1], "absent")

    def test_snapshot_is_detached(self):
        view = self.press("d")
        view["states"][0] = "enabled"
        view["index"] = 1
        view["confirm"] = True
        catalog.validate(view)
        self.assertEqual(self.press("y"), dict(index=0, states=["disabled"]+["enabled"]*4, confirm=False))
        self.assertFalse(self.apps.enabled("notes"))

    def test_reject_invalid_display_data(self):
        view = self.apps.snapshot()
        for bad in (None, [], {}, dict(view, extra=0), dict(view, index=True),
                    dict(view, index=-1), dict(view, index=5), dict(view, confirm=1),
                    dict(view, states=tuple(view["states"])), dict(view, states=["enabled"]*6),
                    dict(view, states=["enabled"]*4), dict(view, states=["absent"]*5, confirm=True),
                    dict(view, states=["unknown"]*5), dict(view, states=[{}]*5)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                catalog.validate(bad)

    def test_desk_blocks_both_entry_paths_and_retains_saved_notes(self):
        from unittest.mock import Mock

        from .desk import Desk

        store = Mock(spec=["load", "save"])
        store.load.return_value = ("first", "second", "")
        desk = Desk(store)
        for key in ("f2", "a", "f6", "f9", "x", "f1", "f9", "y"):
            desk.handle(key)
        self.assertTrue(desk.catalog.enabled("notes"))
        for key in ("x", "y", "f2", "f1", "1"):
            desk.handle(key)
        hidden = desk.snapshot(())
        self.assertEqual(hidden["app"], "apps")
        self.assertEqual(hidden["notes"]["text"], "")
        self.assertEqual(hidden["apps"]["states"][0], "absent")
        for key in ("i", "f2"):
            desk.handle(key)
        self.assertEqual(desk.snapshot(())["notes"]["text"], "firsta")
        store.load.assert_called_once_with()
        store.save.assert_called_once_with(1, "firsta")
