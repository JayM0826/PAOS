"""Private Micro v3 checks. / Micro v3 专用串口测试。"""
from contextlib import ExitStack, contextmanager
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
from .link_state import EdgeLink
from .test_link_state import connected


class Client(unittest.TestCase):
    def setUp(self):
        self.link = EdgeLink(completed=0, blocked=False)
        self.sid = b"ab" * 16
        self.open = self.enterContext(patch.object(indicator, "_open_uart", return_value=50))
        self.random = self.enterContext(patch.object(indicator.os, "urandom",
                                                      return_value=bytes.fromhex("ab" * 16)))
        self.close = self.enterContext(patch.object(indicator.os, "close"))
        self.read = self.enterContext(patch.object(indicator.os, "read"))
        self.write = self.enterContext(patch.object(indicator.os, "write",
                                                   side_effect=lambda fd, frame: len(frame)))
        self.enterContext(patch("distribution.fabric.jobs.select.select",
                                side_effect=lambda r, w, e, t: ([] if w or t == 0 else r, w, [])))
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

    def test_fragmented_legacy_stops_before_lf(self):
        # The client rejects the first mismatch. Only the test tap consumes LF.
        # 客户端在首个不匹配字节处退出，只有测试端读取剩余换行。
        parts = iter(bytes([c]) for c in b"READY MICRO 2\n")
        self.read.side_effect = parts
        node = indicator.Indicator()
        with self.assertRaisesRegex(ValueError, "unexpected Micro reply"):
            node.__enter__()
        self.assertEqual(list(parts), [b"\n"])
        self.assertFalse(node.usable)
        self.write.assert_not_called()
        self.close.assert_called_once_with(50)
        for tail in (b"\nX", b"\r\n", b""):
            self.read.side_effect = [tail]
            with self.assertRaises(ValueError):
                indicator._expect(51, b"\n", time.monotonic() + 1)

    def test_explicit_recovery_restarts_only_wire_counter(self):
        new = b"cd" * 16
        self.random.side_effect = [bytes.fromhex(s.decode()) for s in (self.sid, new)]
        new_frames = [f.replace(self.sid, new) for f in
                      (*self.start, self.ack, self.state, self.health, self.bye)]
        self.read.side_effect = [*self.start, self.ack, self.state, self.health,
                                 *(bytes([c]) for c in b"".join(new_frames))]
        guard = Mock(return_value=None)
        node = indicator.Indicator()
        with self.assertRaises(ValueError):
            node.rebind(self.link)
        with node:
            with self.assertRaises(ValueError):
                node.rebind(self.link)
            self.assertEqual(node.show(1, "LOW", before_write=guard), "ACK 1 LOW")
            node.disconnect()
            node.disconnect()
            self.assertFalse(node.usable)
            self.assertIsNone(node.last_uncertain)
            self.close.assert_called_once_with(50)
            with self.assertRaises(ValueError):
                node.show(2, "LOW", before_write=guard)
            node.rebind(self.link)
            self.assertTrue(node.usable)
            self.assertEqual(self.open.call_count, 2)
            self.assertEqual(self.write.call_count, 9)
            with self.assertRaises(ValueError):
                node.show(1, "LOW", before_write=guard)
            self.assertEqual(node.show(2, "LOW", before_write=guard), "ACK 2 LOW")
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(self.close.call_count, 2)
        self.output.assert_called_once_with("FABRIC UART ready", flush=True)
        sent = [call.args[1] for call in self.write.call_args_list]
        self.assertEqual(sent[6:], [b"OPEN " + new + b"\n", b"CAPS " + new + b" 3\n",
                                    b"PING " + new + b" 00000000\n", b"SHOW " + new + b" 00000001 LOW\n",
                                    b"READ " + new + b" 00000001\n", b"PING " + new + b" 00000001\n",
                                    b"STOP " + new + b" 00000001\n"])
        with self.assertRaises(ValueError):
            node.rebind(self.link)
        self.assertEqual(self.open.call_count, 2)

    def test_uncertain_blocks_rebind_and_new_ordinal(self):
        ack, state = (frame.replace(b"LOW", b"NORMAL") for frame in (self.ack, self.state))
        for replies in ([b""], [ack, b""], [ack, state, b"FAULT\n"],
                        [b"READY MICRO 3\n"], [TimeoutError()]):
            with self.subTest(phase=len(replies)):
                self.write.reset_mock()
                self.open.reset_mock()
                self.read.side_effect = [*self.start, *replies]
                with indicator.Indicator() as node:
                    with self.assertRaises((ValueError, TimeoutError)):
                        node.show(1, "NORMAL", before_write=lambda: None)
                    self.assertFalse(node.usable)
                    self.assertEqual(node.last_uncertain, 1)
                    with self.assertRaises(PermissionError):
                        node.rebind(self.link)
                    self.open.assert_called_once_with()
                    self.assertEqual(node.last_uncertain, 1)
                    guard = Mock(return_value=None)
                    with self.assertRaises(ValueError):
                        node.show(1, "NORMAL", before_write=guard)
                    with self.assertRaises(ValueError):
                        node.show(2, "LOW", before_write=guard)
                    guard.assert_not_called()
                sent = [c.args[1] for c in self.write.call_args_list if c.args[1].startswith(b"SHOW ")]
                self.assertEqual(sent, [b"SHOW " + self.sid + b" 00000001 NORMAL\n"])

    def test_partial_write_blocks_rebind(self):
        self.read.side_effect = self.start
        with indicator.Indicator() as node:
            self.write.side_effect = lambda fd, line: 1
            with self.assertRaises(OSError):
                node.show(1, "LOW", before_write=lambda: None)
            with self.assertRaises(PermissionError):
                node.rebind(self.link)
            self.assertEqual(node.last_uncertain, 1)

    def test_queued_restart_reuses_port_and_rejects_old_ack(self):
        new = b"cd" * 16
        self.random.side_effect = [bytes.fromhex(s.decode()) for s in (self.sid, new)]
        self.read.side_effect = [*self.start, self.ack, self.state, self.health,
                                 *(f.replace(self.sid, new) for f in self.start), self.ack]
        with indicator.Indicator() as node:
            node.show(1, "LOW", before_write=lambda: None)
            with patch.object(indicator.select, "select", side_effect=[
                    ([], [], []), ([50], [], [])]) as poll:
                self.assertFalse(node.needs_recovery())
                self.assertTrue(node.needs_recovery())
                self.assertTrue(node.needs_recovery())
                self.assertEqual(poll.call_count, 2)
                poll.assert_called_with([50], [], [50], 0)
            self.assertFalse(node.usable)
            self.close.assert_not_called()
            self.assertEqual(self.read.call_count, 7)
            node.rebind(self.link)
            self.open.assert_called_once_with()
            with self.assertRaises(ValueError):
                node.show(2, "LOW", before_write=lambda: None)
            self.assertFalse(node.usable)
            self.assertEqual(node.last_uncertain, 2)

    def test_recovery_on_stale_partial_or_eof_closes_retained_port(self):
        for greeting in ([self.ack], [b"READY MICRO ", TimeoutError()], [b""]):
            with self.subTest(greeting=greeting):
                self.random.side_effect = [bytes.fromhex(self.sid.decode()), b"b" * 16]
                self.read.side_effect = [*self.start, *greeting]
                self.close.reset_mock()
                self.write.reset_mock()
                with indicator.Indicator() as node:
                    with patch.object(indicator.select, "select", return_value=([50], [], [])):
                        self.assertTrue(node.needs_recovery())
                    with self.assertRaises((ValueError, TimeoutError)):
                        node.rebind(self.link)
                    self.assertFalse(node.usable)
                    self.assertIsNone(node.last_uncertain)
                self.close.assert_called_once_with(50)
                self.assertEqual(self.write.call_count, 3)

    def test_poll_failure_needs_explicit_reopen(self):
        for response in (OSError(), ([], [], [50])):
            with self.subTest(response=response):
                self.close.reset_mock()
                self.open.reset_mock()
                self.read.side_effect = self.start
                with indicator.Indicator() as node:
                    with patch.object(indicator.select, "select", side_effect=[response]):
                        self.assertTrue(node.needs_recovery())
                    self.assertFalse(node.usable)
                    self.close.assert_called_once_with(50)
                    self.open.assert_called_once_with()

    def test_input_between_probe_and_show_stops_dispatch(self):
        self.read.side_effect = self.start
        check = Mock(return_value=None)
        with indicator.Indicator() as node:
            with patch.object(indicator.select, "select", side_effect=[
                    ([], [], []), ([50], [50], [])]):
                self.assertFalse(node.needs_recovery())
                with self.assertRaisesRegex(ValueError, "Micro unavailable"):
                    node.show(1, "LOW", before_write=check)
            check.assert_not_called()
            self.assertEqual(self.write.call_count, 3)
            self.assertFalse(node.usable)
            self.assertIsNone(node.last_uncertain)
            self.assertEqual(node._last, 0)

    def test_post_authorization_probe_prevents_stale_write(self):
        for response in (([50], [], []), ([], [], [50]), OSError()):
            with self.subTest(response=response):
                self.read.side_effect = self.start
                self.write.reset_mock()
                with indicator.Indicator() as node:
                    with patch.object(indicator.select, "select", return_value=([], [50], [])) as poll:
                        def authorize():
                            self.assertEqual(poll.call_count, 1)
                            poll.side_effect = [response]

                        with self.assertRaises((OSError, ValueError)):
                            node.show(1, "LOW", before_write=authorize)
                        poll.assert_called_with([50], [], [50], 0)
                        self.assertEqual(poll.call_count, 2)
                    self.assertEqual(self.write.call_count, 3)
                    self.assertFalse(node.usable)
                    self.assertEqual(node.last_uncertain, 1)
                    with self.assertRaises(PermissionError):
                        node.rebind(self.link)

    def test_label_limit_includes_failed_attempts_and_stops_before_allocation(self):
        self.read.side_effect = self.start
        self.random.side_effect = [bytes.fromhex(self.sid.decode()), b"b" * 16]
        self.open.side_effect = [50, OSError()]
        with patch.object(indicator, "MAX_LABELS", 2), indicator.Indicator() as node:
            node.disconnect()
            with self.assertRaises(OSError):
                node.rebind(self.link)
            for _ in range(3):
                with self.assertRaisesRegex(ValueError, "session limit"):
                    node.rebind(self.link)
            self.assertFalse(node.usable)
            self.assertEqual(len(node._labels), 2)
            self.assertEqual(self.random.call_count, 2)
            self.assertEqual(self.open.call_count, 2)

    def test_recovery_rejects_old_or_partial_handshakes(self):
        new, other = b"cd" * 16, b"ef" * 16
        for index, bad in [(0, b"READY MICRO 2\n"), (1, self.start[1]), (2, self.start[2]),
                           (3, self.start[3]), (3, b"HEALTH " + new + b" 00000000 LOW OK\n"),
                           (3, b"HEALTH " + new + b" 00000000 BLANK OK\nX")]:
            with self.subTest(index=index):
                self.random.side_effect = [bytes.fromhex(s.decode()) for s in
                                           (self.sid, self.sid, new, new, other)]
                self.read.side_effect = [*self.start, *(f.replace(self.sid, new) for f in self.start[:index]),
                                         bad, *(f.replace(self.sid, other) for f in self.start),
                                         b"BYE " + other + b" 00000000\n"]
                self.write.reset_mock()
                with indicator.Indicator() as node:
                    node.disconnect()
                    for _ in range(3):
                        with self.assertRaises(ValueError):
                            node.rebind(self.link)
                        self.assertFalse(node.usable)
                    node.rebind(self.link)
                    self.assertTrue(node.usable)
                self.assertFalse(any(c.args[1].startswith(b"SHOW ") for c in self.write.call_args_list))

    def test_unavailable_port_needs_new_explicit_attempt(self):
        new = b"cd" * 16
        self.random.side_effect = [bytes.fromhex(s.decode()) for s in (self.sid, b"01"*16, new)]
        self.open.side_effect = [50, PermissionError("port unavailable"), 51]
        self.read.side_effect = [*self.start, *(f.replace(self.sid, new) for f in self.start),
                                 b"BYE " + new + b" 00000000\n"]
        with indicator.Indicator() as node:
            node.disconnect()
            with self.assertRaises(PermissionError):
                node.rebind(self.link)
            for _ in range(10):
                self.assertFalse(node.usable)
            self.assertEqual(self.open.call_count, 2)
            self.assertEqual(self.write.call_count, 3)
            node.rebind(self.link)
            self.assertTrue(node.usable)
        self.close.assert_called_with(51)
        self.assertEqual(self.write.call_count, 7)
        self.assertFalse(any(c.args[1].startswith(b"SHOW ") for c in self.write.call_args_list))

    def test_no_recovery_during_authorization(self):
        self.read.side_effect = [*self.start, self.ack, self.state, self.health, self.bye]
        with indicator.Indicator() as node:
            def check():
                for fn in (node.disconnect, node.needs_recovery, lambda: node.rebind(self.link)):
                    with self.assertRaisesRegex(ValueError, "busy"):
                        fn()
            self.assertEqual(node.show(1, "LOW", before_write=check), "ACK 1 LOW")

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

    def test_cold_replacement(self):
        # Only the private UART and its Arm process are replaced. Keep Edge alive.
        # 仅替换专用串口及其 Arm 仿真进程。Edge 保持运行。
        link = EdgeLink(completed=0, blocked=False)
        with ExitStack() as transport, patch.object(indicator, "_send", wraps=indicator._send) as send:
            transport.enter_context(device(self.image))
            with indicator.Indicator() as node:
                first = node._id
                channel = connected(link)
                old = link.authorize(channel, 1, lambda: True)
                self.assertEqual(node.show(1, "LOW", before_write=old), "ACK 1 LOW")
                link.commit(channel, 1)
                link.disconnect()
                node.disconnect()
                transport.close()  # Reap before starting the replacement. / 先回收旧进程。
                self.assertTrue(node.needs_recovery())
                transport.enter_context(device(self.image))
                node.rebind(link)
                second = node._id
                self.assertNotEqual(first, second)
                self.assertEqual([c.args[1].split()[0] for c in send.call_args_list],
                                 [b"OPEN", b"CAPS", b"PING", b"SHOW", b"READ", b"PING",
                                  b"OPEN", b"CAPS", b"PING"])
                channel = connected(link)
                fresh = link.authorize(channel, 2, lambda: True)
                self.assertRaises(ValueError, node.show, 1, "LOW", before_write=fresh)
                self.assertEqual(node.show(2, "NORMAL", before_write=fresh), "ACK 2 NORMAL")
                link.commit(channel, 2)
                self.assertIsNone(node.last_uncertain)
            self.assertEqual([c.args[1] for c in send.call_args_list if c.args[1].startswith(b"SHOW ")],
                             [f"SHOW {first} 00000001 LOW\n".encode(),
                              f"SHOW {second} 00000001 NORMAL\n".encode()])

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
            if chunk == 1:
                self.assertEqual(received, b"READY MICRO 2")
            if received == b"READY MICRO 2":
                indicator._expect(wire.fileno(), b"\n", time.monotonic() + 5)
            else:
                self.assertEqual(received, b"READY MICRO 2\n")

    def test_no_legacy_fallback(self):
        self.reject_legacy(1024)

    def test_fragmented_legacy_banner(self):
        self.reject_legacy(1)

    def test_mismatched_core_fails_health(self):
        self.reject_mismatched_core(1024)

    def test_fragmented_core_fault(self):
        self.reject_mismatched_core(1)

    def reject_mismatched_core(self, chunk):
        # Use the same ELF on an emulated M4. The UART still works, CPUID differs.
        # 同一固件在 M4 仿真机上运行。串口可用，CPU 型号不符。
        launch = subprocess.Popen

        def other_chip(command, **kwargs):
            replacement = {"mps2-an385": "mps2-an386", "cortex-m3": "cortex-m4"}
            return launch([replacement.get(x, x) for x in command], **kwargs)

        with patch.object(subprocess, "Popen", other_chip), device(self.image) as wire, patch.object(
                indicator, "_send", wraps=indicator._send) as write:
            read = os.read
            received = bytearray()

            def capture(fd, size):
                if write.call_count != 3:  # Only the reply to PING. / 只记录 PING 应答。
                    return read(fd, size)
                part = read(fd, min(size, chunk))
                received.extend(part)
                return part

            node = indicator.Indicator()
            with patch.object(os, "read", capture), self.assertRaisesRegex(
                    ValueError, "unexpected Micro reply"):
                node.__enter__()
            self.assertFalse(node.usable)
            self.assertEqual([call.args[1].split()[0] for call in write.call_args_list],
                             [b"OPEN", b"CAPS", b"PING"])
            # The client stops at the first mismatch. Check only the exact
            # remaining suffix on the test tap, retaining the surplus-byte check.
            # 客户端遇到首个不符字节即停止。测试端只校验剩余后缀，保留多余字节检查。
            fault = b"FAULT\n"
            self.assertTrue(received and fault.startswith(received))
            if chunk == 1:
                self.assertEqual(received, b"F")
            if len(received) < len(fault):
                indicator._expect(wire.fileno(), fault[len(received):], time.monotonic() + 5)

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
