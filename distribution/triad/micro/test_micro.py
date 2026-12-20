"""Micro firmware builds and real isolated UART boots. / Micro 固件构建与独立串口仿真启动。"""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time
import unittest

from distribution.indicator.link import _boot, firmware

HERE = Path(__file__).resolve().parent


def build(out):
    return subprocess.run(["bash", HERE / "build.sh", out], capture_output=True, timeout=60)


@unittest.skipUnless(sys.platform == "linux", "requires Linux QEMU lab")
class Micro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.geteuid() == 0:
            raise RuntimeError("use an unprivileged lab account")
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name).resolve()
        cls.elf = cls.out / "micro.elf"
        result = build(cls.out)
        if result.returncode:
            raise RuntimeError(result.stderr.decode())
        cls.image = firmware(cls.elf)

    def test_rebuild_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp).resolve()
            output = copy / "micro.elf"
            output.symlink_to(self.elf)
            self.assertNotEqual(build(copy).returncode, 0)
            self.assertTrue(output.is_symlink())
            output.unlink()
            self.assertEqual(build(copy).returncode, 0)
            self.assertEqual(firmware(output), self.image)
            output.write_bytes(b"existing")
            self.assertNotEqual(build(copy).returncode, 0)
            self.assertEqual(output.read_bytes(), b"existing")
            self.assertEqual(list(copy.iterdir()), [output])

    @contextmanager
    def boot(self):
        with _boot(self.image) as proc:
            try:
                def exchange(request, expected):
                    if request:
                        self.assertEqual(proc.stdin.write(request), len(request))
                    deadline = time.monotonic() + 10
                    reply = bytearray()
                    while not reply.endswith(b"\n"):
                        self.assertLess(len(reply), 64)
                        remaining = deadline - time.monotonic()
                        self.assertGreater(remaining, 0)
                        self.assertTrue(select.select([proc.stdout], [], [], remaining)[0])
                        part = proc.stdout.read(1)
                        self.assertTrue(part)
                        reply.extend(part)
                    self.assertEqual(reply, expected + b"\n")

                exchange(b"", b"MICRO READY lux.read lamp.set")
                yield exchange
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_sample_order_conflict_replay_and_reset(self):
        for _ in range(2):
            with self.boot() as exchange:
                exchange(b"SET 1 ON\n", b"DENY")
                exchange(b"POLL 1\n", b"LUX 1 12")
                exchange(b"SET 2 ON\n", b"DENY")
                exchange(b"SET 1 ON\n", b"ACK 1 ON")
                exchange(b"SET 1 OFF\n", b"DENY")
                exchange(b"POLL 1\n", b"LUX 1 12")
                exchange(b"SET 1 ON\n", b"ACK 1 ON")

    def test_fail_closed_and_resynchronize(self):
        with self.boot() as exchange:
            for frame in (b"", b"poll 1", b"POLL 1\r", b"POLL 1\0", b"POLL 1 ", b"POLL 01",
                          b"POLL 2", b"\xff", b"X" * 200 + b"POLL 1", b"SET 1 ON"):
                exchange(frame + b"\n", b"DENY")
            exchange(b"POLL 1\n", b"LUX 1 12")
            for frame in (b"SET 1", b"SET 1 on", b"SET 1 ON\0", b" SET 1 ON",
                          b"SET 1 ON\r", b"SET 1 ON" + b"X" * 200, b"SET 1 ONSET 1 ON"):
                exchange(frame + b"\n", b"DENY")
            exchange(b"SET 1 ON\n", b"ACK 1 ON")


if __name__ == "__main__":
    unittest.main()
