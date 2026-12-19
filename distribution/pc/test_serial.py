"""Optional PC diagnostics / 串口诊断不可中断本地会话。"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .test_guest import build
else:
    from test_guest import build


PC = Path(__file__).resolve().parent


class SerialDiagnostics(unittest.TestCase):
    def test_pid_one_redirects(self):
        # Exercise only the redirects. Never run init or access a hardware device.
        # 仅运行重定向片段，不执行初始化或接触硬件设备。
        if sys.platform == "win32":
            git = shutil.which("git")
            if not git:
                self.skipTest("requires Git Bash")
            shell = [Path(git).parent.parent / "bin" / "bash.exe"]
            if not shell[0].is_file():
                self.skipTest("requires Git Bash")
        elif shutil.which("busybox"):
            shell = ["busybox", "sh"]
        else:
            shell = ["/bin/sh"]
        init = (PC / "init.sh").read_text(encoding="utf-8")
        redirects = init[init.index("exec </dev/null"):init.index("/busybox mount -t proc")]
        self.assertIn("[ -c /dev/ttyS0 ]", redirects)
        self.assertIn("[ ! -L /dev/ttyS0 ]", redirects)
        for scenario in ("missing", "regular", "unopenable", "working"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as tmp:
                port = Path(tmp) / "port"
                script = redirects.replace("/dev/ttyS0", "port").replace(">/dev/null", ">sink")
                if scenario == "unopenable":
                    # A directory passes the substituted check but fails open.
                    # 用目录模拟通过节点检查后仍无法写入的串口。
                    port.mkdir()
                    script = script.replace("[ -c port ]", "[ -d port ]")
                elif scenario == "working":
                    port.touch()
                    script = script.replace("[ -c port ]", "[ -f port ]")
                elif scenario == "regular":
                    port.write_bytes(b"keep")
                script += 'echo out\necho err >&2\necho continued >next\n'
                result = subprocess.run([*shell, "-uc", script], cwd=tmp, check=True,
                                        capture_output=True, timeout=10)
                self.assertEqual((result.stdout, result.stderr), (b"", b""))
                self.assertTrue((Path(tmp) / "next").is_file())
                sink = (Path(tmp) / "sink").read_text()
                if scenario == "working":
                    self.assertEqual(port.read_text(), "out\nerr\n")
                    self.assertEqual(sink, "")
                else:
                    self.assertTrue(sink.endswith("out\nerr\n"))
                    if scenario == "missing":
                        self.assertFalse(port.exists())
                    if scenario == "regular":
                        self.assertEqual(port.read_bytes(), b"keep")

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_guest_log_selection(self):
        # Stub device calls only. Compile the production helper unchanged.
        # 只替换设备调用，原样编译来宾程序的日志选择代码。
        guest = (PC / "guest.c").read_text(encoding="utf-8")
        self.assertIn("int serial = open_log(flags);", guest)
        helper = guest[guest.index("static int open_log("):guest.index("int main(void)")]
        fixture = r"""
#include <assert.h>
#include <string.h>
struct stat { int st_mode; };
#define S_ISCHR(mode) ((mode) == 1)
#define O_WRONLY 1
static int mode, uart, sink, attempts;
static int sent, closed;
static int write(int fd, const char *data, int size)
{
    assert(fd == uart && size == 1 && *data == '\n');
    return sent;
}
static int close(int fd)
{
    assert(fd == uart);
    return ++closed, 0;
}
static int lstat(const char *name, struct stat *st)
{
    assert(!strcmp(name, "/dev/ttyS0"));
    st->st_mode = mode;
    return mode < 0 ? -1 : 0;
}
static int open(const char *name, int flags)
{
    assert(flags == 15);
    if (!strcmp(name, "/dev/ttyS0")) {
        ++attempts;
        return uart;
    }
    assert(!strcmp(name, "/dev/null"));
    return sink;
}
""" + helper + r"""
int main(void)
{
    sink = 8;
    mode = -1;
    assert(open_log(14) == sink && !attempts);
    mode = 0;
    assert(open_log(14) == sink && !attempts);
    mode = 1;
    uart = -1;
    assert(open_log(14) == sink && attempts == 1);
    sink = -1;
    assert(open_log(14) == -1);
    uart = 7;
    sink = 8;
    sent = -1;
    assert(open_log(14) == sink && closed == 1);
    sent = 1;
    assert(open_log(14) == uart && closed == 1);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([build(tmp, "serial", fixture)], timeout=10, check=True)
