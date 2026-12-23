"""Check the operator boundary and the actual Core. / 检查本机输入与实际核心。"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from . import guest, panel
from ..assistant import core


class GuestTests(unittest.TestCase):
    def test_samples(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "sample"
            good = b"MemTotal: 4096 kB\nMemAvailable: 1024 kB\n"
            path.write_bytes(good)
            self.assertEqual(guest.memory(path), (4, 1))
            for raw in (b"", good * 2, good.replace(b"1024", b"4097"),
                        good.replace(b"kB", b"MB"), good + b" " * 65536):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    guest.memory(path)

    def test_denials(self):
        for fault in ("check", "receipt", "claim"):
            def send(op, **kwargs):
                if op == "claim":
                    return dict(index=False if fault == "claim" else 0, service="memory")
                if op == "inspect":
                    return dict(state="DONE", result="mib.4.1", steps=[
                        dict(service="memory", index=False, result="mib.4.1")], next=1)
                if op == fault:
                    raise core.Denied()
                return {}

            api = Mock()
            api.call.side_effect = send
            session = guest.Session(api)
            with patch.object(guest, "memory", return_value=(4, 1)) as read:
                for _ in range(2):
                    with self.assertRaises(core.CoreError):
                        session.measure()
                self.assertEqual(read.call_count, int(fault == "receipt"))
            self.assertEqual(session.count, 0)
            self.assertEqual(sum(row.args[0] == "grant" for row in api.call.call_args_list), 1)

    @patch.object(guest, "event")
    @patch.object(guest, "memory", return_value=(4, 1))
    def test_keys(self, read, event):
        keys = Mock()
        keys.read.side_effect = [PermissionError(), "2", "1", "enter", "enter", "q"]
        session = Mock(count=0)
        session.measure.side_effect = core.CoreError()
        frames = []
        guest.console(session, frames.append, keys)
        session.measure.assert_called_once()
        keys.set_local.assert_not_called()
        self.assertEqual([s["status"] for s in frames],
                         ["ready", "denied", "ready", "ready", "error", "denied", "stopped"])

    @patch.object(guest, "event")
    @patch.object(guest, "memory", return_value=(4, 1))
    def test_missing_keyboard(self, read, event):
        keys = Mock()
        keys.read.side_effect = OSError()
        for device in (keys, None):
            session = Mock()
            frames = []
            with patch.object(guest.time, "sleep", side_effect=InterruptedError()), self.assertRaises(InterruptedError):
                guest.console(session, frames.append, device)
            session.measure.assert_not_called()
            self.assertIs(frames[-1]["keyboard"], False)

    def test_workspace_only_on_unified_image_and_volatile(self):
        with patch.object(guest, "Path") as path:
            path.return_value.is_file.return_value = False
            self.assertIsNone(guest._workspace())
            path.assert_called_once_with("/standalone-init")
            path.return_value.is_file.return_value = True
            desk = guest._workspace()
            for key in ("f8", "n", "a", "f6", "q", "f6"):
                desk.handle(key)
            self.assertEqual(desk.snapshot([])["documents"]["names"], ["a"])
            next_boot = guest._workspace()
            next_boot.handle("f8")
            self.assertEqual(next_boot.snapshot([])["documents"]["names"], [])

    @patch.object(guest, "event")
    @patch.object(guest, "memory", return_value=(4, 1))
    def test_workspace_owns_input_until_home_closes(self, read, emit):
        from ..unified.desk import Desk

        session, keys, ui = Mock(count=0), Mock(), Mock()
        keys.set_local = ui.focus
        keys.arm = ui.arm
        sequence = ["f2", "q", "enter", "2", "f3", "f4", "f5",
                    "f8", "n", *"demo", "f6", "q", "enter", "f6", "f9", "esc", "esc"]
        keys.read.side_effect = [*sequence, "2", "q"]
        guest.console(session, ui.paint, keys, desk=Desk())
        session.measure.assert_not_called()
        read.assert_called_once()
        frames = ui.paint.call_args_list
        self.assertEqual(frames[4].kwargs["desk"]["notes"]["text"], "q2")
        self.assertEqual(frames[16].kwargs["desk"]["documents"]["text"], "q")
        self.assertEqual(frames[17].kwargs["desk"]["documents"]["status"], "saved")
        for i, frame in enumerate(frames[:-1]):
            active = 0 < i < len(sequence)
            self.assertEqual("desk" in frame.kwargs, active)
            if active and frame.kwargs["desk"]["app"] != "notes":
                self.assertEqual(frame.kwargs["desk"]["notes"]["text"], "")
            self.assertEqual([c[0] for c in ui.mock_calls[3*i:3*i+3]], ["focus", "paint", "arm"])
            self.assertEqual(ui.focus.call_args_list[i], call(active))
        for i in (4, 5, 6, 7, 16, 17, 18, 19):
            frame = frames[i]
            pixels = panel.pixels(frame.args[0], 800, **frame.kwargs)
            self.assertEqual(len(pixels), 800 * 600 * 4)
        self.assertEqual(frames[-1].args[0]["status"], "stopped")
        expected = ["notes"]*4 + ["insights", "devices", "files"] + ["documents"]*10
        expected += ["apps", "home", "closed"]
        self.assertEqual(emit.call_args_list[1:], [call("DESK", app) for app in expected] + [call("PAGE", 2)])

    @patch.object(guest, "event")
    @patch.object(guest, "memory", return_value=(4, 1))
    def test_workspace_input_loss_cannot_sample_or_stop(self, read, emit):
        from ..unified.desk import Desk

        session, keys, show = Mock(), Mock(), Mock()
        keys.read.side_effect = ["f1", "enter", "q"]
        keys.set_local.side_effect = [None, OSError()]
        with patch.object(guest.time, "sleep", side_effect=InterruptedError()), self.assertRaises(InterruptedError):
            guest.console(session, show, keys, desk=Desk())
        session.measure.assert_not_called()
        keys.arm.assert_called_once()
        self.assertFalse(show.call_args.args[0]["keyboard"])
        self.assertEqual(emit.call_args, call("INPUT_DOWN"))

    @patch.dict(os.environ, PAOS_KEYBOARD="1")
    @patch.object(os, "geteuid", return_value=1101)
    @patch.object(panel, "Keyboard")
    @patch.object(panel, "show")
    @patch.object(guest, "memory", return_value=(4, 1))
    @patch.object(guest, "event")
    def test_poweroff_after_core_loss(self, emit, read, show, keys, uid):
        with patch.object(guest, "Client") as client:
            client.return_value.__enter__.return_value.call.return_value = {}
            client.return_value.__exit__.side_effect = core.CoreError()
            keys.return_value.read.side_effect = ["q"]
            guest.run()
            self.assertEqual(emit.call_args_list[-2:], [call("CORE_EXIT_ERROR"), call("STOP")])
            client.return_value.__enter__.side_effect = core.CoreError()
            with self.assertRaises(core.CoreError):
                guest.run()

    @unittest.skipUnless(os.getenv("PAOS_CORE_CLI"), "real Core required")
    def test_rust(self):
        with TemporaryDirectory() as d, patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]):
            with core.Client(Path(d).resolve() / "core.db", "1" * 64) as client:
                session = guest.Session(client)
                for number in (1, 2):
                    total, free = session.measure()
                    self.assertLessEqual(free, total)
                    self.assertEqual(session.count, number)
                    with self.assertRaises(core.Denied):
                        client.call("check", id=f"sample.{number}", index=0)
