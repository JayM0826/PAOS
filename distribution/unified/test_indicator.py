"""Private Micro v3 checks. / Micro v3 专用串口测试。"""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from ..resident.test_indicator import private_uart
from . import indicator


class Client(unittest.TestCase):
    def setUp(self):
        self.sid = b"ab" * 16
        self.enterContext(patch.object(indicator, "_open_uart", return_value=50))
        self.enterContext(patch.object(indicator.os, "urandom", return_value=bytes.fromhex("ab" * 16)))
        self.close = self.enterContext(patch.object(indicator.os, "close"))
        self.read = self.enterContext(patch.object(indicator.os, "read"))
        self.write = self.enterContext(patch.object(indicator.os, "write",
                                                   side_effect=lambda fd, frame: len(frame)))
        self.enterContext(patch("distribution.fabric.jobs.select.select",
                                side_effect=lambda r, w, e, t: ([] if w else r, w, [])))
        self.output = self.enterContext(patch("builtins.print"))
        self.start = [b"READY MICRO 3\n", b"BOUND " + self.sid + b"\n",
                      b"CAPS " + self.sid + b" INDICATOR LOW NORMAL HEALTH\n",
                      b"HEALTH " + self.sid + b" 00000000 BLANK OK\n"]
        self.ack = b"ACK " + self.sid + b" 00000001 LOW\n"
        self.state = b"STATE " + self.sid + b" 00000001 LOW\n"
        self.health = b"HEALTH " + self.sid + b" 00000001 LOW OK\n"
        self.bye = b"BYE " + self.sid + b" 00000001\n"

    def test_legacy_or_ambiguous_negotiation(self):
        for index, bad in [(0, b"READY MICRO 2\n"), (0, b"READY MICRO\n"),
                           (1, self.start[1].replace(self.sid, b"cd" * 16)),
                           (2, self.start[2].replace(b" HEALTH", b"")),
                           (2, self.start[2].replace(b"LOW", b"HIGH")),
                           (2, self.start[2].replace(self.sid, b"00" * 16)),
                           (2, self.start[2] + b"!"),
                           (3, self.start[3].replace(b"BLANK", b"LOW")),
                           (3, self.start[3].replace(b"00 BLANK", b"01 BLANK")),
                           (3, b"FAULT\n"), (3, b"")]:
            with self.subTest(index=index, frame=bad):
                self.write.reset_mock()
                self.close.reset_mock()
                self.read.side_effect = [*self.start[:index], bad]
                node = indicator.Indicator()
                with self.assertRaises(ValueError):
                    node.__enter__()
                self.assertFalse(node.usable)
                self.assertEqual(self.write.call_count, index)
                self.close.assert_called_once_with(50)
                with self.assertRaises(ValueError):
                    node.__enter__()

    def test_guard_and_ordinal(self):
        self.read.side_effect = [*self.start, self.ack, self.state, self.health, self.bye]
        check = Mock(return_value=None)
        with indicator.Indicator() as node:
            for seq in (False, 0, 2, 1.0, 2**32):
                with self.assertRaises(ValueError):
                    node.show(seq, "LOW", before_write=check)
            check.assert_not_called()
            with self.assertRaises(PermissionError):
                node.show(1, "LOW", before_write=Mock(side_effect=PermissionError()))
            self.assertEqual(self.write.call_count, 3)
            self.assertTrue(node.usable)
            self.assertEqual(node.show(1, "LOW", before_write=check), "ACK 1 LOW")
            with self.assertRaises(ValueError):
                node.show(1, "LOW", before_write=check)
            check.assert_called_once_with()
        self.assertEqual([call.args[1].split()[0] for call in self.write.call_args_list],
                         [b"OPEN", b"CAPS", b"PING", b"SHOW", b"READ", b"PING", b"STOP"])
        self.output.assert_called_once_with("FABRIC UART ready", flush=True)
        self.assertFalse(node.usable)

    def test_ambiguous_display_never_retried(self):
        for replies in ([self.ack + b"? "], [self.ack.replace(b"01 LOW", b"02 LOW")],
                        [self.ack.replace(self.sid, b"00" * 16)], [self.ack[:-2] + b"\r\n"],
                        [self.ack, self.state.replace(b"LOW", b"NORMAL")],
                        [self.ack, self.state, self.health.replace(b"01 LOW", b"00 LOW")],
                        [self.ack, self.state, self.health.replace(b"LOW", b"NORMAL")],
                        [self.ack, self.state, self.health + b"X"],
                        [self.ack, self.state, b"FAULT\n"], [self.ack, self.state, b""]):
            self.write.reset_mock()
            self.read.side_effect = [*self.start, *replies]
            with indicator.Indicator() as node:
                with self.assertRaises(ValueError):
                    node.show(1, "LOW", before_write=lambda: None)
                self.assertFalse(node.usable)
                with self.assertRaises(ValueError):
                    node.show(1, "LOW", before_write=lambda: None)
            self.assertEqual(self.write.call_count, 3 + len(replies))

    def test_exhausted_counter(self):
        self.read.side_effect = self.start + [
            frame.replace(b"00000001", b"ffffffff")
            for frame in (self.ack, self.state, self.health, self.bye)]
        with indicator.Indicator() as node:
            node._last = 0xfffffffe
            self.assertEqual(node.show(0xffffffff, "LOW", before_write=lambda: None),
                             "ACK 4294967295 LOW")
            with self.assertRaises(ValueError):
                node.show(0x100000000, "LOW", before_write=lambda: None)


@contextmanager
def device(path):
    with private_uart(path) as wire, patch.object(
            indicator, "_open_uart", side_effect=lambda: os.dup(wire.fileno())), patch("builtins.print"):
        yield wire


@unittest.skipUnless(sys.platform == "linux" and all(shutil.which(name)
                     for name in ("qemu-system-arm", "clang", "ld.lld")), "requires Linux ARM tools")
class Firmware(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        for name in ("unified", "resident"):
            folder = root / name
            folder.mkdir()
            script = Path(__file__).resolve().parents[1] / name / "micro" / "build.sh"
            subprocess.run(["bash", str(script), str(folder)], check=True, timeout=30)
        cls.image = root / "unified" / "indicator.elf"
        cls.legacy = root / "resident" / "indicator.elf"

    def test_restarts(self):
        seen = set()
        for _ in range(21):
            with device(self.image), indicator.Indicator() as node:
                self.assertTrue(node.usable)
                self.assertNotIn(node._id, seen)
                seen.add(node._id)
                for n, level in enumerate(("LOW", "NORMAL"), 1):
                    self.assertEqual(node.show(n, level, before_write=lambda: None), f"ACK {n} {level}")
            self.assertFalse(node.usable)

    def reject_legacy(self, chunk):
        with device(self.legacy) as wire, patch.object(indicator, "_send") as write:
            read = os.read
            received = bytearray()

            def capture(fd, size):
                part = read(fd, min(size, chunk))
                received.extend(part)
                return part

            node = indicator.Indicator()
            with patch.object(os, "read", capture), self.assertRaisesRegex(
                    ValueError, "unexpected Micro reply"):
                node.__enter__()
            write.assert_not_called()
            self.assertFalse(node.usable)
            # A stream may split before LF. The client stops at the first
            # mismatch. Verify exactly the outstanding byte on the test tap.
            # 版本不符时客户端立即退出。若换行符分段到达，测试端仅核验该字节。
            if received == b"READY MICRO 2":
                indicator._expect(wire.fileno(), b"\n", time.monotonic() + 5)
            else:
                self.assertEqual(received, b"READY MICRO 2\n")

    def test_no_legacy_fallback(self):
        self.reject_legacy(1024)

    def test_fragmented_legacy_banner(self):
        self.reject_legacy(1)

    def test_mismatched_core_fails_health(self):
        # Use the same ELF on an emulated M4. The UART still works, CPUID differs.
        # 同一固件在 M4 仿真机上运行。串口可用，CPU 型号不符。
        launch = subprocess.Popen

        def other_chip(command, **kwargs):
            replacement = {"mps2-an385": "mps2-an386", "cortex-m3": "cortex-m4"}
            return launch([replacement.get(x, x) for x in command], **kwargs)

        with patch.object(subprocess, "Popen", other_chip), device(self.image), patch.object(
                indicator, "_send", wraps=indicator._send) as write:
            with self.assertRaises(ValueError):
                indicator.Indicator().__enter__()
            self.assertEqual([call.args[1].split()[0] for call in write.call_args_list],
                             [b"OPEN", b"CAPS", b"PING"])

    def test_no_bypass(self):
        sid = b"ab" * 16
        show = b"SHOW " + sid + b" 00000001 LOW"
        with private_uart(self.image) as wire:
            def expect(frame):
                indicator._expect(wire.fileno(), frame + b"\n", time.monotonic() + 5)

            def exchange(request, response=b"DENIED"):
                wire.sendall(request + b"\n")
                expect(response)

            expect(b"READY MICRO 3")
            exchange(show)
            exchange(b"OPEN " + sid, b"BOUND " + sid)
            exchange(show)
            exchange(b"CAPS " + sid + b" 2")
            exchange(b"CAPS " + sid + b" 3", b"CAPS " + sid + b" INDICATOR LOW NORMAL HEALTH")
            exchange(show)
            exchange(b"PING " + sid + b" 00000001")
            exchange(b"PING " + sid + b" 00000000", b"HEALTH " + sid + b" 00000000 BLANK OK")
            for bad in (b"x"*256 + show, show + b"\x00", show + b"\r", show.upper(),
                        show.replace(b"01", b"02"), b"PING " + sid + b" 00000000"):
                exchange(bad)
            exchange(show, b"ACK " + sid + b" 00000001 LOW")
            exchange(b"PING " + sid + b" 00000001")
            exchange(b"READ " + sid + b" 00000001", b"STATE " + sid + b" 00000001 LOW")
            exchange(b"STOP " + sid + b" 00000001")
            exchange(show.replace(b"01", b"02"))
            exchange(b"PING " + sid + b" 00000001", b"HEALTH " + sid + b" 00000001 LOW OK")
            exchange(show)
            exchange(b"STOP " + sid + b" 00000001", b"BYE " + sid + b" 00000001")
