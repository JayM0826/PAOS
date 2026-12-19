"""Exercise the guest state machines with local fixtures only.
仅用临时样本和标准流验证节点状态机，不访问本机串口、内存信息或网络。
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
GCC = shutil.which("gcc")
LINUX = sys.platform.startswith("linux")
RAM = b"MemTotal:       500 kB\nMemFree: 45 kB\nMemAvailable:   100 kB\n"


def reply(label="system"):
    result = dict(mode="LOCAL_INTENT", budget_kib=8192, label=label,
                  profile="compact", estimated_kib=4096, elapsed_us=7)
    route = dict(mode="LOCAL_ROUTE", operation="standard", standard="status-v1", budget_kib=8192,
                 charge=0, compact_score=66, context_score=83, selected="compact",
                 dispatches=1, reason="ELIGIBLE", result=result)
    return json.dumps(route, sort_keys=True, separators=(",", ":")).encode() + b"\n"


# Use the real node_sample and memory_intent parsers on both platforms.
# Linux also runs the actual pipe, fork, timeout, exit and reap path up to execv.
# 两个平台使用真实协议与意图解析器，Linux 还执行真实子进程路径，只替换 execv。
HARNESS = r"""
#define _GNU_SOURCE
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "node.h"

static int start(void) { return dup(1); }
static int send_line(int fd, const char *format, ...)
{
    if (fd < 0) return -1;
    va_list args;
    va_start(args, format);
    int n = vprintf(format, args);
    va_end(args);
    return n < 0 || putchar('\n') == EOF || fflush(stdout) ? -1 : 0;
}
static int receive_line(int fd, char *buf, size_t n)
{
    if (fd < 0) return -1;
    for (size_t i = 0; i < n; ++i) {
        int ch = getchar();
        if (ch == '\n') { buf[i] = 0; return i ? 0 : -1; }
        if (ch < ' ' || ch > '~') return -1;
        buf[i] = (char)ch;
    }
    return -1;
}
static FILE *observe_fixture(const char *name, int marker)
{
    FILE *calls = fopen("calls", "ab");
    if (!calls) return NULL;
    fputc(marker, calls);
    if (fclose(calls)) return NULL;
    return fopen(name, "rb");
}

static FILE *sample_file(const char *path, const char *mode)
{
    if (strcmp(path, "/proc/meminfo") || strcmp(mode, "r")) return NULL;
    return observe_fixture("meminfo", 'm');
}
#define node_open start
#define node_send send_line
#define node_recv receive_line
#define fopen sample_file
#ifdef TEST_EDGE
#include "edge.c"
#else
#ifdef __linux__
static int model(const char *, char *const []);
#define execv model
#else
static const char *run_route(char *, int *);
#endif
#include "server.c"

#ifdef __linux__
#undef execv
static int model(const char *path, char *const args[])
{
    const char expected[] = "73686f77206d656d6f7279207573616765";
    char frame[128], response[MAX_REPLY + 1];
    if (strcmp(path, "/bin/paos") || strcmp(args[0], path) ||
        strcmp(args[1], "route-standard") || args[2] ||
        read(0, frame, sizeof frame) != (ssize_t)sizeof expected - 1 ||
        memcmp(frame, expected, sizeof expected - 1) || read(0, frame, 1))
        return -1;
    FILE *source = observe_fixture("reply", 'r');
    if (!source) return -1;
    size_t n = fread(response, 1, sizeof response, source);
    if (fclose(source) || write(1, response, n) != (ssize_t)n) return -1;
    _exit(0);
}
#else
static const char *run_route(char *out, int *launched)
{
    (void)decide;
    FILE *source = observe_fixture("reply", 'r');
    if (!source) return "missing";
    *launched = 1;
    size_t n = fread(out, 1, MAX_REPLY + 1, source);
    if (fclose(source) || !n || n > MAX_REPLY || memchr(out, 0, n)) return "malformed";
    out[n] = 0;
    return NULL;
}
#endif
#endif
"""


@unittest.skipUnless(GCC and (LINUX or sys.platform == "win32"), "Linux GCC or MinGW required")
class Nodes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        cls.executables = {}
        for role in ("edge", "server"):
            path = cls.root / (role + (".exe" if sys.platform == "win32" else ""))
            subprocess.run([GCC, "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-DTEST_" + role.upper(), "-I", str(HERE), "-x", "c", "-", "-o", str(path)],
                           input=HARNESS, text=True, check=True, timeout=60, cwd=cls.root)
            cls.executables[role] = path

    def check(self, role, request, data, *, capacity=None, trace=None, output=None, complete=False):
        # m = guest memory read, r = route call. / m 记录读取内存，r 记录调用路由。
        if trace is None:
            trace = b"m" if role == "edge" else b"r"
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            path = Path(folder)
            if data is not None:
                (path / ("meminfo" if role == "edge" else "reply")).write_bytes(data)
            if capacity is not None:
                (path / "meminfo").write_bytes(capacity)
            result = subprocess.run([self.executables[role]], input=request, text=True, timeout=10,
                                    capture_output=True, cwd=folder)
            count = path / "calls"
            self.assertEqual(count.read_bytes() if count.exists() else b"", trace)
        self.assertEqual(result.returncode, 0 if complete else 1, result.stderr)
        self.assertEqual(result.stderr, "")
        expected = "READY " + role.upper() + "\n"
        if output:
            expected += output + "\n"
        if complete:
            expected += "BYE " + role.upper() + "\n"
        self.assertEqual(result.stdout, expected)

    def test_edge_reads_only_after_exact_request(self):
        for bad in ("", "READ", "READ 1", "READ 01\n", "READ 2\n", "READ 1 extra\n", "STOP\n",
                    "READ 1\x00\n", "X" * 128 + "\n"):
            with self.subTest(request=bad):
                self.check("edge", bad, RAM, trace=b"")
        self.check("edge", "READ 1\nSTOP\n", RAM, output="SAMPLE 1 500 100", complete=True)
        self.check("edge", "READ 1\nSTOP\n", b"MemAvailable:\t0 kB\nMemTotal: 16777216 kB\n",
                   output="SAMPLE 1 16777216 0", complete=True)

    def test_missing_duplicate_overflow_wrong_units_or_short_read(self):
        for bad in (None, b"", RAM[:-1], RAM + RAM, RAM + b"MemAvailable: 2 kB\n",
                    RAM.replace(b"MemTotal", b"Total"), RAM.replace(b"MemAvailable", b"Available"),
                    RAM.replace(b"500", b"0"), RAM.replace(b"100", b"501"), RAM.replace(b"100", b"-1"),
                    RAM.replace(b"100", b"01"), RAM.replace(b"500", b"16777217"),
                    RAM.replace(b"500", b"9" * 80), RAM.replace(b"kB", b"MB"),
                    RAM.replace(b"kB", b"kB xxx"), RAM + b"X\0\n", RAM + b"x" * 65536 + b"\n"):
            with self.subTest(sample=bad and bad[:80]):
                self.check("edge", "READ 1\nSTOP\n", bad)
                self.check("server", "OFFER 1\nSAMPLE 1 5 1\nSTOP\n", reply(), capacity=bad, trace=b"m")

    def test_server_rejects_bad_frames_before_inference(self):
        for bad in ("", "READ 1", "SAMPLE 2 5 1", "SAMPLE 1 0 0", "SAMPLE 1 4 5", "SAMPLE 1 05 1",
                    "SAMPLE 1 5 01", "SAMPLE 1 -1 0", "SAMPLE 1 16777217 1", "SAMPLE 1 5 1 more",
                    "SAMPLE 1 5 1\x00", "SAMPLE 1 " + "9" * 90 + " 1"):
            with self.subTest(request=bad):
                self.check("server", bad + "\nSTOP\n", reply(), trace=b"")
                self.check("server", "OFFER 1\n" + bad + "\nSTOP\n", reply(), capacity=RAM,
                           trace=b"m", output="CAPACITY 1 500 100")

    def test_idle_server_offers_capacity_and_stops_without_inference(self):
        self.check("server", "OFFER 1\nSTOP\n", None, capacity=RAM, trace=b"m",
                   output="CAPACITY 1 500 100", complete=True)
        self.check("server", "OFFER 1\nSTOP\n", None, trace=b"m",
                   capacity=b"MemAvailable:\t0 kB\nMemTotal: 16777216 kB\n",
                   output="CAPACITY 1 16777216 0", complete=True)

    def test_offered_server_routes_the_edge_sample_once(self):
        request = "OFFER 1\nSAMPLE 1 501 100\n"
        output = "CAPACITY 1 500 100\nRESULT 1 501 100 LOW"
        self.check("server", request + "STOP\n", reply(), capacity=RAM, trace=b"mr",
                   output=output, complete=True)
        self.check("server", request + "STOP\n", reply("unknown"), capacity=RAM,
                   trace=b"mr", output="CAPACITY 1 500 100")
        for bad in ("OFFER 1\n", "SAMPLE 1 501 100\n", "STOP 1\n", ""):
            with self.subTest(suffix=bad):
                self.check("server", request + bad, reply(), capacity=RAM, trace=b"mr", output=output)

    def test_offer_must_be_exact_and_first(self):
        for bad in ("OFFER", "OFFER 01", "OFFER 2", "OFFER 1 ", "OFFER 1 extra", "OFFER 1\x00",
                    "offer 1", "STOP", "CAPACITY 1 500 100", "OFFER 1" + " " * 128):
            with self.subTest(request=bad):
                self.check("server", bad + "\nSAMPLE 1 5 1\nSTOP\n", reply(), capacity=RAM, trace=b"")
        self.check("server", "OFFER 1", reply(), capacity=RAM, trace=b"")
        self.check("server", "SAMPLE 1 5 1\nOFFER 1\n", reply(), capacity=RAM,
                   trace=b"r", output="RESULT 1 5 1 NORMAL")
        for bad in ("", "OFFER 1\n", "STOP 1\n", "STOP", "READ 1\n"):
            with self.subTest(suffix=bad):
                self.check("server", "OFFER 1\n" + bad, reply(), capacity=RAM,
                           trace=b"m", output="CAPACITY 1 500 100")

    def test_server_requires_one_exact_local_intent(self):
        for bad in (None, b"", reply("unknown"), reply() * 2, reply() + b"\0", b"a" * 513,
                    reply().replace(b'"charge":0', b'"charge":1'),
                    reply().replace(b'"dispatches":1', b'"dispatches":2'),
                    reply().replace(b'"elapsed_us":7', b'"elapsed_us":2000000')):
            with self.subTest(response=bad and bad[:48]):
                self.check("server", "SAMPLE 1 500 100\nSTOP\n", bad)

    def test_server_twenty_percent_exact_integer_boundary(self):
        for total, available, answer in ((1, 0, "LOW"), (1, 1, "NORMAL"), (500, 99, "LOW"),
                                         (500, 100, "NORMAL"), (501, 100, "LOW"), (501, 101, "NORMAL"),
                                         (16777216, 3355443, "LOW"), (16777216, 3355444, "NORMAL")):
            values = f"1 {total} {available}"
            with self.subTest(sample=values):
                self.check("server", f"SAMPLE {values}\nSTOP\n", reply(),
                           output=f"RESULT {values} {answer}", complete=True)

    def test_neither_node_repeats_work_or_accepts_invalid_stop(self):
        for role, request, data, output in (("edge", "READ 1\n", RAM, "SAMPLE 1 500 100"),
                                            ("server", "SAMPLE 1 500 100\n", reply(), "RESULT 1 500 100 NORMAL")):
            for suffix in ("", request, "STOP 1\n", "STOP"):
                with self.subTest(role=role, suffix=suffix):
                    self.check(role, request + suffix, data, output=output)


if __name__ == "__main__":
    unittest.main()
