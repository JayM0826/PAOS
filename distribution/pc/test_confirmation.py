"""Real Linux PTY and policy. Fixed router and clock. / 真终端路径，固定路由与时钟。"""
from contextlib import contextmanager
import json
import os
import select
import subprocess
import sys
import tempfile
import unittest

from test_guest import build
from test_query import response


# Exercise production raw mode and policy with a deterministic barrier during
# routing. Keep test control input separate from the actual PTY slave.
# 固定派发期间的同步点，测试控制通道独立于操作终端。
TERMINAL = r"""
#define PAOS_QUERY
#define PAOS_GUI
#define main guest_entry
#include "guest.c"
#undef main
#define pc_query production_query
#include "query.c"
#undef pc_query

static const char *mode;
int pc_draw(int fb, enum page page, const struct live_view *view, int zh)
{
    (void)fb;
    (void)view;
    (void)zh;
    if (page != CONFIRM) return 0;
    char go;
    return write(2, "DRAWING\n", 8) == 8 && read(0, &go, 1) == 1 && go == '!' ? 0 : -1;
}

static const char *route(char *reply, int *launched)
{
    char go;
    if (write(2, "ROUTING\n", 8) != 8 || read(0, &go, 1) != 1 || go != '!')
        return "control";
    *launched = 1;
    strcpy(reply, STUB_RESPONSE);
    return NULL;
}

enum decision pc_query(char key, int present, int fd)
{
    (void)present;
    static struct ledger state;
    int confirm = key == 'y';
    struct policy p = {
        .now_ms = confirm && !strcmp(mode, "expired") ? CONFIRM_MS : 0,
        .model_kib = MODEL_KIB, .quota = 8,
        .operator_ok = !(confirm && !strcmp(mode, "revoked"))
    };
    int available = strcmp(mode, "absent") && !(confirm && !strcmp(mode, "removed"));
    return decide(&state, key, available, fd, p, route);
}

int main(int argc, char **argv)
{
    if (argc != 3) return 2;
    mode = argv[2];
    int fd = atoi(argv[1]);
    if (!strcmp(mode, "frame")) {
        /* A PTY has no framebuffer. Inject only the renderer and keep its
         * actual subprocess supervision, input discipline and page markers. */
        struct termios raw;
        if (tcgetattr(fd, &raw)) return 2;
        cfmakeraw(&raw);
        if (tcsetattr(fd, TCSAFLUSH, &raw)) return 2;
        return session(fdopen(fd, "r"), stdout, fdopen(dup(2), "w"), fd);
    }
    return terminal(fd, dup(2), -1);
}
"""


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux pseudo-terminal required")
class ConfirmationTTY(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.exe = build(folder.name, "confirmation", TERMINAL.replace("STUB_RESPONSE", json.dumps(response())))

    @contextmanager
    def console(self, mode="ok"):
        import pty

        master, slave = pty.openpty()
        try:
            self.keyboard, self.slave = master, slave
            self.display = "PC GUI" if mode == "frame" else "PC TEXT"
            with subprocess.Popen([self.exe, str(slave), mode], pass_fds=(slave,), stdin=subprocess.PIPE,
                                  stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, bufsize=0) as proc:
                self.proc = proc
                try:
                    self.expect("PC READY", self.display, "PC HOME")
                    yield
                    self.expect("PC STOP")
                    self.assertEqual(proc.wait(timeout=5), 0)
                    self.assertEqual(proc.stderr.read(), b"")
                finally:
                    if proc.poll() is None:
                        proc.kill()
        finally:
            os.close(master)
            os.close(slave)

    def line(self):
        self.assertTrue(select.select([self.proc.stderr], [], [], 5)[0], "guest stalled")
        return self.proc.stderr.readline().decode("ascii").rstrip("\n")

    def expect(self, *lines):
        for line in lines:
            self.assertEqual(self.line(), line)

    def key(self, data):
        self.assertEqual(os.write(self.keyboard, data), len(data))

    def queue(self, data):
        from array import array
        import fcntl
        import termios

        self.key(data)
        self.assertTrue(select.select([self.slave], [], [], 2)[0])
        count = array("i", [0])
        fcntl.ioctl(self.slave, termios.FIONREAD, count)
        self.assertEqual(count[0], len(data))

    def receipt(self, n, status, reason, *, grants=0, calls=None):
        calls = n if calls is None else calls
        self.expect(f"PC RECEIPT id={n} status={status} dispatch={calls} "
                    f"grants={grants} charges={calls} reason={reason}")

    def ask(self, n=1, queued=b""):
        self.key(b"a")
        self.expect("ROUTING")
        if queued and self.display == "PC TEXT":
            self.queue(queued)
        self.proc.stdin.write(b"!")
        self.receipt(n, "suggest", "system")
        if self.display == "PC GUI":
            self.expect("DRAWING")
            if queued:
                self.queue(queued)
            self.proc.stdin.write(b"!")
        self.expect("PC SUGGEST", self.display, "PC CONFIRM")

    def cancel(self):
        self.receipt(1, "cancel", "operator")
        self.expect("PC CANCEL", self.display, "PC HOME")

    def test_answer_queued_while_renderer_is_still_drawing(self):
        with self.console("frame"):
            self.ask(queued=b"Yay")
            self.cancel()
            self.key(b"q")

    def test_early_input_never_confirms_or_redispatches(self):
        for keys in (b"Y", b"AAAy1", b"naya", b"1r", b"\x1bOQ", b"\x1b]0;Q\a"):
            with self.subTest(keys=keys), self.console():
                self.ask(queued=keys)
                self.cancel()
                self.key(b"AAAq")

    def test_real_poweroff_key_survives_preinput(self):
        with self.console():
            self.ask(queued=b"ay1Q")
            self.receipt(1, "cancel", "operator")
            self.expect("PC CANCEL")

    def test_repeat_and_mode_changes_cancel(self):
        for action in (b"aa", b"l", b"t", b"n"):
            with self.subTest(action=action), self.console():
                self.ask()
                self.key(action + b"Yay")
                self.cancel()
                self.key(b"q")

    def test_unavailable_timeout_and_revocation(self):
        with self.console("absent"):
            self.key(b"aaay")
            self.receipt(1, "deny", "no_model", calls=0)
            self.expect("PC DENIED", "PC TEXT", "PC HOME")
            self.key(b"q")
        for mode, reason in (("expired","timeout"), ("revoked","revoked"), ("removed","no_model")):
            with self.subTest(mode=mode), self.console(mode):
                self.ask()
                self.key(b"y")
                self.receipt(1, "deny", reason)
                self.expect("PC DENIED", "PC TEXT", "PC HOME")
                self.key(b"q")

    def test_fresh_steps_produce_exactly_one_read(self):
        with self.console():
            self.ask()
            self.key(b"n")
            self.cancel()
            self.ask(2)
            self.key(b"yy")
            self.receipt(2, "allow", "confirmed", grants=1)
            self.expect("PC READ count=1 source=/proc/meminfo", "PC TEXT")
            result = self.line()
            self.assertRegex(result, r"^PC RESULT id=1 ms=\d+ total=[1-9]\d* available=\d+$")
            self.key(b"1")
            self.expect("PC TEXT", result.replace("RESULT", "DEVICE"))
            self.key(b"q")


if __name__ == "__main__":
    unittest.main()
