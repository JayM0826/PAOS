"""Offline guest policy and pseudo-UART checks. / 来宾策略与伪串口离线检查。"""
import os
from pathlib import Path
import pty
import select
import subprocess
import tempfile
import tty
import unittest


# Substitute only the channel boundary. Real TLS is exercised by the network lab.
# 只在通道边界使用测试替身，实际 TLS 另由网络联验验证。
HARNESS = r"""
#define main guest_main
#include "init.c"
#undef main
#include <stdlib.h>
struct channel {
    const char *frames[2];
    int index;
};

struct channel *channel_open(int fd, int edge, const char *path)
{
    (void)fd; (void)edge; (void)path;
    abort();
}
void channel_close(struct channel *ch) { (void)ch; abort(); }
int channel_peer_rejected(void) { abort(); }
int channel_recv(struct channel *ch, char *buf, size_t n)
{
    if (ch->index >= 2) return -1;
    const char *s = ch->frames[ch->index++];
    if (!s || !*s || strlen(s) >= n) return -1;
    strcpy(buf, s);
    return 0;
}
int channel_send(struct channel *ch, const char *msg)
{
    (void)ch;
    fprintf(stderr, "SEND %s\n", msg);
    return 0;
}
static int sample(void)
{
    fprintf(stderr, "SAMPLE\n");
    return 0;
}
static int fail(void)
{
    fprintf(stderr, "FAILED SAMPLE\n");
    return -1;
}
int main(int argc, char **argv)
{
    if (argc != 4) return 2;
    if (!strcmp(argv[1], "parse")) {
        fprintf(stderr, "%d\n", parse(argv[2], atoi(argv[3])));
        return 0;
    }
    if (!strcmp(argv[1], "uart"))
        return read_sensor(argv[2]) ? 3 : 0;
    int edge = !strcmp(argv[1], "edge");
    struct channel c = {{argv[2], argv[3]}, 0};
    enum outcome r = exchange(&c, edge, !strcmp(argv[1], "bad"),
                              !strcmp(argv[3], "fail") ? fail : sample);
    const char *names[] = {"BLOCKED", "TLS REJECT", "PEER REJECT", "DENY", "SUCCESS"};
    fprintf(stderr, "%s\n", names[r]);
    return 0;
}
"""


class Guest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.binary = Path(tmp.name, "guest")
        source = Path(tmp.name, "harness.c")
        source.write_text(HARNESS, encoding="ascii")
        subprocess.run(["gcc", "-Wall", "-Wextra", "-Werror", "-O2",
                        "-I", Path(__file__).resolve().parent, source, "-o", cls.binary],
                       check=True, timeout=60)

    def pair(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        tty.setraw(slave)
        return master, slave

    def check(self, role, first, second, expected):
        _, out = self.pair()
        result = subprocess.run([self.binary, role, first, second], stdout=out, text=True,
                                stderr=subprocess.PIPE, check=True, timeout=10)
        self.assertEqual(result.stderr.splitlines(), expected)

    def test_role(self):
        for args, edge, result in [
                ("quiet paos.role=full", "0", "0"),
                ("paos.role=edge\n", "1", "0"),
                ("paos.role=full paos.bad=1", "0", "1"),
                ("", "1", "-1"),
                ("paos.role=full", "1", "-1"),
                ("paos.role=edge paos.bad=1", "1", "-1"),
                ("paos.role=full paos.bad=0", "0", "-1"),
                ("paos.role=edge paos.role=edge", "1", "-1"),
                ("paos.role=full paos.bad=1 paos.bad=1", "0", "-1"),
                ("paos.role=full paos.unknown=1", "0", "-1")]:
            with self.subTest(args=args):
                self.check("parse", args, edge, [result])

    def test_must_wait_for_edge(self):
        for token in ("", "READY", "READY 2", "DENY"):
            self.check("full", token, "RESULT 1 LUX 12", ["TLS REJECT"])

    def test_client(self):
        self.check("full", "READY 1", "RESULT 1 LUX 12", ["SEND READ 1 LUX", "SUCCESS"])
        self.check("bad", "READY 1", "DENY", ["SEND SET 1 ON", "DENY"])
        self.check("bad", "READY 1", "RESULT 1 LUX 12", ["SEND SET 1 ON", "BLOCKED"])
        for value in ("", "DENY", "RESULT 2 LUX 12", "RESULT 1 LUX 15"):
            self.check("full", "READY 1", value, ["SEND READ 1 LUX", "BLOCKED"])

    def test_reject_before_uart(self):
        for op in ("SET 1 ON", "READ 2 LUX", "READ 1 LUX ", "read 1 lux", "POLL 1"):
            self.check("edge", op, "", ["SEND READY 1", "SEND DENY", "DENY"])
        self.check("edge", "", "", ["SEND READY 1", "BLOCKED"])

    def test_no_success_without_sensor(self):
        self.check("edge", "READ 1 LUX", "fail", ["SEND READY 1", "FAILED SAMPLE", "BLOCKED"])
        self.check("edge", "READ 1 LUX", "", ["SEND READY 1", "SAMPLE",
                                              "SEND RESULT 1 LUX 12", "SUCCESS"])

    def uart(self, ready, reply, expected):
        log, out = self.pair()
        sensor, slave = self.pair()
        with subprocess.Popen([self.binary, "uart", os.ttyname(slave), ""], stdout=out) as proc:
            try:
                def read(fd, want):
                    got = b""
                    while len(got) < len(want):
                        self.assertTrue(select.select([fd], [], [], 5)[0])
                        got += os.read(fd, len(want) - len(got))
                    self.assertEqual(got, want)

                read(log, b"EDGE UART\n")
                os.write(sensor, ready + b"\n")
                if reply is not None:
                    read(log, b"EDGE SENSOR READY\n")
                    read(sensor, b"POLL 1\n")
                    os.write(sensor, reply + b"\n")
                self.assertEqual(proc.wait(timeout=5), expected)
                self.assertFalse(select.select([sensor], [], [], 0)[0])
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_uart(self):
        ready = b"MICRO READY lux.read lamp.set"
        self.uart(ready, b"LUX 1 12", 0)
        self.uart(b"MICRO READY", None, 3)
        for line in (b"LUX 1 12 ", b"LUX 1 12\r", b"LUX 1 12\0", b"LUX 2 12", b"x" * 64):
            self.uart(ready, line, 3)


if __name__ == "__main__":
    unittest.main()
