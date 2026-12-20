"""Isolated runner checks. / 验证隔离仿真和失败路径。"""
from contextlib import ExitStack
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import Mock, call, patch

if __package__:
    from . import run
else:
    import run


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.temp = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()

    def test_isolated_ethernet_and_read_only_usb(self):
        macs = set()
        for role in run.ROLES:
            wires = [4, 5] if role == "desktop" else [4]
            args = run.command(role, 3, wires, 6, 7 if role == "edge" else None)
            nic, = [arg for arg in args if arg.startswith("virtio-net-pci,id=lan,")]
            macs.add(nic.split("mac=")[1])
            self.assertEqual(args.count("-serial"), 1)
            self.assertEqual(args[args.index("-serial") + 1], "stdio")
            for arg in ("virtio-serial-pci,id=microbus", "socket,id=channel,fd=7",
                        "virtserialport,bus=microbus.0,nr=1,chardev=channel,name=org.paos.micro"):
                self.assertEqual(args.count(arg), int(role == "edge"))
            self.assertEqual(args.count("-fw_cfg"), 5)
            self.assertIn("name=opt/paos/role,string=" + role, args)
            self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/3", args)
            self.assertNotIn("-kernel", args)
            self.assertIn("romfile=,", nic)
            self.assertEqual(args[args.index("-boot")+1], "strict=on")
            boot, = [arg for arg in args if "bootindex=" in arg]
            self.assertEqual(boot, "usb-storage,bus=xhci.0,drive=usb,removable=on,bootindex=1")
            backends = [args[i+1] for i, arg in enumerate(args) if arg == "-netdev"]
            self.assertEqual(len(backends), 5 if role == "desktop" else 1)
            for backend in backends:
                self.assertRegex(backend, r"^(hubport,id=\w+,hubid=0(,netdev=wire[01])?|"
                                          r"socket,id=\w+,fd=[45])$")
        self.assertEqual(len(macs), 3)

    def test_capture_waits_for_display_without_dispatch(self):
        lab = run.Lab(self.stack, self.temp, self.temp, False)
        (self.temp / "desktop").mkdir()
        lab.control["desktop"] = screen = Mock()
        def draw(action, filename):
            self.assertEqual(action, "screendump")
            (self.temp / "desktop" / filename).write_bytes(str(screen.execute.call_count).encode())
        screen.execute.side_effect = draw
        with patch.object(run.panel_check, "check_bytes",
                          side_effect=[run.panel_check.PendingFrame(), None]), patch.object(run.time, "sleep"):
            lab.react("desktop", "PANEL READY")
        self.assertEqual((self.temp / "ready.ppm").read_bytes(), b"2")
        self.assertEqual(lab.panel, ["ready.ppm"])
        self.assertEqual(screen.execute.call_count, 2)

    def test_reject_permanently_wrong_frame(self):
        lab = run.Lab(self.stack, self.temp, self.temp, False)
        (self.temp / "desktop").mkdir()
        (self.temp / "desktop/result.ppm").write_bytes(b"wrong")
        lab.control["desktop"] = screen = Mock()
        with patch.object(run.panel_check, "check_bytes", side_effect=run.panel_check.PendingFrame), \
                patch.object(run.time, "sleep"), patch.object(run.time, "monotonic", return_value=1):
            with self.assertRaisesRegex(RuntimeError, "settle"):
                lab.react("desktop", "PANEL NORMAL")
        self.assertEqual(screen.execute.call_count, 4)
        self.assertFalse((self.temp / "result.ppm").exists())
        self.assertEqual((self.temp / "rejected-result.ppm").read_bytes(), b"wrong")
        self.assertFalse(lab.panel)

    def test_wrong_wiring(self):
        for role, wires, micro in (("x", [4], None), ("desktop", [4], None),
                                   ("edge", [4], None), ("server", [4], 5)):
            with self.assertRaises(RuntimeError):
                run.command(role, 3, wires, 6, micro)

    def test_approval_precedes_enrollment(self):
        with patch.object(run.enroll, "provision") as provision:
            for flag in (False, 1, "yes"):
                with self.assertRaisesRegex(RuntimeError, "approve"):
                    run.run(None, None, None, approve=flag)
            provision.assert_not_called()

    def test_output_never_overwritten(self):
        item = self.temp / "desktop.log"
        item.write_bytes(b"old")
        with patch.object(run.sys, "platform", "linux"), \
                patch.object(run.os, "geteuid", return_value=1001, create=True):
            with self.assertRaises(RuntimeError):
                run.run(None, None, self.temp, approve=True)
        self.assertEqual(item.read_bytes(), b"old")

    @unittest.skipUnless(os.name == "posix", "Linux file descriptors")
    def test_pin_usb_file(self):
        image = self.temp / "disk"
        image.write_bytes(b"small")
        with self.assertRaises(RuntimeError):
            run.checked_usb(self.stack, image)
        with image.open("r+b") as out:
            out.truncate(192 * run.MIB)
        alias = self.temp / "alias"
        alias.symlink_to(image)
        with self.assertRaises(RuntimeError):
            run.checked_usb(self.stack, alias)
        fd = run.checked_usb(self.stack, image)
        self.assertEqual(os.read(fd, 5), b"small")
        with self.assertRaises(OSError):
            os.write(fd, b"changed")

    def test_link_control_requires_expected_guest_and_order(self):
        lab = run.Lab(self.stack, self.temp, self.temp, True)
        lab.control["server"] = control = Mock()
        lab.react("edge", "FABRIC READY desktop")
        lab.react("desktop", "FABRIC LOST server")
        lab.react("desktop", "FABRIC READY desktop!")
        control.execute.assert_not_called()
        for line in ("FABRIC READY desktop", "FABRIC READY desktop", "FABRIC LOST server"):
            lab.react("desktop", line)
        self.assertEqual(control.execute.call_args_list, [
            call("set_link", name="lan", up=False), call("set_link", name="lan", up=True)])
        self.assertFalse(lab.links)

    @unittest.skipUnless(os.name == "posix", "Unix socket pairs")
    def test_qmp_checks_id_and_refuses_error(self):
        for reply in (b'{"id":"wrong","return":{}}', b'{"id":"qmp_capabilities","error":{}}'):
            host, guest = run.pair(self.stack)
            self.assertEqual(host.family, socket.AF_UNIX)
            guest.sendall(b'{"QMP":{}}\n{"event":"RESUME"}\n' + reply + b"\n")
            with self.assertRaisesRegex(RuntimeError, "QMP request failed"):
                run.Control(self.stack, host)

    @unittest.skipUnless(os.name == "posix", "Unix socket pairs")
    def test_refuse_any_early_channel_input_without_consuming_it(self):
        for payload in (b"\0", b"\x1b[2J" + b"x" * 274, b"SHOW 1 LOW\n"):
            lab = run.Lab(self.stack, self.temp, self.temp, False)
            lab.micro_wire, edge = run.pair(self.stack)
            edge.sendall(payload)
            with patch.object(run, "launch") as start, self.assertRaisesRegex(RuntimeError, "input"):
                lab.react("edge", "FABRIC UART ready")
            start.assert_not_called()
            self.assertEqual(lab.micro_wire.recv(512), payload)

    @unittest.skipUnless(os.name == "posix", "Unix socket pairs")
    def test_refuse_closed_channel(self):
        lab = run.Lab(self.stack, self.temp, self.temp, False)
        lab.micro_wire, edge = run.pair(self.stack)
        edge.close()
        with patch.object(run, "launch") as start, self.assertRaisesRegex(RuntimeError, "EOF"):
            lab.react("edge", "FABRIC UART ready")
        start.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "Unix socket pairs")
    def test_one_micro_only_after_uart_setup(self):
        lab = run.Lab(self.stack, self.temp, self.temp, False)
        lab.micro_wire, _ = run.pair(self.stack)
        lab.elf = 61
        with patch.object(run, "launch") as start:
            lab.react("desktop", "FABRIC UART ready")
            start.assert_not_called()
            lab.react("edge", "FABRIC UART ready")
            cmd = start.call_args.args[1]
            self.assertIn("mps2-an385", cmd)
            self.assertEqual(cmd[cmd.index("-nic")+1], "none")
            self.assertIn("chardev:uart", cmd)
            with self.assertRaises(RuntimeError):
                lab.react("edge", "FABRIC UART ready")
            start.assert_called_once()

    @unittest.skipUnless(os.name == "posix", "Unix socket pairs")
    def test_retire_each_host_key_after_qmp_handshake(self):
        (self.temp / "OVMF_VARS_4M.fd").write_bytes(b"vars")
        lab = run.Lab(self.stack, self.temp, self.temp, False)
        for role in run.ROLES:
            (self.temp / role).mkdir()
            (self.temp / role / "peer.key").write_bytes(b"fixture")
        handshakes = []

        def control(*_):
            role = run.ROLES[len(handshakes)]
            self.assertTrue((self.temp / role / "peer.key").exists())
            for previous in handshakes:
                self.assertFalse((self.temp / previous / "peer.key").exists())
            handshakes.append(role)

        with patch.object(run, "OVMF", self.temp), patch.object(run, "launch"), \
                patch.object(run, "Control", side_effect=control):
            lab.boot(100, 101)
        self.assertEqual(handshakes, list(run.ROLES))
        self.assertFalse(list(self.temp.glob("*/peer.key")))

    @unittest.skipUnless(os.name == "posix", "Unix pipe polling")
    def test_log_limit_preserves_prior_records(self):
        lab = run.Lab(self.stack, self.temp, self.temp, False)
        reader = Mock()
        reader.read.side_effect = [b"kept\n", b"excess"]
        lab.guests["desktop"] = Mock(stdout=reader)
        with patch.object(run, "MIB", 6), \
                patch.object(run.select, "select", return_value=([reader], [], [])):
            with self.assertRaisesRegex(RuntimeError, "desktop log limit"):
                lab.observe()
        self.assertEqual((self.temp / "desktop.log").read_bytes(), b"kept\n")

    @unittest.skipUnless(os.name == "posix", "Unix pipe polling")
    def test_no_confirmation_from_early_exit_or_partial_marker(self):
        lab = run.Lab(self.stack, self.temp, self.temp, False)
        read_fd, write_fd = os.pipe()
        stream = self.stack.enter_context(os.fdopen(read_fd, "rb", buffering=0))
        with os.fdopen(write_fd, "wb") as writer:
            writer.write(b"FABRIC DONE edge")
        lab.guests["edge"] = Mock(stdout=stream)
        lab.guests["edge"].wait.return_value = 0
        with self.assertRaisesRegex(RuntimeError, "edge stopped"):
            lab.observe()
        self.assertEqual((self.temp / "edge.log").read_bytes(), b"FABRIC DONE edge")


if __name__ == "__main__":
    unittest.main()
