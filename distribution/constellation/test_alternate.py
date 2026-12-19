"""Batch 35 · ADR-032 · Replace the viewer while retaining one service and one run.
第 35 批 · 同一服务、同一次运行，在图形和文本界面间切换。仅限主机进程实验。
"""

import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
GCC = shutil.which("gcc")
FLAGS = ["-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror"]
READY = b"READY\n"
IDLE = b"Edge memory | ready\n"
BUSY = b"Edge memory | task 1 pending\n"


def summary(total, available, pressure, *, complete=False):
    task = "task 1 complete" if complete else "task 1"
    return f"Edge memory | {task} | {available} of {total} KiB available | {pressure}\n".encode()


# The POSIX executable uses the same pipe numbers as the graphical panel.
# POSIX 下重映射标准管道，沿用图形面板的描述符编号。
LAUNCH = """
import os, sys
for fd in range(3):
    os.dup2(fd, fd + 3)
os.execve(sys.argv[1], sys.argv[1:], {})
"""


@unittest.skipUnless(GCC, "gcc required")
class Alternate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        binary = root / ("alternate.exe" if os.name == "nt" else "alternate")
        subprocess.run([GCC, *FLAGS, HERE / "alternate.c", "-o", binary], check=True, timeout=60)
        cls.cmd = [binary] if os.name == "nt" else [sys.executable, "-I", "-c", LAUNCH, binary]

    def check(self, data, status=1, ack=b"", text=b""):
        child = subprocess.run(self.cmd, input=data, capture_output=True, timeout=5)
        self.assertEqual((child.returncode, child.stdout, child.stderr), (status, ack, text))

    def test_frames_and_direct_reattachment(self):
        self.check(b"IDLE\nBUSY 1\n", 0, READY * 2, IDLE + BUSY)
        self.check(b"BUSY 1\n", 0, READY, BUSY)
        for total, available, pressure in [(1, 0, "LOW"), (101, 20, "LOW"),
                                            (100, 20, "NORMAL"), (16777216, 16777216, "NORMAL")]:
            frame = f"DONE 1 {total} {available} {pressure}\n".encode()
            self.check(frame, 0, READY, summary(total, available, pressure))

    def test_open_panel_completes_once(self):
        result = b"DONE 1 100 20 NORMAL\n"
        text = summary(100, 20, "NORMAL", complete=True)
        self.check(b"IDLE\nBUSY 1\n" + result, 0, READY * 3, IDLE + BUSY + text)
        self.check(b"BUSY 1\n" + result, 0, READY * 2, BUSY + text)
        for extra in (result, b"DONE 1 100 19 LOW\n", b"BUSY 1\n", b"IDLE\n"):
            self.check(b"BUSY 1\n" + result + extra, 1, READY * 2, BUSY + text)

    def test_no_output_for_invalid_or_incomplete_frames(self):
        for frame in [b"", b"\n", b"IDLE", b"IDLE\0\n", b"IDLE\r\n", b"\xff\n",
                      b"A" * 64 + b"\n", b"REQUEST 1\n", b"READY\n", b"BUSY 2\n",
                      b"DONE 2 1 0 LOW\n", b"DONE 1 0 0 LOW\n", b"DONE 1 01 1 NORMAL\n",
                      b"DONE 1 1 00 LOW\n", b"DONE 1 1 2 NORMAL\n", b"DONE 1 1 +0 LOW\n",
                      b"DONE 1 16777217 0 LOW\n", b"DONE 1 4294967297 0 LOW\n",
                      b"DONE 1 5 1 LOW\n", b"DONE 1 6 1 NORMAL\n", b"DONE 1 1 0 LOW \n"]:
            with self.subTest(frame=frame):
                self.check(frame)

    def test_duplicate_or_out_of_order_frames_are_never_acknowledged(self):
        self.check(b"IDLE\nIDLE\n", 1, READY, IDLE)
        self.check(b"IDLE\nDONE 1 5 1 NORMAL\n", 1, READY, IDLE)
        self.check(b"BUSY 1\nIDLE\n", 1, READY, BUSY)
        self.check(b"BUSY 1\nDONE 2 5 1 NORMAL\n", 1, READY, BUSY)
        self.check(b"BUSY 1\nDONE 1 5 1 LOW\n", 1, READY, BUSY)
        self.check(b"BUSY 1\nBUSY 1\n", 1, READY, BUSY)
        self.check(b"DONE 1 5 1 NORMAL\nIDLE\n", 1, READY, summary(5, 1, "NORMAL"))

    def test_reject_file_output_and_arguments(self):
        with tempfile.TemporaryFile() as output:
            child = subprocess.run(self.cmd, input=b"IDLE\n", stdout=subprocess.PIPE,
                                   stderr=output, timeout=5)
            self.assertEqual((child.returncode, child.stdout, output.tell()), (1, b"", 0))
        child = subprocess.run([*self.cmd, "extra"], input=b"IDLE\n", capture_output=True, timeout=5)
        self.assertEqual((child.returncode, child.stdout, child.stderr), (1, b"", b""))


# Use the real parser, rasterizer and ACK loop with a private surface instead of a device.
# 沿用实际解析器、绘制与回执循环，只把显示设备替换为匿名缓冲。
GRAPHICS = r"""
#define main device_main
#include "panel.c"
#undef main
int main(void)
{
    size_t bytes = W * H * 4;
    void *p = mmap(NULL, bytes, PROT_WRITE, MAP_SHARED, FB, 0);
    if (p == MAP_FAILED) return 2;
    struct display screen = {p, W, H, W * 4, 4};
    int status = serve(&screen);
    return munmap(p, bytes) ? 2 : status;
}
"""


@unittest.skipUnless(sys.platform == "linux" and GCC, "Linux controller and PTY required")
class Replacement(unittest.TestCase):
    def controller(self):
        if __package__:
            from . import test_desktop
        else:
            import test_desktop
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        test_desktop.build(root / "desktop", test_desktop.CONTROLLER)
        subprocess.run([GCC, *FLAGS, "-DALTERNATE_MOCK_SCREEN", HERE / "alternate.c",
                        "-o", root / "text"], check=True, timeout=60)
        desktop = test_desktop.Desktop()
        desktop.root = root
        self.addCleanup(desktop.doCleanups)
        return desktop

    def test_text_completes_without_detach(self):
        desktop = self.controller()
        os.link(desktop.root / "text", desktop.root / "panel")
        desktop.launch(screen_bytes=1024 * 768 * 4)
        panel = desktop.expect("READY DESKTOP", IDLE.ljust(96, b"\0"))
        desktop.key(b"s")
        self.assertEqual(desktop.expect("REQUEST 1", BUSY.ljust(96, b"\0")), panel)
        os.write(desktop.uart, b"RESULT 1 100 20 NORMAL\n")
        text = summary(100, 20, "NORMAL", complete=True).ljust(96, b"\0")
        self.assertEqual(desktop.expect("STORED 1", text), panel)
        desktop.key(b"sq")
        desktop.expect("BYE DESKTOP")
        self.assertEqual(desktop.node.wait(timeout=5), 0)
        self.assertFalse(Path(f"/proc/{panel}").exists())
        self.assertFalse(desktop.pending or select.select([desktop.uart], [], [], 0)[0])

    def test_graphics_to_text_to_graphics_without_resubmission(self):
        if __package__:
            from . import test_panel
        else:
            import test_panel
        from PIL import Image

        desktop = self.controller()
        root = desktop.root
        subprocess.run([sys.executable, "-B", HERE.parent / "pc/font.py", root / "font.h"],
                       check=True, timeout=60)
        subprocess.run([GCC, *FLAGS, "-I", HERE, "-I", root, "-x", "c", "-", "-o", root / "gui"],
                       input=GRAPHICS.encode(), check=True, timeout=60)

        def choose(name):
            os.link(root / name, root / "next")
            os.replace(root / "next", root / "panel")

        choose("gui")
        desktop.launch(screen_bytes=1024 * 768 * 4)

        def graphical(event, *expected):
            tag, owner, child = desktop.line().split()
            self.assertEqual((tag, owner, desktop.line()), ("PANEL", str(desktop.node.pid), event))
            self.assertTrue(os.path.samefile(f"/proc/{int(child)}/exe", root / "gui"))
            pixels = os.pread(desktop.screen, desktop.screen_bytes, 0)
            image = Image.frombytes("RGB", (1024, 768), pixels, "raw", "BGRX")
            test_panel.verify_frame(image, *expected)
            return int(child)

        original = graphical("READY DESKTOP", "ready")
        desktop.key(b"s")
        self.assertEqual(graphical("REQUEST 1", "pending"), original)
        desktop.key(b"x")
        desktop.expect("DETACHED 1")
        self.assertFalse(Path(f"/proc/{original}").exists())
        os.write(desktop.uart, b"RESULT 1 100 19 LOW\n")
        desktop.expect("STORED 1")

        choose("text")
        os.lseek(desktop.screen, 4095, os.SEEK_SET)
        desktop.key(b"r")
        event = "RESTORED 1 100 19 LOW"
        text_pid = desktop.expect(event, summary(100, 19, "LOW").ljust(96, b"\0"))
        self.assertTrue(os.path.samefile(f"/proc/{text_pid}/exe", root / "text"))
        choose("gui")
        desktop.key(b"xsr")
        restored = graphical(event, "restored", 100, 19, "LOW")
        self.assertFalse(Path(f"/proc/{text_pid}").exists())
        desktop.key(b"q")
        desktop.expect("BYE DESKTOP")
        self.assertEqual(desktop.node.wait(timeout=5), 0)
        self.assertFalse(Path(f"/proc/{restored}").exists())
        self.assertFalse(desktop.pending or select.select([desktop.uart], [], [], 0)[0])


if __name__ == "__main__":
    unittest.main()
