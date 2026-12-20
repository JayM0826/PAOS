"""Linux worker integration and fault injection. / Linux 进程联验与故障注入。"""
import os
from pathlib import Path
import random
import select
import signal
from statistics import median
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from . import worker


_HERE = Path(__file__).resolve().parent
_CC = ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
# This test binary invokes the production filter without adding worker options.
# 测试程序直接调用生产过滤器，服务本身不增加任何测试选项。
_PROBE = r"""
#define main production_main
#include "worker.c"
#undef main
#include <fcntl.h>
#include <sys/socket.h>

int main(int argc, char **argv)
{
    char c = 0;
    if (argc != 2 || isolate())
        _exit(2);
    switch (argv[1][0]) {
    case 'f': open("/dev/null", O_RDONLY); break;
    case 's': socket(AF_INET, SOCK_STREAM, 0); break;
    case 'p': syscall(SYS_getpid); break;
    case 'r': read(1, &c, 1); break;
    case 'w': write(0, &c, 1); break;
    case 'e': write(2, &c, 1); break;
    case 'l':
        if (write(1, &c, 1) == 1 && read(0, &c, 1) == 0)
            _exit(0);
    }
    _exit(3);
}
"""


def _compile(path, source):
    subprocess.run([*_CC, "-I", _HERE, "-x", "c", "-", "-o", path],
                   input=source.encode(), check=True, timeout=30)
    path.chmod(0o700)


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(cls.enterClassContext(tempfile.TemporaryDirectory())).resolve()
        cls.binary = root / "worker"
        cls.probe = root / "probe"
        _compile(cls.binary, '#include "worker.c"')
        _compile(cls.probe, _PROBE)

    def test_medians(self):
        rng = random.Random(68)
        cases = [[0], [1_000_000], [2, 2, 9], [1_000_000, 0, 1], list(range(30, -1, -1))]
        cases.extend([rng.randrange(1_000_001) for _ in range(n)] for n in range(1, 32, 2))
        for samples in cases:
            original = samples.copy()
            self.assertEqual(worker.run(self.binary, samples), median(original))
            self.assertEqual(samples, original)

    def test_reject_before_launch(self):
        with patch.object(subprocess, "Popen") as launch:
            for values in ([], [1, 2], [0] * 33, [-1], [1_000_001], [True], [1.0],
                           ["7"], (1,), None):
                with self.assertRaises(RuntimeError):
                    worker.run(self.binary, values)
            for timeout in (True, "1", 0, -1, 4, float("nan"), float("inf")):
                with self.assertRaises(RuntimeError):
                    worker.run(self.binary, [1], timeout=timeout)
            with tempfile.TemporaryDirectory() as tmp:
                unsafe = Path(tmp) / "worker"
                unsafe.symlink_to(self.binary)
                for path in (Path("worker"), self.probe, unsafe):
                    with self.assertRaises(RuntimeError):
                        worker.run(path, [1])
                unsafe.unlink()
                unsafe.write_text("#!/bin/sh\nexit 0\n")
                unsafe.chmod(0o700)
                with self.assertRaises(RuntimeError):
                    worker.run(unsafe, [1])
                unsafe.write_bytes(self.binary.read_bytes())
                unsafe.chmod(0o722)
                with self.assertRaises(RuntimeError):
                    worker.run(unsafe, [1])
            launch.assert_not_called()

    def test_worker_validates_raw_pipe(self):
        for raw in (b"", b"\0" * 3, b"\0" * 5, b"\0" * 8, b"\0" * 128, b"\0" * 132,
                    struct.pack("<I", 1_000_001), b"\xff" * 4):
            proc = subprocess.run([self.binary], input=raw, capture_output=True, env={}, timeout=3)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (1, b"", b""))
        with tempfile.TemporaryFile() as stream:
            stream.write(b"\0" * 4)
            stream.seek(0)
            proc = subprocess.run([self.binary], stdin=stream, capture_output=True, env={}, timeout=3)
            self.assertEqual((proc.returncode, proc.stdout), (1, b""))

    def test_kernel_denies_access(self):
        for action in ("file", "socket", "pid", "read_stdout", "write_stdin", "error_fd"):
            with self.subTest(action=action):
                proc = subprocess.run([self.probe, action], input=b"", capture_output=True,
                                      env={}, timeout=3)
                self.assertEqual((proc.returncode, proc.stdout), (-signal.SIGSYS, b""))

    def test_live_kernel_limits(self):
        with subprocess.Popen([self.probe, "limits"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, env={}) as proc:
            try:
                self.assertTrue(select.select([proc.stdout], [], [], 3)[0])
                self.assertEqual(proc.stdout.read(1), b"\0")
                directory = Path("/proc") / str(proc.pid)
                status = (directory / "status").read_text()
                self.assertIn("NoNewPrivs:\t1\n", status)
                self.assertIn("Seccomp:\t2\n", status)
                limits = (directory / "limits").read_text()
                for name, limit in (("cpu time", 1), ("file size", 0), ("core file size", 0),
                                    ("processes", 0), ("open files", 2), ("address space", 16 << 20)):
                    self.assertRegex(limits, rf"(?m)^Max {name}\s+{limit}\s+{limit}\s")
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=3), 0)
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_failures_reaped(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp).resolve() / "worker"
            for fault, code in (
                ("crash", "raise(SIGKILL);"),
                ("timeout", "sleep(10);"),
                ("extra", 'write(1, "12345", 5);'),
                ("short", 'write(1, "123", 3);'),
                ("wrong rank", "unsigned x = 1; write(1, &x, 4);"),
                ("bad exit", "unsigned x = 2; write(1, &x, 4); return 1;"),
            ):
                with self.subTest(fault=fault):
                    _compile(binary, "#include <signal.h>\n#include <unistd.h>\n"
                             "int main(void) { char data[12]; "
                             "if (read(0, data, sizeof data) != sizeof data) return 2; "
                             + code + " return 0; }")
                    started = []
                    launch = subprocess.Popen

                    def track(*args, **kwargs):
                        started.append(launch(*args, **kwargs))
                        return started[-1]

                    with patch.object(subprocess, "Popen", track):
                        with self.assertRaises(RuntimeError) as err:
                            worker.run(binary, [1, 2, 3], timeout=0.2 if fault == "timeout" else 3)
                    self.assertEqual(len(started), 1)
                    child = started[0]
                    if fault == "timeout":
                        self.assertEqual(str(err.exception), "worker timeout")
                        self.assertEqual(child.returncode, -signal.SIGKILL)
                    elif fault == "crash":
                        self.assertEqual(child.returncode, -signal.SIGKILL)
                    elif fault == "bad exit":
                        self.assertEqual(child.returncode, 1)
                    else:
                        self.assertEqual(child.returncode, 0)
                        self.assertEqual(str(err.exception), "incorrect worker result"
                                         if fault == "wrong rank" else "invalid worker reply")
                    with self.assertRaises(ChildProcessError):
                        os.waitpid(child.pid, os.WNOHANG)
