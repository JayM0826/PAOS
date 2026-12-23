"""Edge/Micro lifecycle with in-memory ports. No device access.
Edge 与 Micro 的连接生命周期，使用内存端口，不访问设备。
"""
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from ..resident.test_network import Book
from . import indicator, network
from .link_state import EdgeLink, State
from .test_link_state import connected


class LinkIndicator(unittest.TestCase):
    def setUp(self):
        self.link = EdgeLink(completed=5, blocked=False)
        self.writes = []
        port = self.enterContext(patch.object(indicator, "os"))
        port.urandom.side_effect = [b"a" * 16, b"b" * 16]
        self.enterContext(patch.object(indicator, "_open_uart", return_value=77))
        self.enterContext(patch.object(indicator, "print", create=True))
        self.replies = self.enterContext(patch.object(indicator, "_expect"))
        self.enterContext(patch.object(indicator.select, "select", return_value=([], [], [])))
        self.enterContext(patch.object(indicator, "_send", side_effect=self.send))
        self.micro = self.enterContext(indicator.Indicator())

    def send(self, fd, line, end, check=None):
        if line.startswith(b"SHOW "):
            self.assertIsNotNone(check)
            self.assertIsNone(check())
            self.writes.append(line)

    def authorize(self, number):
        self.channel = connected(self.link)
        return self.link.authorize(self.channel, number, lambda: True)

    def test_fresh_wire_session_preserves_ledger_and_edge_ordinals(self):
        for number in (6, 7):
            if number == 7:
                self.micro.disconnect()
                self.micro.rebind(self.link)
            wire = number - 5
            ack = self.micro.show(wire, "LOW", before_write=self.authorize(number))
            self.assertEqual(ack, f"ACK {wire} LOW")
            self.link.commit(self.channel, number)
            self.link.disconnect(blocked=False)
        self.assertEqual(self.link.completed, 7)
        self.assertEqual(len(self.writes), 2)
        self.assertNotEqual(self.writes[0], self.writes[1])
        self.assertTrue(all(b"00000001 LOW" in line for line in self.writes))

    def test_active_or_blocked_link_refuses_rebind(self):
        check = self.authorize(6)
        self.micro.disconnect()
        self.assertRaises(PermissionError, self.micro.rebind, self.link)
        self.link.disconnect(blocked=True)
        self.assertRaises(PermissionError, self.micro.rebind, self.link)
        self.assertRaises(PermissionError, check)
        self.assertFalse(self.micro.usable)
        self.assertEqual(self.writes, [])
        self.assertEqual(self.link.state, State.BLOCKED)

    def test_revocation_refuses_write_without_advancing_ordinal(self):
        check = self.authorize(6)
        self.link.revoke()
        self.assertRaises(PermissionError, self.micro.show, 1, "LOW", before_write=check)
        self.assertTrue(self.micro.usable)
        self.assertIsNone(self.micro.last_uncertain)
        self.assertEqual(self.writes, [])
        self.assertEqual(self.link.state, State.REVOKED)
        self.micro.disconnect()
        self.assertRaises(PermissionError, self.micro.rebind, self.link)

    def test_ack_loss_rebind_never_unlocks_gate(self):
        check = self.authorize(6)
        self.replies.side_effect = TimeoutError
        self.assertRaises(TimeoutError, self.micro.show, 1, "LOW", before_write=check)
        self.link.disconnect(blocked=True)
        self.assertEqual(self.micro.last_uncertain, 1)
        self.replies.side_effect = None
        self.assertRaises(PermissionError, self.micro.rebind, self.link)
        self.assertRaises(ValueError, self.micro.show, 1, "LOW", before_write=check)
        self.assertRaises(ValueError, self.micro.show, 2, "LOW", before_write=check)
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.link.state, State.BLOCKED)
        self.assertEqual(self.link.completed, 5)

    def test_retired_hook_cannot_cross_a_clean_rebind(self):
        old = self.authorize(6)
        self.micro.show(1, "LOW", before_write=old)
        self.link.commit(self.channel, 6)
        self.micro.disconnect()
        self.micro.rebind(self.link)
        fresh = self.authorize(7)
        self.assertRaises(PermissionError, self.micro.show, 2, "LOW", before_write=old)
        self.assertEqual(self.micro.show(2, "LOW", before_write=fresh), "ACK 2 LOW")
        self.assertEqual(len(self.writes), 2)


class EdgeRecovery(unittest.TestCase):
    """Run the listener and UART protocol against simulated I/O.
    通过模拟输入输出执行监听和串口协议。
    """
    def setUp(self):
        self.device = SimpleNamespace(allowed=True)
        self.book = Book(self.device, completed=5)
        self.listener = MagicMock()
        self.frames, self.writes = [], []
        self.pending = False
        self.first, self.second = "61" * 16, "62" * 16
        resident = network.resident
        self.enterContext(patch.object(network, "_Directory"))
        self.enterContext(patch.object(network, "print", create=True))
        endpoint = self.enterContext(patch.object(resident, "endpoint"))
        endpoint.return_value.__enter__.return_value = self.listener
        self.enterContext(patch.object(resident, "_admit"))
        self.enterContext(patch.object(resident, "_tune"))
        trust = self.enterContext(patch.object(resident, "Trust")).return_value
        trust.allowed.return_value = True
        trust.server.side_effect = lambda raw, role: raw.tls
        self.enterContext(patch.object(resident, "receive", side_effect=self.receive))
        self.sent = self.enterContext(patch.object(resident, "_send"))
        self.enterContext(patch.object(network.jobs, "sample", return_value="SAMPLE 1 10000 1000"))
        port = self.enterContext(patch.object(indicator, "os"))
        port.urandom.side_effect = [b"a" * 16, b"b" * 16]
        self.enterContext(patch.object(indicator, "_open_uart", return_value=77))
        self.enterContext(patch.object(indicator, "print", create=True))
        self.enterContext(patch.object(indicator.select, "select", side_effect=self.poll))
        serial = self.enterContext(patch.object(network.jobs, "os"))
        serial.read.side_effect = self.read
        serial.write.side_effect = self.write
        self.boot(self.first)
        self.micro = self.enterContext(indicator.Indicator())

    def poll(self, readers, writers, errors, timeout):
        if readers[0] is self.listener:
            return readers, [], []
        if readers[0] == 77:
            if timeout == 0:
                return readers if self.pending else [], [], []
            return [] if writers else readers, writers, []
        return [], [], []

    def boot(self, label):
        self.frames.extend(["READY MICRO 3", f"BOUND {label}",
                            f"CAPS {label} INDICATOR LOW NORMAL HEALTH",
                            f"HEALTH {label} 00000000 BLANK OK"])

    def read(self, fd, size):
        if self.pending:
            self.pending = False
            self.context.__exit__.assert_called_once()
            self.assertEqual((self.book.completed, self.book.blocked), (5, False))
        return (self.frames.pop(0) + "\n").encode()

    def write(self, fd, data):
        self.writes.append(data.decode().strip())
        return len(data)

    def receive(self, channel, timeout):
        request = next(channel.requests)
        if request == self.restart:
            self.restart = None
            self.pending = True
            self.boot(self.second)
            if request.startswith("OPEN "):
                self.frames.extend([f"ACK {self.second} 00000001 LOW", f"STATE {self.second} 00000001 LOW",
                                    f"HEALTH {self.second} 00000001 LOW OK", f"BYE {self.second} 00000001"])
            else:
                self.frames.append(f"BYE {self.second} 00000000")
        return request

    def serve(self, *requests, restart=None):
        self.restart = restart

        def channels():
            for commands in (*requests, ["STOP"]):
                raw = MagicMock()
                self.context = raw.tls
                channel = raw.tls.__enter__.return_value
                channel.pending.return_value = 0
                channel.fileno.return_value = 9
                channel.requests = iter(commands)
                yield raw, (network.resident.IPS["desktop"], 9999)
        self.listener.accept.side_effect = channels()
        network.serve(self.device, self.book, self.micro)

    def test_restart_discards_open_before_ready(self):
        self.serve(["OPEN 6"], ["OPEN 6", "COMPARE 6 10000 1000", "ACCEPT 6"], restart="OPEN 6")
        self.assertEqual([c.args[1] for c in self.sent.call_args_list],
                         ["READY 6", "RESULT 6 10000 1000 equal LOW", "COMMITTED 6 equal", "STOPPED"])
        self.assertEqual((self.book.completed, self.book.blocked), (6, False))
        self.assertEqual([f for f in self.writes if f.startswith("SHOW ")],
                         [f"SHOW {self.second} 00000001 LOW"])
        self.assertEqual(self.listener.accept.call_count, 3)

    def test_restart_after_compare_discards_intent(self):
        # Full already claimed. No new OPEN on the pending pair.
        # Full 已领取任务。未决卷对不再发出 OPEN。
        self.serve(["OPEN 6", "COMPARE 6 10000 1000"], restart="COMPARE 6 10000 1000")
        self.assertEqual([c.args[1] for c in self.sent.call_args_list], ["READY 6", "STOPPED"])
        self.assertEqual((self.book.completed, self.book.blocked), (5, False))
        self.assertEqual([f.split()[0] for f in self.writes], ["OPEN", "CAPS", "PING"] * 2)
        self.assertTrue(self.micro.usable)

    def test_lost_ack_blocks_both_rebind_and_fresh_open(self):
        self.frames.append("READY MICRO 3")
        self.serve(["OPEN 6", "COMPARE 6 10000 1000"], ["OPEN 6"], ["OPEN 7"])
        self.assertEqual([c.args[1] for c in self.sent.call_args_list], ["READY 6", "STOPPED"])
        self.assertEqual((self.book.completed, self.book.blocked), (5, True))
        self.assertEqual(self.micro.last_uncertain, 1)
        self.assertEqual([f.split()[0] for f in self.writes], ["OPEN", "CAPS", "PING", "SHOW"])

    def test_restart_during_authorization_prevents_show_and_preserves_block(self):
        show = self.micro.show

        def interrupted(seq, level, *, before_write):
            def check():
                before_write()
                self.pending = True
            return show(seq, level, before_write=check)

        with patch.object(self.micro, "show", interrupted):
            self.serve(["OPEN 6", "COMPARE 6 10000 1000"], ["OPEN 6"], ["OPEN 7"])
        self.assertEqual([c.args[1] for c in self.sent.call_args_list], ["READY 6", "STOPPED"])
        self.assertEqual((self.book.completed, self.book.blocked), (5, True))
        self.assertEqual(self.micro.last_uncertain, 1)
        self.assertEqual([f.split()[0] for f in self.writes], ["OPEN", "CAPS", "PING"])
