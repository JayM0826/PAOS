"""Host-only checks of the isolated relay. / 隔离转发器的宿主测试。"""
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import run


# Each fixture uses the peer's pipe, never the relay's expected strings.
# 独立测试进程经管道协作，不读取转发器内部的预期值。
PEER = r"""
import sys
role, mode = sys.argv[1:]
def read(frame):
    if sys.stdin.buffer.readline() != frame + b'\n':
        raise SystemExit(2)
if role == 'full':
    print('firmware')
    print('FULL READY')
    frame = input()
    if frame == 'START 2':
        print('DENY')
    elif frame == 'START':
        print('DELEGATE 1 30')
        read(b'ACCEPT 1')
        print('FULL OFFLINE')
        if mode == 'dirty':
            raise SystemExit(5)
        if mode == 'extra':
            print('DENY')
        if mode == 'reset':
            raise SystemExit(0)
    elif frame == 'RESUME':
        print('FETCH 1')
        read(b'RESULT 1 12 ON')
        print('FULL DONE 1 12 ON')
    print('[   1.0] reboot: Power down\r')
elif role == 'edge':
    print('EDGE READY')
    frame = input()
    if frame == 'FETCH 1':
        print('DENY')
    elif frame == 'DELEGATE 1 30':
        print('ACCEPT 1')
        print('POLL 1')
        read(b'LUX 1 12')
        print('SET 1 ON')
        read(b'ACK 1 ON')
        print('STORED 1')
        read(b'FETCH 1')
        print('RESULT 1 13 ON' if mode == 'changed' else 'RESULT 1 12 ON')
    input()
else:
    print('MICRO READY lux.read lamp.set')
    frame = input()
    if frame == 'SET 1 ON':
        print('DENY')
    elif frame == 'POLL 1':
        print('LUX 1 12\r' if mode == 'crlf' else 'LUX 1 12')
        read(b'SET 1 ON')
        print('ACK 1 ON')
    input()
"""


@unittest.skipUnless(sys.platform == "linux", "Linux UART pipes")
class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.report, self.procs = {}, []

    def tearDown(self):
        for proc in self.procs:
            self.assertIsNotNone(proc.poll())
            self.assertTrue(proc.stdin.closed and proc.stdout.closed)

    def exercise(self, mode):
        def launch(stack, role, images):
            proc = subprocess.Popen([sys.executable, "-I", "-u", "-c", PEER, role, mode],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, bufsize=0)
            self.procs.append(proc)
            return proc
        with patch.object(run, "launch", launch):
            run.exercise({}, self.report)

    def test_offline(self):
        self.exercise("ok")
        self.assertEqual(self.report["boots"], {"edge": 2, "micro": 2, "full": 3})
        self.assertEqual(self.report["result"], "FULL DONE 1 12 ON")
        self.assertIs(self.report["offline"], True)
        trace = self.report["trace"]
        self.assertEqual(trace.count("full exited 0"), 3)
        self.assertEqual(trace[trace.index("full> FULL OFFLINE") + 1:trace.index("micro< POLL 1")],
                         ["full exited 0", "edge> POLL 1"])
        self.assertLess(trace.index("edge> STORED 1"), trace.index("full< RESUME"))

    def test_failure_blocks_poll(self):
        for mode in ["dirty", "extra", "reset"]:
            with self.subTest(mode=mode), self.assertRaises(run.Failure):
                self.exercise(mode)
            self.assertNotIn("micro< POLL 1", self.report["trace"])

    def test_changed_frames_not_forwarded(self):
        for mode, blocked in [("crlf", "edge< LUX 1 12"), ("changed", "full< RESULT 1 12 ON")]:
            with self.subTest(mode=mode), self.assertRaises(run.Failure):
                self.exercise(mode)
            self.assertNotIn(blocked, self.report["trace"])

    def test_timeout_cleanup(self):
        with patch.object(run.select, "select", return_value=([], [], [])):
            with self.assertRaisesRegex(run.Failure, "timeout"):
                self.exercise("ok")

    def test_private_copy(self):
        with TemporaryDirectory() as root, ExitStack() as stack:
            path = Path(root) / "image"
            path.write_bytes(b"original")
            digest = hashlib.sha256(b"original").hexdigest()
            fd = run.snapshot(stack, path, 8, digest)
            path.write_bytes(b"modified")
            self.assertEqual(os.read(fd, 8), b"original")
            with self.assertRaises(run.Failure):
                run.snapshot(stack, path, 8, digest)
            link = Path(root) / "bad"
            link.symlink_to(path)
            with self.assertRaises(run.Failure):
                run.snapshot(stack, link, 8, digest)

    def test_ovmf_requires_matched_pair(self):
        with TemporaryDirectory() as root, patch.object(run, "OVMF", Path(root)):
            (run.OVMF / "OVMF_CODE_4M.fd").touch()
            (run.OVMF / "OVMF_VARS.fd").touch()
            with self.assertRaises(run.Failure):
                run.firmware_pair()
            (run.OVMF / "OVMF_CODE.fd").touch()
            self.assertEqual(run.firmware_pair()[0].name, "OVMF_CODE.fd")
            (run.OVMF / "OVMF_VARS_4M.fd").touch()
            self.assertEqual(run.firmware_pair()[0].name, "OVMF_CODE_4M.fd")

    def test_verified_set_required(self):
        with ExitStack() as stack, patch("distribution.triad.build.verify", side_effect=ValueError) as verify:
            with self.assertRaises(ValueError):
                run.inputs(stack, Path("/unused"), "0" * 64)
            verify.assert_called_once_with(Path("/unused"), profile="all", expected_sha256="0" * 64)


if __name__ == "__main__":
    unittest.main()
