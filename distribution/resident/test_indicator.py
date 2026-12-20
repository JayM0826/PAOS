"""Resident Micro checks. Private QEMU uses a socket pair, never a host UART.
常驻 Micro 测试。QEMU 只连接专用套接字对，不访问宿主串口。
"""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from . import indicator


class Client(unittest.TestCase):
    def setUp(self):
        for name, target in [("open", "distribution.resident.indicator._open_uart"),
                             ("write", "distribution.fabric.jobs.os.write"),
                             ("read", "distribution.fabric.jobs.os.read"),
                             ("poll", "distribution.fabric.jobs.select.select"),
                             ("random", "distribution.resident.indicator.os.urandom"),
                             ("close", "distribution.resident.indicator.os.close"),
                             ("output", "builtins.print")]:
            patched = patch(target)
            setattr(self, name, patched.start())
            self.addCleanup(patched.stop)
        self.open.return_value = 50
        self.random.return_value = bytes.fromhex("ab" * 16)
        self.sid = b"ab" * 16
        self.write.side_effect = lambda fd, frame: len(frame)
        self.poll.side_effect = lambda reads, writes, errors, wait: (
            [] if writes else reads, writes, [])
        self.start = [b"READY MICRO 2\n", b"BOUND " + self.sid + b"\n"]
        self.ack = b"ACK " + self.sid + b" 00000001 LOW\n"
        self.state = b"STATE " + self.sid + b" 00000001 LOW\n"
        self.bye = b"BYE " + self.sid + b" 00000001\n"

    def test_denial_before_write_preserves_counter(self):
        self.read.side_effect = [*self.start, self.ack, self.state, self.bye]
        check = Mock(return_value=None)
        with indicator.Indicator() as node:
            for n, level in ((True, "LOW"), (1.0, "LOW"), (2, "LOW"), (1, "HIGH"), (1, "LOW\n")):
                with self.assertRaises(ValueError):
                    node.show(n, level, before_write=check)
            check.assert_not_called()
            for guard in (Mock(side_effect=PermissionError()), lambda: False):
                with self.assertRaises(PermissionError):
                    node.show(1, "LOW", before_write=guard)
            self.assertTrue(node.usable)
            self.assertEqual(self.write.call_count, 1)
            self.assertEqual(node.show(1, "LOW", before_write=check), "ACK 1 LOW")
            with self.assertRaises(ValueError):
                node.show(1, "LOW", before_write=check)
            check.assert_called_once_with()
        self.assertFalse(node.usable)
        with self.assertRaises(ValueError):
            node.__enter__()
        self.assertEqual(self.write.call_count, 4)
        self.output.assert_called_once_with("FABRIC UART ready", flush=True)

    def test_timeout_and_reentry(self):
        self.read.side_effect = self.start
        with indicator.Indicator() as node:
            def check():
                with self.assertRaisesRegex(ValueError, "busy"):
                    node.show(1, "LOW", before_write=lambda: None)
                self.poll.side_effect = lambda *args: ([], [], [])

            with self.assertRaises(TimeoutError):
                node.show(1, "NORMAL", before_write=check)
            self.assertEqual(self.write.call_count, 2)
            self.assertFalse(node.usable)

    def test_stale_bind_and_bye(self):
        self.read.side_effect = [self.start[0], self.start[1].replace(self.sid, b"cd" * 16)]
        with self.assertRaises(ValueError):
            indicator.Indicator().__enter__()
        self.read.side_effect = [*self.start, self.bye]
        with self.assertRaises(ValueError), indicator.Indicator() as node:
            self.assertTrue(node.usable)
        self.assertFalse(node.usable)
        self.assertEqual(self.close.call_count, 2)

    def test_uncertain_consumes_session(self):
        for responses in ([b""], [self.ack + b"?"],
                          [self.ack.replace(self.sid, b"ad" * 16)],
                          [self.ack, self.state.replace(b"LOW", b"NORMAL")],
                          [self.ack, self.state.replace(b"01", b"02")]):
            self.read.side_effect = [*self.start, *responses]
            self.write.reset_mock()
            with indicator.Indicator() as node:
                with self.assertRaises(ValueError):
                    node.show(1, "LOW", before_write=lambda: None)
                count = self.write.call_count
                self.assertFalse(node.usable)
                with self.assertRaises(ValueError):
                    node.show(1, "LOW", before_write=lambda: None)
            self.assertEqual(self.write.call_count, count)

    def test_partial_write_and_failed_bind(self):
        self.read.side_effect = [b"READY MICRO\n"]
        with self.assertRaises(ValueError):
            indicator.Indicator().__enter__()
        self.close.assert_called_once_with(50)
        self.read.side_effect = self.start
        with indicator.Indicator() as node:
            self.write.side_effect = None
            self.write.return_value = 1
            with self.assertRaises(OSError):
                node.show(1, "NORMAL", before_write=lambda: None)
            self.assertFalse(node.usable)
        self.assertEqual(self.close.call_count, 2)


@contextmanager
def private_uart(path):
    with TemporaryDirectory() as work:
        parent, child = socket.socketpair()
        with parent, child:
            fd = child.fileno()
            command = ["qemu-system-arm", "-no-user-config", "-nodefaults", "-no-reboot",
                       "-machine", "mps2-an385", "-cpu", "cortex-m3", "-accel", "tcg",
                       "-smp", "1", "-nic", "none", "-display", "none", "-monitor", "none",
                       "-chardev", f"socket,id=wire,fd={fd}", "-serial", "chardev:wire",
                       "-semihosting-config", "enable=off", "-kernel", str(path)]
            proc = subprocess.Popen(command, pass_fds=(fd,), cwd=work,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
            child.close()
            try:
                yield parent
                if proc.poll() is not None or select.select([parent], [], [], .05)[0]:
                    raise AssertionError("unexpected exit or extra UART output")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)
                        raise


@unittest.skipUnless(sys.platform == "linux" and all(shutil.which(name)
                     for name in ("qemu-system-arm", "clang", "ld.lld")), "requires Linux ARM tools")
class Firmware(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        folder = Path(temp.name).resolve()
        build = Path(__file__).resolve().parent / "micro" / "build.sh"
        subprocess.run(["bash", str(build), str(folder)], check=True, timeout=30)
        cls.image = folder / "indicator.elf"

    def test_independent_boot_and_soak(self):
        for count in (100, 1000):
            with private_uart(self.image) as wire, patch.object(
                    indicator, "_open_uart", side_effect=lambda: os.dup(wire.fileno())), patch(
                        "builtins.print") as output, indicator.Indicator() as node:
                check = Mock(return_value=None)
                for seq in range(1, count + 1):
                    level = "LOW" if seq % 2 else "NORMAL"
                    self.assertEqual(node.show(seq, level, before_write=check), f"ACK {seq} {level}")
                self.assertEqual(check.call_count, count)
                output.assert_called_once_with("FABRIC UART ready", flush=True)

    def test_replay_and_malformed(self):
        sid = b"ae" * 16
        other = b"ea" * 16
        show = b"SHOW " + sid + b" 00000001 LOW"
        another = b"SHOW " + sid + b" 00000002 NORMAL"
        with private_uart(self.image) as wire:
            def expect(frame):
                indicator._expect(wire.fileno(), frame + b"\n", time.monotonic() + 5)

            def exchange(request, response=b"DENIED"):
                wire.sendall(request + b"\n")
                expect(response)

            expect(b"READY MICRO 2")
            exchange(show)
            exchange(b"OPEN " + sid.upper())
            exchange(b"OPEN " + sid, b"BOUND " + sid)
            for request in (b"OPEN " + other, b"OPEN " + sid, b"SHOW 1 LOW", show + b"\r",
                            show + b"\0", b"X" * 256 + show, show.replace(sid, other),
                            another, show.replace(b"01", b"00"), b"STOP", b""):
                exchange(request)
            exchange(show, b"ACK " + sid + b" 00000001 LOW")
            exchange(another)
            exchange(b"STOP " + sid + b" 00000001")
            exchange(b"READ " + other + b" 00000001")
            exchange(b"READ " + sid + b" 00000001", b"STATE " + sid + b" 00000001 LOW")
            exchange(b"READ " + sid + b" 00000001")
            exchange(show)
            exchange(another, b"ACK " + sid + b" 00000002 NORMAL")
            exchange(b"READ " + sid + b" 00000002", b"STATE " + sid + b" 00000002 NORMAL")
            exchange(b"STOP " + sid + b" 00000001")
            exchange(b"STOP " + sid + b" 00000002", b"BYE " + sid + b" 00000002")
