"""Synthetic Linux input reports only. / 仅构造 Linux 输入事件，不打开设备。"""
from collections import deque
from contextlib import redirect_stdout
from io import StringIO
import os
import stat
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, call, patch

from . import keyboard as kb


_QUERY = "compare device memory"
_SHOW = "show memory usage"
_CODES = dict(zip("acdeghimoprsuvwy \n",
                  (30, 46, 32, 18, 34, 35, 23, 50, 24, 25, 19, 31, 22, 47, 17, 21, 57, 28)))
_SYN = (0, 0, 0)
_SCAN = (4, 4, 0x70000)


def press(key):
    code = _CODES[key]
    return [_SCAN, (1, code, 1), _SYN, _SCAN, (1, code, 0), _SYN]


def typing(text):
    return [event for char in text for event in press(char)]


class Interaction(unittest.TestCase):
    def setUp(self):
        self.query = typing(_QUERY + "\n")
        self.answer = press("y")
        self.early = []
        self.stale = False
        self.busy = False
        self.buffer = deque()
        self.ns = 10_000_000_000
        self.enterContext(patch.object(kb, "_open_keyboard", return_value=17))
        self.io = self.enterContext(patch.object(kb, "os"))
        self.io.read.side_effect = self.read
        self.enterContext(patch.object(kb, "_now", side_effect=lambda: self.ns // 1000))
        self.enterContext(patch.object(kb.select, "select", side_effect=self.poll))
        self.enterContext(patch.object(kb, "_get", side_effect=self.state))
        self.frames = self.enterContext(patch.object(kb.panel, "show", side_effect=self.draw))
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.object(self.output, "flush", side_effect=self.marker))

    def state(self, fd, op, size):
        if self.busy and self.frames.call_args[0][0] == "CONFIRM" and op == 0x18:
            return b"\x01" + bytes(size - 1)
        return bytes(size)

    def marker(self):
        line = self.output.getvalue().splitlines()[-1]
        events = self.query if line == "ASSIST QUERY" else self.answer
        self.queue(events, self.stale and line.startswith("ASSIST CONFIRM"))

    def draw(self, phase, text=""):
        if phase == "CONFIRM":
            self.queue(self.early)

    def queue(self, events, stale=False):
        self.ns += 1_000_000
        sec, ns = divmod(self.ns, 1_000_000_000)
        for event in events:
            if isinstance(event, bytes):
                self.buffer.append(event)
            else:
                self.buffer.append(struct.pack("<qqHHi", sec - int(stale), ns // 1000, *event))

    def read(self, fd, size):
        self.assertEqual((fd, size), (17, 24))
        if not self.buffer:
            raise BlockingIOError
        return self.buffer.popleft()

    def poll(self, inputs, writes, errors, timeout):
        self.assertEqual(inputs, [17])
        self.assertTrue(0 <= timeout <= 46)
        return (inputs if self.buffer else [], [], [])

    def test_compare_and_show(self):
        for text, code in ((_QUERY, "compare"), (_SHOW, "show")):
            with self.subTest(query=code):
                self.query = typing(text + "\n")
                self.assertEqual(kb.confirm(), text)
                self.assertEqual(self.output.getvalue().splitlines()[-2:],
                                 ["ASSIST QUERY", "ASSIST CONFIRM " + code])
                self.assertEqual(self.frames.call_args_list[-2:],
                                 [call("QUERY"), call("CONFIRM", text)])
                self.io.close.assert_called_with(17)

    def test_bad_prefix_never_echoed(self):
        self.query = typing("severe\n")
        with self.assertRaises(PermissionError):
            kb.confirm()
        self.frames.assert_called_once_with("QUERY")
        self.assertEqual(self.output.getvalue(), "ASSIST QUERY\n")
        self.io.close.assert_called_once_with(17)

    def test_held_confirmation_is_rejected(self):
        self.busy = True
        with self.assertRaises(PermissionError):
            kb.confirm()
        self.assertEqual(self.output.getvalue(), "ASSIST QUERY\n")

    def test_queued_yes_does_not_confirm(self):
        self.query += press("y")
        self.early = press("y")
        self.answer = []
        with self.assertRaises(PermissionError):
            kb.confirm()
        self.assertFalse(self.buffer)

    def test_stale_timestamp_after_drain_does_not_confirm(self):
        self.stale = True
        with self.assertRaises(PermissionError):
            kb.confirm()

    def test_only_fresh_standalone_y(self):
        for answer in ([], press("g"), press("y") + press("\n"), [(1, 21, 2), _SYN],
                       [(1, 21, 1), _SYN], [(1, 21, 1), (1, 21, 2), _SYN],
                       [(1, 21, 1), (1, 22, 0), _SYN], [(1, 21, 0), _SYN],
                       [(1, 42, 1), (1, 21, 1), _SYN], [(0, 3, 0)], [_SCAN] * 16,
                       [b""], [bytes(23)]):
            with self.subTest(events=answer):
                self.buffer.clear()
                self.answer = answer
                with self.assertRaisesRegex(PermissionError, "^keyboard request denied$"):
                    kb.confirm()

    def test_query_deadline_cannot_be_extended_by_typing(self):
        counter = 0

        def slow(*args):
            nonlocal counter
            if args[-1]:
                self.ns += 1_000_000_000
                counter += 1
            return self.poll(*args)

        with patch.object(kb.select, "select", side_effect=slow), self.assertRaises(PermissionError):
            kb.confirm()
        self.assertLessEqual(counter, 46)
        self.assertEqual(self.output.getvalue(), "ASSIST QUERY\n")

    def test_caps_lock_and_continuous_backlog(self):
        with patch.object(kb, "_get", side_effect=[bytes(96), b"\x02" + bytes(7)]), \
                self.assertRaises(PermissionError):
            kb.confirm()
        self.queue([_SYN] * 128)
        with self.assertRaises(PermissionError):
            kb.confirm()
        self.assertEqual(self.output.getvalue(), "")

    def test_slow_typing_shows_only_valid_prefixes(self):
        # Each completed stroke is followed by a quiet interval. / 按键间隔足以逐帧更新。
        def spaced(inputs, writes, errors, timeout):
            return self.poll(inputs, writes, errors, timeout) if timeout else ([], [], [])

        with patch.object(kb.select, "select", side_effect=spaced):
            self.assertEqual(kb.confirm(), _QUERY)
        expected = [call("QUERY")]
        expected.extend(call("QUERY", _QUERY[:n]) for n in range(1, len(_QUERY) + 1))
        self.assertEqual(self.frames.call_args_list, expected + [call("CONFIRM", _QUERY)])


class Device(unittest.TestCase):
    def setUp(self):
        self.io = self.enterContext(patch.object(kb, "os", wraps=os))
        self.io.geteuid.return_value = 1101
        self.io.O_RDONLY = os.O_RDONLY
        self.io.O_NONBLOCK = os.O_NONBLOCK
        self.io.O_NOFOLLOW = os.O_NOFOLLOW
        self.io.O_CLOEXEC = os.O_CLOEXEC
        self.io.open.return_value = 17
        self.io.close = MagicMock()
        self.info = SimpleNamespace(st_uid=1101, st_mode=stat.S_IFCHR | 0o400, st_dev=1, st_ino=2)
        self.io.fstat.return_value = self.info
        self.entry = MagicMock()
        self.entry.name, self.entry.path = "event3", "/dev/input/event3"
        self.entry.stat.return_value = self.info
        self.scan = MagicMock()
        self.io.scandir.return_value = self.scan
        self.scan.__enter__.return_value = [self.entry]
        self.ioctl = self.enterContext(patch.object(kb.fcntl, "ioctl"))
        self.ioctl.side_effect = [struct.pack("<4H", 3, 0, 0, 0), b"\xff" * 96, 0, 0]

    def test_bound_to_one_nonblocking_usb_device(self):
        self.assertEqual(kb._open_keyboard(), 17)
        self.io.open.assert_called_once_with("/dev/input/event3", os.O_RDONLY | os.O_NONBLOCK |
                                             os.O_NOFOLLOW | os.O_CLOEXEC)
        self.assertEqual([c.args[1] for c in self.ioctl.call_args_list],
                         [0x80084502, 0x80604521, 0x40044590, 0x400445A0])

    def test_no_ambient_input_or_ambiguous_choice(self):
        for candidates in ([], [self.entry, self.entry]):
            self.scan.__enter__.return_value = candidates
            with self.assertRaises(PermissionError):
                kb._open_keyboard()
        self.scan.__enter__.return_value = [self.entry]
        self.info.st_mode = stat.S_IFREG | 0o400
        with self.assertRaises(PermissionError):
            kb._open_keyboard()
        self.io.open.assert_not_called()

    def test_non_usb_or_missing_keys_closes_device(self):
        for bus, bitmap in ((1, b"\xff" * 96), (3, bytes(96))):
            self.ioctl.side_effect = [struct.pack("<4H", bus, 0, 0, 0), bitmap]
            with self.assertRaises(PermissionError):
                kb._open_keyboard()
            self.io.close.assert_called_with(17)


if __name__ == "__main__":
    unittest.main()
