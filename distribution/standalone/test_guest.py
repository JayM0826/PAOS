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
