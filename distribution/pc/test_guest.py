"""PC Live guest keyboard and RAM session / 键盘与易失会话回归测试。"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


PC = Path(__file__).resolve().parent
LINUX = sys.platform.startswith("linux")

# Link only the session to deterministic inputs. No guest device entry point.
# 仅将会话与固定输入连接，不使用访客设备入口。
FIXTURE = r"""
#define GUEST_FIXTURE
#define PAOS_QUERY
#define PAOS_GUI
#include "guest.c"
#include <stdlib.h>

static int reads, pending, deny, broken, absent, fault;
static int model_available(void) { return !absent; }

static int collect(enum page p, struct sample *s)
{
    s->view.pid = 7;
    s->view.model_present = model_available();
    s->view.uptime_ms = 100;
    if (p == TASKS) {
        s->view.tasks = 4;
        return 1;
    }
    if (p == SERVICES) {
        s->init_present = 1;
        return 1;
    }
    s->cpus = 2;
    s->view.uptime_ms += ++reads;
    FILE *f = tmpfile();
    if (!f) return 0;
    fprintf(f, "MemTotal: 100 kB\nMemAvailable: %d kB\n",
            broken && reads == 2 ? 101 : 40);
    rewind(f);
    int ok = memory(f, &s->view);
    fclose(f);
    return ok;
}

enum decision pc_query(char key, int present, int fd)
{
    (void)fd;
    if (key == 'a' && present) {
        pending = 1;
        return SUGGEST_MEMORY;
    }
    int allowed = pending && key == 'y' && !deny;
    pending = 0;
    return allowed ? READ_MEMORY : DENIED;
}

int pc_draw(int fb, enum page page, const struct live_view *v, int zh)
{
    (void)fb;
    if (page == HOME && v->sample_id) abort();
#ifdef __linux__
    if (page == DEVICE && fault == 1) raise(SIGBUS);
    if (page == DEVICE && fault == 2) pause();
#endif
    if (zh) return -1;
    return 0;
}

int main(int argc, char **argv)
{
    const char *mode = argc > 1 ? argv[1] : "";
    deny = !strcmp(mode, "deny");
    absent = !strcmp(mode, "absent");
    fault = !strcmp(mode, "crash") ? 1 : !strcmp(mode, "hang") ? 2 : 0;
    broken = !strcmp(mode, "broken");
    int rc = session(stdin, stdout, stderr, fault || !strcmp(mode, "gui") ? 3 : -1);
    printf("reads=%d pending=%d\n", reads, pending);
    return rc;
}
"""

TERMINAL = r"""
#define main guest_entry
#include "guest.c"
#undef main
int main(void) { return terminal(dup(0), dup(2), -1); }
"""


def build(directory, name, source, static=False):
    exe = Path(directory) / (name + (".exe" if sys.platform == "win32" else ""))
    flags = ["-static"] if static else []
    subprocess.run(["gcc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                    *flags, "-I", str(PC), "-x", "c", "-", "-o", str(exe)],
                   input=source, text=True, check=True, timeout=60)
    return exe


@unittest.skipUnless(LINUX or (sys.platform == "win32" and shutil.which("gcc")),
                     "requires Linux GCC or Windows MinGW")
class GuestSession(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.exe = build(directory.name, "fixture", FIXTURE)

    def keys(self, keys, mode="", code=0):
        result = subprocess.run([self.exe, mode], input=keys, text=True,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, code)
        self.assertTrue(result.stderr.isascii())
        return result.stdout, result.stderr.splitlines()

    def test_navigation_refresh_restart(self):
        first = "PC DEVICE id=1 ms=101 total=100 available=40"
        second = "PC DEVICE id=2 ms=102 total=100 available=40"
        screen, log = self.keys("12301R?Q")
        self.assertEqual(log, ["PC READY", "PC TEXT", "PC HOME",
                               "PC READ count=1 source=/proc/meminfo", "PC TEXT", first,
                               "PC TEXT", "PC TASKS", "PC TEXT", "PC SERVICES",
                               "PC TEXT", "PC HOME", "PC TEXT", first,
                               "PC READ count=2 source=/proc/meminfo",
                               "PC TEXT", second, "PC TEXT", "PC HOME", "PC STOP"])
        for field in ("Online CPUs 2", "Visible processes 4", "PID 1 visible",
                      "Operator console running", "/bin/paos executable", "reads=2"):
            self.assertIn(field, screen)
        self.assertIn(first, self.keys("1q")[1])

    def test_console_without_graphics_or_query(self):
        plain = FIXTURE[:FIXTURE.index("enum decision pc_query")] + FIXTURE[FIXTURE.index("int main("):]
        plain = plain.replace("#define PAOS_GUI", "").replace("#define PAOS_QUERY", "")
        with tempfile.TemporaryDirectory() as folder:
            exe = build(folder, "console", plain)
            run = subprocess.run([exe], input="1a2y3n1rt0q", text=True,
                                 capture_output=True, check=True, timeout=5)
        values = run.stderr.splitlines()
        self.assertEqual(values[::2][1:], [
            "PC HOME", "PC DEVICE id=1 ms=101 total=100 available=40",
            "PC TASKS", "PC SERVICES", "PC DEVICE id=1 ms=101 total=100 available=40",
            "PC DEVICE id=2 ms=102 total=100 available=40",
            "PC DEVICE id=2 ms=102 total=100 available=40", "PC HOME"])
        self.assertEqual(values[1::2], ["PC TEXT"] * 8 + ["PC STOP"])
        self.assertIn("reads=2 pending=0", run.stdout)

    def test_reject_invalid_sample(self):
        screen, log = self.keys("1r01rq", "broken")
        self.assertEqual(log.count("PC STALE"), 2)
        self.assertIn("Unavailable or stale", screen)
        self.assertIn("PC DEVICE id=2 ms=103 total=100 available=40", log)

    def test_no_shutdown_on_eof_or_unknown_input(self):
        screen, log = self.keys("!@%\x00", code=1)
        self.assertEqual(log, ["PC READY", "PC TEXT", "PC HOME"])
        self.assertIn("reads=0", screen)

    def test_escape_sequences_are_not_commands(self):
        for sequence in ("\x1b[17~", "\x1b[1;3A", "\x1b[[A", "\x1bOQ",
                         "\x1bq", "\x1b]0;1ayq\a", "\x1bP1q\x1b\\",
                         "\x1b\x1b[17~", "\x1b[1\x1b[17~"):
            with self.subTest(sequence=sequence):
                self.assertEqual(self.keys(sequence + "2q"), self.keys("2q"))
        self.assertEqual(self.keys("a\x1b[1;2ynq"), self.keys("anq"))
        self.assertEqual(self.keys("\x1b[13", code=1), self.keys("", code=1))

    def test_confirmation_and_replay(self):
        for keys, mode in [("yq", ""), ("anyq", ""), ("a0yq", ""), ("ayq", "deny")]:
            screen, log = self.keys(keys, mode)
            self.assertIn("reads=0 pending=0", screen)
            self.assertFalse(any(line.startswith("PC RESULT") for line in log))
        screen, log = self.keys("ayy1q")
        self.assertIn("reads=1 pending=0", screen)
        self.assertIn("PC CONFIRM", log)
        fields = " id=1 ms=101 total=100 available=40"
        self.assertEqual(log[log.index("PC CONFIRM") + 3], "PC RESULT" + fields)
        self.assertEqual(log[-2], "PC DEVICE" + fields)

    def test_text_fallback(self):
        for key in "lt":
            screen, log = self.keys(key + "1q", "gui")
            self.assertEqual(log.count("PC GUI"), 1)
            self.assertEqual(log.count("PC TEXT"), 2)
            self.assertIn("Online CPUs 2", screen)
            self.assertTrue(screen.isascii())
            self.assertIn("ASCII until restart", screen)
            self.assertIn("R Refresh", screen)
            for unusable in ("L Language", "T Text", "ZH"):
                self.assertNotIn(unusable, screen)

    def test_text_announces_launch_limit_before_query_and_on_confirmation(self):
        screen, log = self.keys("tanq", "gui")
        home, confirm, cancelled = screen.split("\x1b[H")[1:]
        self.assertIn("8 per session. Cancellations count.", home)
        self.assertIn("60 s of pressing A", confirm)
        self.assertIn("8 launches per session. Cancelling still counts.", confirm)
        self.assertIn("Y Confirm one local read   N Cancel", confirm)
        self.assertNotIn("R Refresh", confirm)
        self.assertIn("reads=0 pending=0", cancelled)
        self.assertEqual(log.count("PC CANCEL"), 1)
        self.assertIn("Local command /bin/paos missing or not executable",
                      self.keys("3q", "absent")[0])

    def test_suggestion_reuses_previous_data_until_new_consent(self):
        screen, log = self.keys("1an1aty1q")
        self.assertEqual([line for line in log if line.startswith("PC READ ")],
                         [f"PC READ count={i} source=/proc/meminfo" for i in (1, 2)])
        self.assertEqual(log.count("PC SUGGEST"), 2)
        self.assertEqual(log.count("PC CANCEL"), 1)
        self.assertIn("PC RESULT id=2 ms=102 total=100 available=40", log)
        self.assertIn("reads=2 pending=0", screen)
        for mode in ("deny", "absent"):
            screen, log = self.keys("ay1q", mode)
            self.assertIn("PC DENIED", log)
            self.assertIn("Request denied", screen)
            self.assertIn("reads=1 pending=0", screen)
            self.assertLess(log.index("PC DENIED"), log.index("PC READ count=1 source=/proc/meminfo"))

    @unittest.skipUnless(LINUX, "Linux draw supervisor")
    def test_renderer_crash_and_timeout_keep_keyboard_and_snapshot(self):
        for fault in ("crash", "hang"):
            screen, log = self.keys("1123q", fault)
            self.assertEqual(log.count("PC GUI"), 1)
            self.assertEqual(log.count("PC TEXT"), 4)
            self.assertEqual(log[-1], "PC STOP")
            self.assertIn("Visible processes 4", screen)
            self.assertIn("reads=1 pending=0", screen)


@unittest.skipUnless(LINUX, "Linux /proc and pseudo-terminal required")
class GuestLinux(unittest.TestCase):
    def test_incomplete_sequences_recover_without_eof(self):
        """Idle escape input must release the keyboard. / 超时后恢复键盘操作。"""
        import os
        import pty
        import select
        import time

        with tempfile.TemporaryDirectory() as directory:
            exe = build(directory, "terminal", TERMINAL)
            for prefix in (b"\x1b]", b"\x1bP1q", b"\x1b[13", b"\x1b"):
                with self.subTest(prefix=prefix):
                    master, slave = pty.openpty()
                    self.addCleanup(os.close, master)
                    self.addCleanup(os.close, slave)
                    with subprocess.Popen([exe], stdin=slave, stderr=subprocess.PIPE,
                                          bufsize=0) as proc:
                        try:
                            self.assertTrue(select.select([proc.stderr], [], [], 5)[0])
                            self.assertEqual(proc.stderr.readline(), b"PC READY\n")
                            os.write(master, prefix)
                            time.sleep(0.5)
                            os.write(master, b"2q")
                            _, log = proc.communicate(timeout=5)
                        finally:
                            if proc.poll() is None:
                                proc.kill()
                    self.assertEqual(proc.returncode, 0)
                    self.assertEqual(log.splitlines(), [
                        b"PC TEXT", b"PC HOME", b"PC TEXT", b"PC TASKS", b"PC STOP"])

    def test_static_build_and_terminal_restart(self):
        import os
        import pty
        import select
        import termios

        with tempfile.TemporaryDirectory() as directory:
            build(directory, "guest", '#include "guest.c"\n', static=True)
            exe = build(directory, "terminal", TERMINAL, static=True)
            master, slave = pty.openpty()
            self.addCleanup(os.close, master)
            self.addCleanup(os.close, slave)
            saved = termios.tcgetattr(slave)
            for _ in range(2):
                with subprocess.Popen([exe], stdin=slave, stderr=subprocess.PIPE,
                                      bufsize=0) as proc:
                    try:
                        self.assertTrue(select.select([proc.stderr], [], [], 5)[0])
                        self.assertEqual(proc.stderr.readline(), b"PC READY\n")
                        self.assertFalse(termios.tcgetattr(slave)[3] &
                                         (termios.ICANON | termios.ECHO))
                        os.write(master, b"\x1b[17~1231q")
                        _, log = proc.communicate(timeout=5)
                    finally:
                        if proc.poll() is None:
                            proc.kill()
                self.assertEqual(proc.returncode, 0)
                self.assertEqual(termios.tcgetattr(slave), saved)
                lines = log.decode("ascii").splitlines()
                self.assertEqual(lines[::2], ["PC TEXT"] * 5 + ["PC STOP"])
                self.assertEqual(lines[3], lines[-2])
                self.assertRegex(lines[3], r"^PC DEVICE id=1 ms=\d+ total=[1-9]\d* available=\d+$")
                self.assertIn("PC TASKS", lines)
                self.assertIn("PC SERVICES", lines)
                self.assertEqual(lines[-1], "PC STOP")
                screen = b""
                while select.select([master], [], [], 0)[0]:
                    screen += os.read(master, 4096)
                self.assertRegex(screen, rb"Online CPUs [1-9]\d*")
                self.assertRegex(screen, rb"Visible processes [1-9]\d*")
                self.assertIn(b"Operator console running", screen)


if __name__ == "__main__":
    unittest.main()
