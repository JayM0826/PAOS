"""Resident runner protocol and resource tests / 常驻实验驱动协议与资源测试。"""
from contextlib import ExitStack
import io
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, call, patch

from . import run


USB = ('BdsDxe: starting Boot0001 "UEFI QEMU USB" from '
       'PciRoot(0x0)/Pci(0x3,0x0)/USB(0x1,0x0)')
DEVICE = {"desktop": "1111111111111111", "edge": "2222222222222222"}


@skipUnless(sys.platform == "linux", "Linux, memfd and AF_UNIX")
class ResidentTests(TestCase):
    def setUp(self):
        self.stack = self.enterContext(ExitStack())
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.root / "record"
        self.out.mkdir()
        for role in run.ROLES:
            (self.root / role).mkdir()
        self.press = self.enterContext(patch.object(run, "press"))
        self.launch = self.enterContext(patch.object(run.fabric, "launch"))

    def trial(self, mode="smoke", epoch=0, devices=None):
        t = run.Trial(self.stack, self.root, self.out, {"desktop": 97, "edge": 98},
                      mode, epoch, {} if devices is None else devices)
        t.control["desktop"] = Mock()
        t.micro_wire = Mock()
        t.screen = Mock()
        t.collect = Mock()
        self.launch.return_value.poll.return_value = None
        t.elf = 101
        for role, address in run.ROLES.items():
            t.react(role, USB)
            t.react(role, f"PAOS INIT {role} {address}")
        return t

    def ready(self, t):
        t.react("desktop", f"RESIDENT READY {t.epoch+1} {DEVICE['desktop']} 1 {t.epoch}")
        t.react("edge", f"RESIDENT EDGE {t.epoch+1} {DEVICE['edge']} 1 {t.epoch}")
        self.assertIsNone(t.pending)
        with patch.object(run.select, "select", return_value=([], [], [])):
            t.react("edge", "FABRIC UART ready")
        self.assertIsNone(t.pending)
        t.react("edge", "RESIDENT PEER READY")

    def stop(self, t, count):
        self.assertEqual(t.pending, "STOP")
        t.react("edge", f"RESIDENT PEER DONE {count}")
        for role in run.ROLES:
            t.react(role, "RESIDENT STOP")
            t.react(role, f"PAOS EXIT {role} 0")
            (self.out / (role + ".log")).write_bytes(f"PAOS EXIT {role} 0\r\n".encode())
            t.check_exit(role, 0, False)
        return t.observe()

    def test_approval_and_empty_output(self):
        for opts in (dict(approve=1), dict(approve=False), dict(approve=True, mode="unknown")):
            with self.assertRaises(RuntimeError):
                run.run(None, None, self.out, **opts)
        (self.out / "record").touch()
        with self.assertRaisesRegex(RuntimeError, "empty"):
            run.run(None, None, self.out, approve=True)
        self.launch.assert_not_called()

    def test_same_readonly_usb_separate_writable_volumes(self):
        t = self.trial()
        with patch.object(run.fabric, "Control"), patch.object(run.fabric, "OVMF", self.root):
            (self.root / "OVMF_VARS_4M.fd").write_bytes(b"vars")
            t.boot(99, 100)
        self.assertEqual(self.launch.call_count, 2)
        for call in self.launch.call_args_list:
            _, args, path, fds = call.args
            role = path.name
            self.assertEqual(args.count("-netdev"), 1)
            self.assertRegex(args[args.index("-netdev")+1], r"^socket,id=port,fd=[0-9]+$")
            self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/99", args)
            self.assertIn("usb-kbd,bus=xhci.0", args)
            self.assertIn(f"name=opt/paos/role,string={role}", args)
            self.assertIn("name=opt/paos/pins.json,file=pins.json", args)
            self.assertIn(f"if=none,id=state,format=raw,file=/proc/self/fd/{t.volumes[role]}", args)
            self.assertEqual(set(fds) & {97, 98}, {t.volumes[role]})
            self.assertEqual("virtio-serial-pci,id=microbus" in args, role == "edge")

    def test_smoke_actions(self):
        t = self.trial()
        self.ready(t)
        for marker in ("DENIED", "CONFIRM", "ALLOWED", "DONE 1 edge", "WORKER", "PANEL",
                       "DONE 2 desktop", *(f"PAGE {n}" for n in range(1, 9)),
                       "REVOKED", "DENIED", "ROTATED 2"):
            t.react("desktop", "RESIDENT " + marker)
        report = self.stop(t, 2)
        self.assertEqual(report["denied"], 2)
        self.assertEqual(report["generation"], 2)
        self.assertFalse(t.allowed)
        self.assertEqual([c.args[1] for c in self.press.call_args_list],
                         ["ret", "a", "y", "ret", "w", "p", "ret", *"12345678", "r", "ret", "t", "q"])

    def test_reconnect_requires_explicit_offline_error_and_next_sequence(self):
        t = self.trial("reconnect")
        t.control["edge"] = Mock()
        self.ready(t)
        with patch.object(run.time, "sleep"):
            for marker in ("CONFIRM", "ALLOWED", "DONE 1 edge"):
                t.react("desktop", "RESIDENT " + marker)
            with self.assertRaises(RuntimeError):
                t.react("desktop", "RESIDENT DONE 2 desktop")
            self.assertEqual(t.control["edge"].execute.call_count, 1)
            t.react("desktop", "RESIDENT ERROR")
            self.assertEqual(t.completed, 1)
            with self.assertRaises(RuntimeError):
                t.react("desktop", "RESIDENT DONE 3 desktop")
            t.react("desktop", "RESIDENT DONE 2 desktop")
        self.assertEqual(t.control["edge"].execute.call_args_list, [
            call("set_link", name="lan", up=False), call("set_link", name="lan", up=True)])
        self.assertEqual(self.stop(t, 2)["offline_errors"], 1)

    def test_ten_reboots_keep_identity_and_permission(self):
        devices = {}
        for epoch in range(11):
            t = self.trial("reboot", epoch, devices)
            self.ready(t)
            if not epoch:
                t.react("desktop", "RESIDENT CONFIRM")
                t.react("desktop", "RESIDENT ALLOWED")
            t.react("desktop", f"RESIDENT DONE {epoch+1} equal")
            self.assertEqual(self.stop(t, 1)["completed"], epoch+1)
        self.assertEqual(devices, DEVICE)
        self.assertEqual([c.args[1] for c in self.press.call_args_list],
                         ["a", "y"] + ["ret", "q"] * 11)

    def test_reboot_detects_reset_swap_or_counter_drift(self):
        for state in ("1 1111111111111111 1 1", "2 2222222222222222 1 1",
                      "2 1111111111111111 1 0", "2 1111111111111111 2 1"):
            with self.subTest(state=state), self.assertRaises(RuntimeError):
                self.trial("reboot", 1, DEVICE).react("desktop", "RESIDENT READY " + state)
        self.press.assert_not_called()

    def test_burst_cannot_substitute_for_elapsed_time(self):
        # Synthetic monotonic clock only, never evidence of an actual soak.
        # 仅验证计时逻辑，模拟时钟不能作为真实长测证据。
        for mode, advance in (("burst", False), ("soak", False), ("soak", True)):
            clock = [100.]
            with patch.object(run.time, "monotonic", side_effect=lambda: clock[0]), \
                    patch.object(run.time, "sleep", side_effect=lambda d: clock.__setitem__(
                        0, clock[0] + d if advance else clock[0])):
                t = self.trial(mode)
                self.ready(t)
                t.react("desktop", "RESIDENT CONFIRM")
                t.react("desktop", "RESIDENT ALLOWED")
                for n in range(1, 101):
                    t.react("desktop", f"RESIDENT DONE {n} edge")
                if mode == "soak" and not advance:
                    with self.assertRaisesRegex(RuntimeError, "insufficient soak"):
                        self.stop(t, 100)
                else:
                    report = self.stop(t, 100)
                    self.assertEqual(report["span_ms"], 1800000 if advance else 0)
                    self.assertEqual(len(report["completion_offsets_ms"]), 100)

    def test_out_of_order_and_early_exit(self):
        t = self.trial("burst")
        self.ready(t)
        for role, line in (("desktop", "RESIDENT ALLOWED"), ("edge", "RESIDENT PEER DONE 0"),
                           ("desktop", "RESIDENT FAIL"), ("desktop", "RESIDENT STOP"),
                           ("edge", "PAOS EXIT edge 0"), ("desktop", USB)):
            with self.subTest(role=role, line=line), self.assertRaises(RuntimeError):
                t.react(role, line)
        with self.assertRaises(RuntimeError):
            t.check_exit("desktop", 0, True)
        t.react("desktop", "RESIDENT CONFIRM")
        t.react("desktop", "RESIDENT ALLOWED")
        for event in ("DONE 0 edge", "DONE 2 edge", "DONE 1 server", "DENIED"):
            with self.assertRaises(RuntimeError):
                t.react("desktop", "RESIDENT " + event)
        self.assertEqual(t.completed, 0)

    def test_unterminated_event_after_exit(self):
        t = self.trial()
        t.stage["desktop"] = "exit"
        dest = self.out / "desktop.log"
        dest.write_bytes(b"PAOS EXIT desktop 0\r\nRESIDENT FAIL")
        with self.assertRaisesRegex(RuntimeError, "truncated"):
            t.check_exit("desktop", 0, True)
        with self.assertRaises(RuntimeError):
            t.react("desktop", " RESIDENT FAIL")
        t.react("desktop", "[  113.321213] reboot: Power down")
        dest.write_bytes(b"PAOS EXIT desktop 0\r\n[  113.321213] reboot: Power down\r\n")
        t.check_exit("desktop", 0, True)

    def test_manual_cancellation(self):
        with patch.object(run.sys, "stdin", io.StringIO("a\nn\nq\n")), \
                patch.object(run.select, "select", return_value=([1], [], [])), \
                patch.object(run.sys, "stderr", io.StringIO()):
            t = self.trial("manual")
            self.ready(t)
            t.react("desktop", "RESIDENT CONFIRM")
            t.react("desktop", "RESIDENT DENIED")
            self.assertEqual(self.stop(t, 0)["denied"], 1)
            self.assertFalse(t.allowed)
            self.assertEqual([c.args[1] for c in self.press.call_args_list], ["a", "n", "q"])

    def test_manual_confirmation_times_out_closed(self):
        t = self.trial("manual")
        t.pending = "CONFIRM"
        with patch.object(run.select, "select", return_value=([], [], [])) as wait, \
                patch.object(run.sys, "stderr", io.StringIO()):
            self.assertEqual(t.manual_key(), "n")
            self.assertEqual(wait.call_args.args[-1], 25)
            t.pending = "DENIED"
            with self.assertRaisesRegex(RuntimeError, "manual timeout"):
                t.manual_key()
            self.assertEqual(wait.call_args.args[-1], 120)

    def test_repeat_request_requires_no_second_confirmation(self):
        with patch.object(run.sys, "stdin", io.StringIO("a\ny\na\nq\n")), \
                patch.object(run.select, "select", return_value=([1], [], [])), \
                patch.object(run.sys, "stderr", io.StringIO()):
            t = self.trial("manual")
            self.ready(t)
            for marker in ("CONFIRM", "ALLOWED", "ALLOWED"):
                t.react("desktop", "RESIDENT " + marker)
            self.assertTrue(t.allowed)
            self.assertEqual(self.stop(t, 0)["denied"], 0)
            self.assertEqual([c.args[1] for c in self.press.call_args_list], ["a", "y", "a", "q"])

    def test_screen_rejects_truncated_capture(self):
        t = self.trial()
        (self.root / "desktop/screen.ppm").write_bytes(b"P6\n800 600\n255\nshort")
        with patch.object(run.time, "sleep"), self.assertRaises(RuntimeError):
            run.Trial.screen(t, "READY")
        self.assertEqual(os.listdir(self.out), [])
