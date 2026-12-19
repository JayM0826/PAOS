"""Exercise the native session and inspect cross-built images.
宿主验证串口状态机并检查交叉编译的镜像。实际仿真启动另验。
"""
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
WINDOWS = sys.platform == "win32"
HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include "session.h"

static uint8_t receive(void)
{
    int c = getchar();
    if (c == EOF) exit(3);
    return (uint8_t)c;
}

static void send(const char *s)
{
    if (fputs(s, stdout) == EOF) exit(4);
}

int main(void)
{
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    enum status value = session(receive, send);
    fputs(value == BLANK ? "BLANK" : value == NORMAL ? "NORMAL" : "LOW", stderr);
    return 0;
}
"""


class Session(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.programs = {}
        for trimmed in (False, True):
            exe = Path(temp.name) / ("trimmed" if trimmed else "full")
            if WINDOWS:
                exe = exe.with_suffix(".exe")
            flags = ["-DOMIT_DIAGNOSTICS"] if trimmed else []
            subprocess.run(["clang", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                            *flags, "-I", HERE, "-x", "c", "-", "-o", exe],
                           input=HARNESS, text=True, cwd=temp.name, check=True, timeout=60)
            cls.programs[trimmed] = exe

    def check(self, request, replies, final):
        for trimmed, exe in self.programs.items():
            with self.subTest(trimmed=trimmed):
                proc = subprocess.run([exe], input=request, capture_output=True, timeout=10)
                self.assertEqual(proc.returncode, 3 if final is None else 0)
                self.assertEqual(proc.stderr, final or b"")
                version = b"DENIED" if trimmed else b"INFO PAOS-MICRO 1"
                self.assertEqual(proc.stdout, b"READY MICRO\n" + replies.replace(b"{version}", version))

    def test_one_value_per_boot_and_optional_diagnostics(self):
        for first, second in ((b"NORMAL", b"LOW"), (b"LOW", b"NORMAL")):
            show = b"SHOW 1 " + first + b"\n"
            self.check(b"VERSION\n" + show * 2 + b"SHOW 1 " + second + b"\nVERSION\nSTOP\n",
                       b"{version}\nACK 1 " + first + b"\nDENIED\nDENIED\n{version}\nBYE MICRO\n", first)

    def test_stop_is_terminal_even_before_show(self):
        self.check(b"STOP\nSHOW 1 LOW\nVERSION\nSTOP\n", b"BYE MICRO\n", b"BLANK")

    def test_partial_frame_does_not_dispatch(self):
        for frame in (b"SHOW 1 LOW", b"SHOW 1 NORMAL", b"STOP", b"VERSION", b"x" * 128):
            self.check(frame, b"", None)

    def test_denial_resynchronizes_only_after_lf(self):
        frames = [b"", b"SHOW 01 LOW", b"SHOW 2 LOW", b"SHOW 1 low", b"SHOW 1 LOW ",
                  b"SHOW 1 LOW\r", b" SHOW 1 LOW", b"SHOW 1 LOW\0", b"STOP\0X", b"VERSION\r",
                  b"SHOW 1 NORMALX", b"x" * 65536 + b"SHOW 1 LOW", b"X" * 13 + b"STOP"]
        frames.extend(b"SHOW 1 LOW" + bytes([c]) for c in range(256) if c != 10)
        self.check(b"\n".join(frames) + b"\nSHOW 1 NORMAL\nSTOP\n",
                   b"DENIED\n" * len(frames) + b"ACK 1 NORMAL\nBYE MICRO\n", b"NORMAL")


class Build(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.bash = Path(shutil.which("git")).parents[1] / "bin/bash.exe" if WINDOWS else "bash"
        self.out = self.root / "empty out"
        self.out.mkdir()
        self.path = subprocess.check_output([self.bash, "-c", "pwd -P"], cwd=self.out,
                                            text=True, timeout=10).strip()

    def build(self, *args):
        return subprocess.run([self.bash, "build.sh", *args], cwd=HERE, timeout=60,
                              capture_output=True, text=True)

    def test_invalid_outputs_and_options_preserve_existing_files(self):
        for args in ((), ("relative",), (self.path + "/missing",), (self.path, "--unknown"),
                     (self.path, "--omit-diagnostics", "--omit-diagnostics")):
            self.assertEqual(self.build(*args).returncode, 2)
        self.assertEqual(list(self.out.iterdir()), [])
        if not WINDOWS:
            alias = self.root / "alias"
            alias.symlink_to(self.out, target_is_directory=True)
            self.assertEqual(self.build(alias).returncode, 2)
        for name in (".hidden", "indicator.elf"):
            existing = self.out / name
            existing.write_bytes(b"keep")
            self.assertEqual(self.build(self.path).returncode, 2)
            self.assertEqual(list(self.out.iterdir()), [existing])
            self.assertEqual(existing.read_bytes(), b"keep")
            existing.unlink()

    def image(self, *flags):
        proc = self.build(self.path, *flags)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        elf = self.out / "indicator.elf"
        self.assertEqual(list(self.out.iterdir()), [elf])
        data = elf.read_bytes()
        elf.unlink()
        return data

    def check_vectors(self, data):
        self.assertEqual(data[:7], b"\x7fELF\x01\x01\x01")
        kind, machine, version, entry, phoff = struct.unpack_from("<HHIII", data, 16)
        self.assertEqual((kind, machine, version, entry & 1), (2, 40, 1, 1))
        stride, count = struct.unpack_from("<HH", data, 42)
        vectors = None
        executable = False
        for index in range(count):
            typ, offset, addr, phys, size, mem, flags, _ = struct.unpack_from(
                "<8I", data, phoff + index * stride)
            self.assertNotIn(typ, (2, 3))  # No dynamic linking or interpreter. / 无动态链接或解释器。
            if typ != 1:
                continue
            self.assertEqual((addr, size), (phys, mem))
            self.assertLessEqual(offset + size, len(data))
            self.assertLessEqual(addr + size, 65536)
            if addr == 0:
                self.assertGreaterEqual(size, 192)
                vectors = struct.unpack_from("<II", data, offset)
            if flags & 1 and addr <= entry - 1 < addr + size:
                executable = True
        self.assertEqual(vectors, (0x20004000, entry))
        self.assertTrue(executable)

    def test_reproducible_arm_and_trimmed_literals(self):
        for flags in ([], ["--omit-diagnostics"]):
            with self.subTest(flags=flags):
                data = self.image(*flags)
                self.assertEqual(self.image(*flags), data)
                self.check_vectors(data)
                for literal in (b"VERSION", b"INFO PAOS-MICRO 1"):
                    self.assertEqual(literal in data, not flags)
                for required in (b"READY MICRO\n", b"DENIED\n", b"BYE MICRO\n",
                                 b"ACK 1 LOW\n", b"ACK 1 NORMAL\n"):
                    self.assertIn(required, data)


if __name__ == "__main__":
    unittest.main()
