"""Native seat boundaries / 原生桌面权限边界。"""
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock

if sys.platform == "linux":
    from .native import Seat, provision, display_result
    from .broker import Broker


@unittest.skipUnless(sys.platform == "linux", "Full guest")
class Workspace(unittest.TestCase):
    def test_result(self):
        self.assertEqual(display_result('process.json {"processes":66}')[0], "66 visible processes")
        self.assertEqual(display_result("unknown input")[0], "Unsupported report")
        lines = display_result("cpu=2 memory_mib=1030 storage_mib=231 delta_memory_mib=-3 delta_storage_mib=0")
        self.assertIn("1030 MiB", lines[0])
        self.assertIn("-3 / +0", lines[1])

    def test_old_pin_is_not_replaced(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "monitor.paos").write_bytes(b"new")
            service = Mock()
            old = dict(id="org.example.monitor", cap="resources.read", tool="resource.monitor", pin="0"*64)
            service.handle.return_value = [old]
            service.store.get.return_value = old
            with self.assertRaises(ValueError):
                provision(service, folder)
            service.handle.assert_called_once_with(["tools"])

    def test_owner_only(self):
        with TemporaryDirectory() as tmp:
            service = Mock()
            app = dict(id="org.example.monitor", version=1, cap="resources.read",
                       tool="resource.monitor", pin="a"*64)
            service.store.get.return_value = app
            service.broker = Broker(Path(tmp) / "data")
            seat = Seat(service, "ram")
            self.assertEqual(seat.key("r"), "DENIED")
            service.handle.assert_not_called()
            self.assertEqual(seat.key("g"), "GRANTED")
            service.handle.assert_called_once_with(["grant", app["id"], "owner", "-", "300"])
            self.assertEqual(seat.key("2"), "SELECTED")
            self.assertNotIn(seat.app, seat.expires)
            self.assertEqual(seat.key("1"), "SELECTED")
            self.assertEqual(seat.key("v"), "REVOKED")
            self.assertFalse(seat.expires)
            self.assertEqual(seat.key("q"), "EXIT")


    def test_no_partial_goal(self):
        seat = Seat(Mock(), "ram")
        seat.key("t")
        for key in "quit":
            self.assertEqual(seat.key(key), "EDIT")
        self.assertEqual(seat.key("esc"), "BACK")
        seat.key("t")
        for key in "memory".ljust(48):
            seat.key(key)
        self.assertEqual(seat.key("a"), "INVALID")
        self.assertEqual(seat.key("enter"), "INVALID")
        seat.key("backspace")
        self.assertEqual(seat.goal, "")
        seat.service.handle.assert_not_called()

    def test_plan_lifecycle(self):
        catalog = [
            dict(id="org.example.monitor", cap="resources.read", tool="resource.monitor", pin="a"*64),
            dict(id="org.example.process", cap="process.read", tool="probe.process", pin="b"*64),
        ]
        for scenario in ("cancel", "changed", "failed", "success"):
            with self.subTest(scenario=scenario):
                calls = []
                def handle(args):
                    if args == ["tools"]:
                        return catalog
                    calls.append(args)
                    if args[0] == "call":
                        if scenario == "failed" and args[1] == "probe.process":
                            raise ValueError("stopped")
                        return "process.json " + '{"processes":12}'
                service = Mock()
                service.handle.side_effect = handle
                seat = Seat(service, "ram")
                seat.key("g")
                prior = seat.expires.copy()
                calls.clear()
                seat.key("t")
                for key in "memory and processes":
                    seat.key(key)
                self.assertEqual(seat.key("enter"), "PLAN")
                self.assertEqual(calls, [])
                if scenario == "cancel":
                    seat.key("esc")
                    seat.key("y")
                    self.assertEqual(calls, [])
                    continue
                if scenario == "changed":
                    catalog[1]["pin"] = "c"*64
                    with self.assertRaises(ValueError):
                        seat.key("y")
                    self.assertEqual(calls, [])
                    continue
                if scenario == "failed":
                    with self.assertRaises(ValueError):
                        seat.key("y")
                else:
                    self.assertEqual(seat.key("y"), "RESULT")
                self.assertEqual(calls[2], ["revoke", "org.example.monitor", "ai"])
                self.assertEqual(calls[-1], ["revoke", "org.example.process", "owner"])
                self.assertEqual(seat.expires, prior)
                self.assertEqual(seat.key("y"), "IGNORED")
                self.assertEqual(len(calls), 7)
