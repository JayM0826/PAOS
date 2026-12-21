"""Edge/Micro lifecycle with in-memory ports. No device access.
Edge 与 Micro 的连接生命周期，使用内存端口，不访问设备。
"""
import unittest
from unittest.mock import patch

from . import indicator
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
                self.micro.recover()
            wire = number - 5
            ack = self.micro.show(wire, "LOW", before_write=self.authorize(number))
            self.assertEqual(ack, f"ACK {wire} LOW")
            self.link.commit(self.channel, number)
            self.link.disconnect(blocked=False)
        self.assertEqual(self.link.completed, 7)
        self.assertEqual(len(self.writes), 2)
        self.assertNotEqual(self.writes[0], self.writes[1])
        self.assertTrue(all(b"00000001 LOW" in line for line in self.writes))

    def test_authorized_disconnect_invalidated_before_rebind(self):
        check = self.authorize(6)
        self.link.disconnect(blocked=True)
        self.micro.disconnect()
        self.micro.recover()
        self.assertRaises(PermissionError, self.micro.show, 1, "LOW", before_write=check)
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

    def test_ack_loss_rebind_never_unlocks_gate(self):
        check = self.authorize(6)
        self.replies.side_effect = TimeoutError
        self.assertRaises(TimeoutError, self.micro.show, 1, "LOW", before_write=check)
        self.link.disconnect(blocked=True)
        self.assertEqual(self.micro.last_uncertain, 1)
        self.replies.side_effect = None
        self.micro.recover()
        self.assertRaises(ValueError, self.micro.show, 1, "LOW", before_write=check)
        self.assertRaises(PermissionError, self.micro.show, 2, "LOW", before_write=check)
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.link.state, State.BLOCKED)
        self.assertEqual(self.link.completed, 5)
