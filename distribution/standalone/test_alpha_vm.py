"""Local serial, sockets and mock-QEMU controls. / 仅测试本地管道、套接字和仿真替身。"""
from contextlib import ExitStack
import io
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from . import alpha_vm as vm
from .test_run import HANDOFF


RESULT = dict(action="system", state="DONE", storage="ready", prompt_tokens=48, completion_tokens=1)
HEAD = HANDOFF + b"PAOS INIT alpha 10.0.2.15\r\n"
END = b"\r\nPAOS EXIT alpha 0\r\n"


def serial(**changes):
    return HEAD + b"PAOS_ALPHA " + json.dumps(dict(RESULT, **changes), sort_keys=True).encode() + END


class Serial(unittest.TestCase):
    def test_exact_reply(self):
        self.assertEqual(vm.trace(serial()), RESULT)
        load = HANDOFF.replace(b"starting", b"loading")
        self.assertEqual(vm.trace(b"\x1b[2J" + load + serial(storage="low"))["storage"], "low")

    def test_denies_invalid_counts_and_unknown_lines(self):
        for raw in (serial(state="done"), serial(action="service"), serial(storage="unknown"),
                    serial(prompt_tokens=True), serial(prompt_tokens=1_000_001),
                    serial(completion_tokens=33), serial(completion_tokens=0), serial(private="hidden"),
                    serial().replace(b'{"action"', b'{"action":"system","action"'),
                    b"hidden\n" + serial(), serial()+b"hidden\n", serial().replace(b"USB", b"SATA"),
                    serial().replace(b"alpha 0", b"alpha 1"), HEAD + b"PAOS_ALPHA hidden" + END,
                    serial().replace(b"PAOS_ALPHA ", b"hidden\nPAOS_ALPHA "), serial()*2,
                    serial().replace(b"10.0.2.15", b"10.0.2.16"), b"x" * 8193):
            with self.assertRaises(vm.Failure) as failure:
                vm.trace(raw)
            self.assertNotIn("hidden", str(failure.exception))

    @unittest.skipUnless(sys.platform == "linux", "Linux pipe")
    def test_only_validated_result_crosses_pipe(self):
        for raw in (serial(), HEAD + b"PAOS_ALPHA_ERROR hidden\n"):
            read, write = os.pipe()
            with os.fdopen(write, "wb") as output:
                output.write(raw)
            with os.fdopen(read, "rb") as stream:
                guest = Mock()
                guest.process.stdout = stream
                guest.process.poll.return_value = None
                if raw == serial():
                    self.assertEqual(vm._wait(guest, time.monotonic()+1), RESULT)
                else:
                    with self.assertRaisesRegex(vm.Failure, "^alpha result unavailable$"):
                        vm._wait(guest, time.monotonic()+1)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Boot(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.tls, self.control = self.root / "tls", self.root / "control"
        for path in (self.tls, self.control):
            listener = self.enterContext(socket.socket(socket.AF_UNIX))
            listener.bind(str(path))
            listener.listen(1)

    def test_fixed_routes_read_only_usb(self):
        args = vm.command(8, self.root, self.tls, self.control)
        self.assertNotIn("-nic", args)
        self.assertEqual(args.count("-netdev"), 1)
        self.assertEqual(args[args.index("-netdev")+1],
                         f"user,id=n,restrict=on,guestfwd=tcp:10.0.2.100:443-unix:{self.tls},"
                         f"guestfwd=tcp:10.0.2.101:444-unix:{self.control}")
        self.assertIn("virtio-net-pci,netdev=n,mac=52:54:00:08:01:71", args)
        self.assertEqual(args[args.index("-serial")+1], "stdio")
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/8", args)
        self.assertEqual(args.count("-drive"), 3)
        self.assertFalse(any("usb-kbd" in arg or "hostfwd" in arg or "fw_cfg" in arg for arg in args))

    def test_no_alias_or_qemu_options(self):
        alias = self.root / "alias"
        alias.symlink_to(self.tls)
        path = self.root / "file"
        path.touch()
        for invalid in (self.control, alias, path, self.root / "socket,server=on", Path("tls")):
            with self.assertRaises(vm.Failure):
                vm.command(8, self.root, invalid, self.control)
        self.root.chmod(0o755)
        with self.assertRaises(vm.Failure):
            vm.command(8, self.root, self.tls, self.control)

    def test_report_and_no_retry(self):
        image = self.root / "test.img"
        image.write_bytes(b"set paos_mode=PAOS_UNIFIED\n"*2)
        evidence = self.root / "result"
        with image.open("rb") as stream, patch.object(vm.usb, "snapshot", return_value=stream.fileno()), \
                patch.object(vm.usb.disk, "verify_gpt"), patch.object(vm, "_launch") as launch:
            launch.return_value = RESULT, dict(rd_bytes=8192, wr_bytes=0)
            args = image, "a"*64, evidence, self.tls, self.control
            self.assertEqual(vm.run(*args), RESULT)
            with self.assertRaises(FileExistsError):
                vm.run(*args)
            launch.assert_called_once()
        report = json.loads((evidence / "alpha_vm.json").read_bytes())
        self.assertEqual(report["result"], RESULT)
        self.assertIs(report["guest_poweroff"], True)
        self.assertEqual(report["usb_write_bytes"], 0)
        self.assertNotIn(str(self.root), str(report))

    def test_shutdown_and_trailing_output_required(self):
        for powered_off, tail in ((False, b""), (True, b"hidden"), (True, b"")):
            proc = Mock(stdin=io.BytesIO(), stdout=io.BytesIO(tail))
            proc.wait.return_value = 0
            machine = Mock()
            machine._read.return_value = {"QMP": {}}
            machine.qmp.side_effect = [
                {}, {"status": "shutdown", "running": False},
                [{"device": "usb", "inserted": {"ro": True}}],
                [{"device": "usb", "stats": {"rd_bytes": 128, "wr_bytes": 0}}], None]
            machine.events = [{"event": "SHUTDOWN", "data": {
                "guest": powered_off, "reason": "guest-shutdown"}}]

            def start(*args, **kwargs):
                (kwargs["cwd"] / "qmp").touch()
                return proc

            with ExitStack() as stack:
                stack.enter_context(patch.object(vm.usb.boot, "VM", return_value=machine))
                stack.enter_context(patch.object(vm.usb.boot, "VARS", Mock(read_bytes=lambda: b"")))
                stack.enter_context(patch.object(vm.subprocess, "Popen", side_effect=start))
                stack.enter_context(patch.object(vm.socket, "socket"))
                stack.enter_context(patch.object(vm, "_wait", return_value=RESULT))
                args = stack, 9, self.root, self.tls, self.control
                if not powered_off or tail:
                    with self.assertRaises(vm.Failure) as failure:
                        vm._launch(*args)
                    self.assertNotIn("hidden", str(failure.exception))
                else:
                    self.assertEqual(vm._launch(*args)[0], RESULT)
