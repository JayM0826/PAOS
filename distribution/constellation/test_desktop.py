"""One controller, replaceable executables and no physical I/O.
同一后台控制器，可替换的独立界面进程，全程不访问实际设备。
"""
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


HERE = Path(__file__).resolve().parent
CC = shutil.which("gcc")
LINUX = sys.platform == "linux"


def build(path, source):
    subprocess.run([CC, "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O2",
                    "-I", str(HERE), "-o", str(path), "-x", "c", "-"],
                   input=source.encode("ascii"), check=True, timeout=60)


@unittest.skipUnless(CC, "gcc required")
class Result(unittest.TestCase):
    def test_single_deadline_including_fragmented_line_feed(self):
        # Advance the clock inside each read to model late wakeups without sleeping.
        # 在读操作内部推进模拟时钟，精确测试被延后调度的换行符。
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp, "clock" if LINUX else "clock.exe")
            build(probe, r'''
#include <assert.h>
static long long tick, arrival[2];
static int calls, waits[2];
static long long node_ms(void) { return tick; }
static int node_byte(int fd, char *out, int timeout) {
    assert(fd == 3 && calls < 2 && timeout > 0);
    waits[calls] = timeout;
    tick = arrival[calls];
    *out = "A\n"[calls++];
    return 0;
}
#define NODE_STREAM_TEST
#include "node.h"

static void reset(long long first, long long lf) {
    tick = 60497;
    arrival[0] = first;
    arrival[1] = lf;
    calls = 0;
}
int main(void) {
    char line[128];
    tick = 500;
    long long deadline = node_deadline();
    assert(deadline == 60500);
    reset(60498, 60499);
    assert(!node_recv_until(3, line, sizeof line, deadline) && !strcmp(line, "A"));
    assert(calls == 2 && waits[0] == 3 && waits[1] == 2);
    for (int late = 0; late <= 1; ++late) {
        reset(60499, 60500 + late);
        assert(node_recv_until(3, line, sizeof line, deadline) == -1);
        assert(calls == 2 && waits[1] == 1);
    }
    reset(60500, 60501);
    assert(node_recv_until(3, line, sizeof line, deadline) == -1 && calls == 1);
    reset(60499, -1);
    assert(node_recv_until(3, line, sizeof line, deadline) == -1 && calls == 2);
    reset(60498, 60499);
    tick = deadline;
    assert(node_recv_until(3, line, sizeof line, deadline) == -1 && !calls);
    tick = 499;
    assert(node_recv_until(3, line, sizeof line, deadline) == -1 && !calls);
    tick = LLONG_MAX;
    assert(node_deadline() == -1);
    reset(60498, 60499);
    assert(!node_recv(3, line, sizeof line) && !strcmp(line, "A"));
    assert(waits[0] == 60000 && waits[1] == 59999);
    reset(60498, 120497);
    assert(node_recv(3, line, sizeof line) == -1 && calls == 2);
    return 0;
}
''')
            subprocess.run([str(probe)], check=True, timeout=5)

    def test_run_one_only_and_exact_pressure_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp, "check" if LINUX else "check.exe")
            build(probe, r'''
#define DESKTOP_PARSER_TEST
#include "desktop.c"
int main(int argc, char **argv) {
    char line[128], frame[128];
    if (argc != 2 || strlen(argv[1]) >= sizeof line) return 2;
    strcpy(line, argv[1]);
    if (result(line, frame)) return 1;
    puts(frame);
    return 0;
}
''')
            def run(s):
                return subprocess.run([str(probe), s], capture_output=True, text=True, timeout=10)

            for payload in ("100 20 NORMAL", "100 19 LOW", "1 0 LOW", "16777216 16777216 NORMAL"):
                ok = run("RESULT 1 " + payload)
                self.assertEqual((ok.returncode, ok.stdout), (0, "DONE 1 " + payload + "\n"))
            for payload in ("RESULT 2 100 20 NORMAL", "RESULT 01 1 1 NORMAL", "SAMPLE 1 1 1 NORMAL",
                            "RESULT 1 100 20 LOW", "RESULT 1 1 0 NORMAL", "RESULT 1 1 2 NORMAL",
                            "RESULT 1 01 1 NORMAL", "RESULT 1 0 0 LOW", "RESULT 1 16777217 0 LOW",
                            "RESULT 1 1 0", "RESULT 1 1 0 LOW ", "RESULT 1 1 0 LOW\nREQUEST 1", ""):
                bad = run(payload)
                self.assertEqual((bad.returncode, bad.stdout), (1, ""), payload)


# The UART is a raw PTY; fd 5 in each child is a private scratch page.
# 串口用伪终端，屏幕用临时文件。故意遗留 fd 99 以验证 exec 边界。
CONTROLLER = r'''
#define DESKTOP_TEST
#include "desktop.c"
#include <stdlib.h>
#include <sys/stat.h>
int main(int argc, char **argv) {
    if (argc != 3) return 2;
    struct desktop d = {.uart = atoi(argv[1]), .fb = atoi(argv[2])};
    struct stat page;
    if (fstat(d.fb, &page) || !S_ISREG(page.st_mode) || page.st_size < 4096 ||
        page.st_size > 64 * 1024 * 1024 || dup2(d.uart, 99) < 0) return 2;
    d.bytes = (size_t)page.st_size;
    return session(&d, 0);
}
'''

PANEL = r'''
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/stat.h>
#include <unistd.h>
int main(void) {
    struct stat s;
    if (fstat(3, &s) || !S_ISFIFO(s.st_mode) || (fcntl(3, F_GETFL) & O_ACCMODE) != O_RDONLY ||
        fstat(4, &s) || !S_ISFIFO(s.st_mode) || (fcntl(4, F_GETFL) & O_ACCMODE) != O_WRONLY ||
        fstat(5, &s) || !S_ISREG(s.st_mode) || (fcntl(5, F_GETFL) & O_ACCMODE) != O_RDWR ||
        fcntl(99, F_GETFD) != -1) return 2;
    for (;;) {
        char c, frame[128];
        struct pollfd p = {.fd = 3, .events = POLLIN};
        int r = poll(&p, 1, 10);
        if (r < 0 || pread(5, &c, 1, 4095) != 1) return 3;
        if (c == 'X') raise(SIGKILL);
        if (c == 'P') {
            /* Break the command pipe while keeping ACK open until cleanup. */
            struct pollfd ack = {.fd = 4};
            if (close(3) || pwrite(5, "C", 1, 4095) != 1) return 3;
            return poll(&ack, 1, 5000) > 0 ? 4 : 5;
        }
        if (!r) continue;
        int n = read(3, frame, sizeof frame);
        if (!n) return 0;
        if (n < 0 || pwrite(5, frame, n, 0) != n ||
            write(4, c == '!' ? "ERROR\n" : "READY\n", 6) != 6) return 4;
    }
}
'''


@unittest.skipUnless(LINUX and CC, "Linux PTY and process checks")
class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        build(cls.root / "desktop", CONTROLLER)
        build(cls.root / "panel", PANEL)

    def launch(self, flag=b"\0", screen_bytes=4096):
        import tty

        self.screen = self.enterContext(tempfile.TemporaryFile()).fileno()
        self.screen_bytes = screen_bytes
        os.ftruncate(self.screen, screen_bytes)
        os.pwrite(self.screen, flag, screen_bytes - 1)
        self.uart, slave = os.openpty()
        self.addCleanup(os.close, self.uart)
        self.addCleanup(os.close, slave)
        tty.setraw(slave)
        self.node = subprocess.Popen(["./desktop", str(slave), str(self.screen)], cwd=self.root,
                                     pass_fds=(slave, self.screen), stdin=subprocess.PIPE)
        self.addCleanup(self.finish)
        self.pending = b""

    def finish(self):
        self.node.stdin.close()
        if self.node.poll() is None:
            self.node.kill()
        self.node.wait(timeout=5)

    def key(self, keys):
        self.node.stdin.write(keys)
        self.node.stdin.flush()

    def line(self):
        while b"\n" not in self.pending:
            self.assertTrue(select.select([self.uart], [], [], 8)[0], "missing UART frame")
            self.pending += os.read(self.uart, 512)
        line, self.pending = self.pending.split(b"\n", 1)
        return line.decode("ascii")

    def expect(self, event, frame=None):
        prefix, pid, child = self.line().split()
        self.assertEqual((prefix, pid), ("PANEL", str(self.node.pid)))
        self.assertEqual(self.line(), event)
        if frame:
            self.assertGreater(int(child), 1)
            self.assertNotEqual(pid, child)
            self.assertEqual(os.pread(self.screen, len(frame), 0), frame)
        else:
            self.assertEqual(child, "0")
            self.assertEqual(os.pread(self.screen, self.screen_bytes, 0), bytes(self.screen_bytes))
        return int(child)

    def begin(self):
        self.launch()
        first = self.expect("READY DESKTOP", b"IDLE\n")
        self.key(b"sS")
        self.assertEqual(self.expect("REQUEST 1", b"BUSY 1\n"), first)
        return first

    def wait_for(self, data, offset=0):
        limit = time.monotonic() + 5
        while os.pread(self.screen, len(data), offset) != data:
            self.assertLess(time.monotonic(), limit)
            time.sleep(0.01)

    def recover(self, first):
        os.write(self.uart, b"RESULT 1 42 8 LOW\n")
        self.expect("STORED 1")
        self.assertFalse(Path(f"/proc/{first}").exists())
        self.key(b"R")
        second = self.expect("RESTORED 1 42 8 LOW", b"DONE 1 42 8 LOW\n")
        self.assertNotEqual(first, second)
        self.key(b"sQ")
        self.expect("BYE DESKTOP")
        self.assertEqual(self.node.wait(timeout=5), 0)
        self.assertFalse(Path(f"/proc/{second}").exists())

    def test_detach_store_restore_and_reap(self):
        first = self.begin()
        self.key(b"x")
        self.expect("DETACHED 1")
        self.assertFalse(Path(f"/proc/{first}").exists())
        self.recover(first)

    def test_live_panel_receives_completion_in_place(self):
        first = self.begin()
        os.write(self.uart, b"RESULT 1 100 20 NORMAL\n")
        self.assertEqual(self.expect("STORED 1", b"DONE 1 100 20 NORMAL\n"), first)
        self.key(b"sq")
        self.expect("BYE DESKTOP")
        self.assertEqual(self.node.wait(timeout=5), 0)
        self.assertFalse(Path(f"/proc/{first}").exists())

    def crash(self):
        # The child terminates itself by signal. No keyboard action is sent.
        # 真实面板子进程因信号退出，控制器没有收到任何新按键。
        first = self.begin()
        os.pwrite(self.screen, b"X", 4095)
        self.wait_for(bytes(4096))
        self.assertFalse(Path(f"/proc/{first}").exists())
        return first

    def test_crash_does_not_gate_completion_on_a_key(self):
        self.recover(self.crash())

    def test_lost_command_pipe_preserves_result(self):
        first = self.begin()
        os.pwrite(self.screen, b"P", 4095)
        self.wait_for(b"C", 4095)
        self.recover(first)

    def test_bad_completion_ack_preserves_result(self):
        first = self.begin()
        os.pwrite(self.screen, b"!", 4095)
        self.recover(first)

    def test_panel_crash_can_redraw_without_reissuing(self):
        self.crash()
        self.key(b"r")
        self.wait_for(b"BUSY 1\n")
        self.key(b"x")
        self.expect("DETACHED 1")
        os.write(self.uart, b"RESULT 1 100 20 LOW\n")
        self.assertEqual(self.node.wait(timeout=5), 1)
        self.assertFalse(self.pending or select.select([self.uart], [], [], 0)[0])

    def test_duplicate_reply_cannot_overwrite_run(self):
        self.begin()
        self.key(b"x")
        self.expect("DETACHED 1")
        os.write(self.uart, b"RESULT 1 42 8 LOW\nRESULT 1 42 9 NORMAL\n")
        self.expect("STORED 1")
        self.assertEqual(self.node.wait(timeout=5), 1)
        self.assertFalse(self.pending or select.select([self.uart], [], [], 0)[0])

    def test_refuse_early_result(self):
        self.launch()
        self.expect("READY DESKTOP", b"IDLE\n")
        os.write(self.uart, b"RESULT 1 100 20 NORMAL\n")
        self.assertEqual(self.node.wait(timeout=5), 1)
        self.assertFalse(self.pending or select.select([self.uart], [], [], 0)[0])

    def test_no_ready_on_failed_paint(self):
        self.launch(b"!")
        self.assertEqual(self.node.wait(timeout=5), 1)
        self.assertFalse(select.select([self.uart], [], [], 0)[0])


if __name__ == "__main__":
    unittest.main()
