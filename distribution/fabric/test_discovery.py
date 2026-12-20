"""No live ports. / 仅使用合成数据报，不打开端口。"""
from collections import deque
import errno
import socket
import unittest
from unittest.mock import Mock, call, patch

from distribution.fabric import discovery


DESKTOP = ("10.77.0.11", 47748)
SERVER = ("10.77.0.12", 47748)
EDGE = ("10.77.0.13", 47748)
GROUP = ("10.77.0.255", 47748)
CONTROL = b"PAOS/1 desktop control "
CLASSIFY = b"PAOS/1 server classify "
SAMPLE = b"PAOS/1 edge sample+display "


def seq(n):
    return n.to_bytes(4, "big")


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tx = Mock()
        self.rx = Mock()
        self.queue = deque()
        self.rx.recvfrom.side_effect = self.receive
        self.enterContext(patch.object(socket, "SO_BINDTODEVICE", 25, create=True))
        self.opened = self.enterContext(patch.object(socket, "socket", side_effect=[self.tx, self.rx]))
        self.enterContext(patch.object(discovery.select, "select",
                                      side_effect=lambda *_: (bool(self.queue), [], [])))
        self.clock = self.enterContext(patch.object(discovery.time, "monotonic", return_value=10.0))

    def receive(self, size):
        if not self.queue:
            raise BlockingIOError
        message, endpoint = self.queue.popleft()
        return message[:size], endpoint

    def start(self, role="desktop"):
        node = discovery.Discovery(role)
        self.addCleanup(node.close)
        return node

    def test_immutable_catalogue_and_unknown_role(self):
        self.assertEqual(discovery.SERVICES, {"desktop": "control", "server": "classify",
                                              "edge": "sample+display"})
        with self.assertRaises(TypeError):
            discovery.IPS["edge"] = "127.0.0.1"
        with self.assertRaises(TypeError):
            discovery.SERVICES["server"] = "control"
        for role in ("unknown", "Server", "server\0", None, []):
            with self.assertRaises(ValueError):
                self.start(role)
        self.opened.assert_not_called()

    def test_scoped_announcement_and_loss(self):
        node = self.start()
        self.tx.bind.assert_called_once_with(DESKTOP)
        self.rx.bind.assert_called_once_with(GROUP)
        for sock in (self.tx, self.rx):
            sock.setsockopt.assert_any_call(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"eth0\0")
            sock.setblocking.assert_called_once_with(False)
        self.tx.sendto.side_effect = [OSError(errno.ENETDOWN, "down"), None, None]
        for now in (10, 10.2, 10.5, 17):
            self.clock.return_value = now
            node.tick()
        self.assertEqual(self.tx.sendto.call_args_list,
                         [call(CONTROL + seq(i), GROUP) for i in (1, 2, 3)])

    def test_bind_failure_closes_both(self):
        self.rx.bind.side_effect = OSError(errno.EADDRNOTAVAIL, "missing broadcast")
        with self.assertRaises(OSError):
            self.start()
        self.tx.close.assert_called_once()
        self.rx.close.assert_called_once()

    def test_bad_timeout_and_unexpected_send_error(self):
        node = self.start()
        for timeout in (-1, 1.1, float("nan"), True, "1", None):
            with self.assertRaises(ValueError):
                node.tick(timeout)
        self.tx.sendto.assert_not_called()
        self.tx.sendto.side_effect = PermissionError
        with self.assertRaises(PermissionError):
            node.tick(0)

    def test_only_exact_remote_frames_from_known_sources(self):
        node = self.start()
        frame = CLASSIFY + seq(1)
        self.queue.extend([
            (frame, DESKTOP), (frame, EDGE), (frame, (SERVER[0], 47747)),
            (frame, ("10.77.0.99", 47748)), (CONTROL + seq(1), DESKTOP),
            (CLASSIFY + seq(0), SERVER), (b"PAOS/1 server control " + seq(1), SERVER),
            (frame[:-1], SERVER), (frame + b"\n", SERVER), (b"", SERVER),
            (frame.upper(), SERVER), (SAMPLE + seq(1) + bytes(8192), EDGE),
        ])
        node.tick()
        self.assertFalse(self.queue)
        self.assertEqual(node.peers(), set())
        self.queue.extend([(SAMPLE + seq(1), EDGE), (frame, SERVER)])
        node.tick()
        node.peers().clear()
        self.assertEqual(node.peers(), {"edge", "server"})
        node.close()
        self.assertEqual(node.peers(), set())

    def test_expiry_duplicate_reordering_and_rejoin(self):
        node = self.start("edge")
        self.queue.append((CLASSIFY + seq(5), SERVER))
        node.tick()
        self.clock.return_value = 13.99
        self.queue.extend([(CLASSIFY + seq(5), SERVER), (CLASSIFY + seq(4), SERVER),
                           (CONTROL + seq(1), DESKTOP)])
        node.tick()
        self.assertEqual(node.peers(), {"server", "desktop"})
        self.clock.return_value = 14.0
        self.assertEqual(node.peers(), {"desktop"})
        self.queue.append((CLASSIFY + seq(5), SERVER))
        node.tick()
        self.assertEqual(node.peers(), {"desktop"})
        self.queue.append((CLASSIFY + seq(6), SERVER))
        node.tick()
        self.assertEqual(node.peers(), {"server", "desktop"})

    def test_one_tick_has_bounded_work(self):
        node = self.start("server")
        self.queue.extend([(b"?", EDGE)] * 16 + [(SAMPLE + seq(1), EDGE)])
        node.tick()
        self.assertEqual(self.rx.recvfrom.call_count, 16)
        self.assertFalse(node.peers())
        node.tick()
        self.assertEqual(node.peers(), {"edge"})


if __name__ == "__main__":
    unittest.main()
