"""Offline F9 routing and display validation. / 离线 F9 路由与显示校验。"""
import os
import unittest
from unittest.mock import Mock, patch

from . import panel
from ..unified import journal, meter_store, recovery_guest, workspace
from ..unified.desk import Desk


class MeterUI(unittest.TestCase):
    state = dict(page=1, total=1536, available=600, cpus=2, tasks=0,
                 core=True, keyboard=True, status="ready")

    def setUp(self):
        fd = os.memfd_create("meter-ui")
        self.addCleanup(os.close, fd)
        self.assertEqual(os.write(fd, journal.blank()), journal.SIZE)
        self.runner = Mock(return_value=0)
        store = meter_store.Store(fd, recovery_guest._METER, recovery_guest._PIN, self.runner)
        self.desk = Desk(meter=store)
        self.press(panel._DASHBOARD[67])

    def press(self, *keys):
        for key in keys:
            self.assertIs(self.desk.handle(key), True)
        return self.desk.snapshot([])

    def test_usb_lifecycle_and_frames(self):
        for code, status, generation, result, denied in (
                (None, "absent", 0, None, False), (19, "absent", 0, None, True),
                (23, "installed", 1, None, False), (34, "granted", 2, None, False),
                (19, "done", 4, 0, False), (19, "done", 4, 0, True),
                (47, "revoked", 5, 0, False), (45, "removed", 6, 0, False)):
            view = self.press() if code is None else self.press(panel._LOCAL[code])
            self.assertEqual(view["meter"], dict(status=status, generation=generation,
                                                 result=result, denied=denied))
            self.assertEqual(view["apps"], Desk().catalog.snapshot())
            for side in panel.SIDES:
                image = panel.pixels(self.state, side, desk=view)
                self.assertEqual(len(image), 3 * side * side)
        self.runner.assert_called_once()

    def test_focus_and_pending_uninstall(self):
        legacy = Desk()
        legacy.handle("f9")
        self.assertEqual(self.press(panel._LOCAL[50]), legacy.snapshot([]))
        for key in ("m", "f9"):
            self.assertTrue(self.press("x")["apps"]["confirm"])
            self.assertFalse(self.press(key)["apps"]["confirm"])
            self.assertEqual(self.press("y", "m"), legacy.snapshot([]))
        self.assertNotIn("meter", self.press("d", "f2"))
        self.assertEqual(self.press()["apps"]["states"][0], "disabled")
        self.assertNotIn("meter", self.press("esc", "i"))
        self.assertEqual(self.press("f9", "q", "enter", "invalid")["meter"]["status"], "absent")
        self.runner.assert_not_called()

    def test_display_distinguishes_zero_denial_and_uncertainty(self):
        self.runner.side_effect = OSError()
        view = self.press("i", "g", "r")
        self.assertEqual(view["meter"]["status"], "uncertain")
        with patch.object(workspace.Canvas, "text") as text:
            panel.pixels(self.state, 800, desk=view)
            self.assertIn("Outcome unknown. All actions blocked.", [c.args[2] for c in text.call_args_list])
        for value in (0, 1536):
            done = dict(view, meter=dict(status="done", generation=4, result=value, denied=True))
            with patch.object(workspace.Canvas, "text") as text:
                panel.pixels(self.state, 800, desk=done)
                labels = [c.args[2] for c in text.call_args_list]
                self.assertIn(f"{value} MiB", labels)
                self.assertIn("Action denied", labels)

    def test_shared_volume_requires_explicit_context(self):
        view = dict(self.press("i"), local_disk=True)
        state = dict(self.state, local_disk=True, shared=True)
        self.assertTrue(panel.pixels(state, 800, desk=view))
        for bad in (dict(self.state, shared=True), dict(state, shared=1),
                    dict(state, shared=False), dict(self.state, local_disk=True)):
            self.assertRaises(ValueError, panel.pixels, bad, 800, desk=view)
        self.assertRaises(ValueError, panel.pixels, state, 800, desk=self.press())

    def test_invalid_snapshots_never_reach_raster(self):
        view = self.press("i", "g", "r")
        meter = view["meter"]
        with patch.object(workspace, "render") as render:
            for changes in (dict(status="unknown"), dict(status=[]), dict(extra="hidden"),
                            dict(generation=True), dict(generation=5), dict(denied=0),
                            dict(result=None), dict(result=False), dict(result=-1),
                            dict(result=1537), dict(status="removed", generation=4)):
                bad = dict(view, meter=dict(meter, **changes))
                self.assertRaises(ValueError, panel.pixels, self.state, 800, desk=bad)
            for bad in (dict(view, meter=None), dict(view, meter={}), dict(view, app="home"),
                        dict(view, apps=dict(view["apps"], confirm=True))):
                self.assertRaises(ValueError, panel.pixels, self.state, 800, desk=bad)
            self.assertRaises(ValueError, panel.pixels, dict(self.state, local_disk=True), 800,
                              desk=dict(view, local_disk=True))
            render.assert_not_called()
