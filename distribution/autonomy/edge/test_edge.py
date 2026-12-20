"""Exercise the ARM guest logic with real signatures on private regular files.
以真实签名和私有普通文件测试 ARM 来宾。"""
import os
from pathlib import Path
import select
import shutil
import subprocess
from tempfile import TemporaryDirectory
import time
import unittest


ROOT = Path(__file__).resolve().parents[3]
LAB = ROOT / "distribution/autonomy"
READY = b"EDGE READY\n"
BLOCKED = b"EDGE BLOCKED\n"
RESUMED = b"EDGE RESUMED\nPOLL 1\n"
STORED = b"EDGE STORED\n"
LUX = b"LUX 1 12\n"
COMMAND = b"SET 1 ON\n"
ACK = b"ACK 1 ON\n"
SAVED = b"STORED 1\n"
DENY = b"DENY\n"

# Produce the four exact frames in memory only. / 四条签名帧只在内存中传递。
SIGN = r"""
#include <stdio.h>
#include "trust.h"
int main(void) {
    struct trust_ctx c;
    char frame[512];
    for (enum operation op = DELEGATE; op <= RESULT; op++) {
        int edge = op == ACCEPT || op == RESULT;
        if (trust_load(&c, edge ? "edge.key" : "full.key", edge) ||
            trust_sign(&c, op, frame) || puts(frame) < 0) return 1;
        trust_clear(&c);
    }
    return 0;
}
"""


def run(*args, directory=ROOT, data=b""):
    return subprocess.run(args, cwd=directory, capture_output=True, input=data,
                          check=True, timeout=45).stdout


def tamper(frame):
    return frame[:-2] + (b"1" if frame[-2:-1] == b"0" else b"0") + b"\n"


class EdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        base = Path(temp.name)
        cls.first = base / "first"
        cls.second = base / "second"
        cls.binary = base / "guest"
        prefix = Path(os.environ["PAOS_SODIUM"])
        flags = ["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                 "-I", prefix / "include", "-I", LAB / "trust"]
        libs = [LAB / "trust/trust.c", prefix / "lib/x86_64-linux-gnu/libsodium.a"]
        run(*flags, "-DEDGE_HOST_TEST", "-DJOURNAL_HOST", LAB / "edge/init.c",
            LAB / "journal/journal.c", *libs, "-o", cls.binary)
        script = base / "sign.c"
        script.write_text(SIGN, encoding="ascii")
        run(*flags, script, *libs, "-o", base / "sign")
        for path in (cls.first, cls.second):
            path.mkdir(0o700)
            run("bash", LAB / "trust/build.sh", path)
            run("bash", LAB / "journal/build.sh", path)
        frames = run(base / "sign", directory=cls.first).splitlines(keepends=True)
        cls.grant, cls.accept, cls.fetch, cls.result = frames
        cls.other = run(base / "sign", directory=cls.second).splitlines(keepends=True)[0]

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.disk = self.root / "state.raw"
        self.now = int(time.time())
        self.initial = READY + self.accept + b"POLL 1\n"
        for name in ("edge.key", "journal.key", "state.raw"):
            shutil.copy(self.first / name, self.root / name)

    def boot(self, requests, expect, cmdline=None):
        if cmdline is None:
            cmdline = f"quiet paos.epoch={self.now} rdinit=/init"
        out = run("sh", "-c", 'exec "$1" "$2" 3<>state.raw', "guest", self.binary,
                  cmdline, directory=self.root, data=requests)
        # Keep signed frames out of assertion output. / 断言中不输出签名帧。
        self.assertTrue(out == expect, "unexpected guest transcript")

    def test_resume_then_fetch_after_cold_restart(self):
        self.boot(self.grant, self.initial)
        self.boot(self.grant + LUX + ACK, RESUMED + DENY + COMMAND + SAVED)
        self.boot(self.grant + tamper(self.fetch) + self.fetch * 2,
                  STORED + DENY * 2 + self.result * 2)
        self.boot(self.fetch, STORED + self.result)

    def test_uncertain_action_stays_fenced(self):
        self.boot(self.grant + LUX, self.initial + COMMAND)
        before = self.disk.read_bytes()
        self.boot(ACK + self.fetch + self.grant, BLOCKED)
        self.boot(LUX, BLOCKED)
        self.assertTrue(self.disk.read_bytes() == before)

    def test_unsigned_foreign_or_malformed_grant(self):
        before = self.disk.read_bytes()
        for bad in (b"DELEGATE 1 30\n", self.other, self.fetch, tamper(self.grant),
                    b"\0" + self.grant, b" " * 513 + self.grant, b"\r\n", ACK):
            self.boot(bad, READY + DENY)
        self.boot(b"x" * 1024 + self.grant, READY + BLOCKED)
        self.boot(self.grant[:-1], READY)
        self.assertTrue(self.disk.read_bytes() == before)

    def test_no_wrong_reading_or_unsolicited_ack(self):
        self.boot(self.grant + ACK + b"LUX 1 29\nLUX 2 12\nLUX 1 012\n" + LUX +
                  b"ACK 2 ON\n" + self.fetch + ACK + ACK,
                  self.initial + DENY * 4 + COMMAND + DENY * 2 + SAVED + DENY)

    def test_invalid_clock_and_expired_resume(self):
        for invalid in ["", "paos.epoch", "paos.epoch=0", f"paos.epoch=0{self.now}",
                        f"paos.epoch={self.now} paos.epoch={self.now}",
                        "paos.epoch=18446744073709551616", f"paos.epoch={self.now}x",
                        f"paos.epoch={self.now - 86400}"]:
            self.boot(self.grant, BLOCKED, invalid)
        self.boot(self.grant, self.initial)
        self.boot(LUX, BLOCKED, f"paos.epoch={self.now + 86400}")
        self.boot(LUX + ACK, RESUMED + COMMAND + SAVED)
        self.boot(self.fetch, BLOCKED, f"paos.epoch={self.now + 86400}")

    def test_wrong_inputs_and_corrupt_disk_never_reset(self):
        self.boot(self.grant, self.initial)
        for name in ("edge.key", "journal.key"):
            shutil.copy(self.second / name, self.root / name)
            self.boot(LUX, BLOCKED)
            shutil.copy(self.first / name, self.root / name)
        with self.disk.open("r+b") as disk:
            disk.write(bytes(4096))
        before = self.disk.read_bytes()
        self.boot(self.grant, BLOCKED)
        self.assertTrue(self.disk.read_bytes() == before)

    def test_corrupted_done_refuses_fetch_even_without_reboot(self):
        self.boot(self.grant + LUX + ACK, self.initial + COMMAND + SAVED)
        args = ["sh", "-c", 'exec "$1" "$2" 3<>state.raw', "guest", self.binary,
                f"paos.epoch={self.now}"]
        with subprocess.Popen(args, cwd=self.root, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as guest:
            try:
                self.assertTrue(select.select([guest.stdout], [], [], 15)[0])
                self.assertTrue(guest.stdout.readline() == STORED)
                with self.disk.open("r+b") as disk:
                    disk.write(bytes(4096))
                stdout, _ = guest.communicate(self.fetch, timeout=15)
                self.assertTrue(stdout == BLOCKED)
            finally:
                if guest.poll() is None:
                    guest.kill()

    def test_requests_cannot_extend_the_session_budget(self):
        self.boot(self.fetch * 32 + self.grant, READY + DENY * 32)


if __name__ == "__main__":
    unittest.main()
