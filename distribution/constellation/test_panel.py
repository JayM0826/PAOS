"""PAOS Desktop panel and QEMU screenshot assertions. / 桌面面板及 QEMU 截图断言。

Batch 34–35 · ADR-032 · REQ-003/091–093 · WP-053A
Ready → S → pending → X → detached → R → restored → Q.
Ready → S → pending → complete → Q.
Tests here cover the viewer and its pixels. VM startup and process lifecycle
are verified by the host runner. / 此处验证显示和像素，启动与进程生命周期由宿主验证。
"""

import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

FONT = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
W, H = 1024, 768


def verify_frame(image, phase, total=0, available=0, pressure=None):
    """Check live text against the relayed sample. / 以转发样本复核画面文字。"""
    from PIL import Image, ImageFont

    w, h = image.size
    if not (800 <= w <= 1920 and 600 <= h <= 1080):
        raise ValueError("unexpected framebuffer size")
    if phase not in ("ready", "pending", "restored", "complete"):
        raise ValueError("unknown panel phase")
    done = phase in ("restored", "complete")
    busy = phase == "pending"
    if type(total) is not int or type(available) is not int:
        raise ValueError("non-integer memory sample")
    if done:
        if not 0 <= available <= total <= 16777216 or not total:
            raise ValueError("invalid memory sample")
        low = available * 100 < total * 20
        if pressure != ("LOW" if low else "NORMAL"):
            raise ValueError("invalid memory analysis")
    elif total or available or pressure is not None:
        raise ValueError("premature memory result")

    # Rebuild each run from the original font, independent of the C atlas.
    # 独立读取原始字体，验证字形及其周边留白，避免错误数字或旧帧残留。
    faces = {n: ImageFont.truetype(FONT, n, layout_engine=ImageFont.Layout.BASIC)
             for n in (18, 26, 36, 39)}
    mask = Image.new("L", (W, H))
    boxes = []

    def line(x, y, size, value, start=None, end=None):
        face = faces[size]
        boxes.append((x-3 if start is None else start, y-size, end, y+size//4+1))
        for char in value:
            glyph, (dx, dy) = face.getmask2(char, mode="L", anchor="ls")
            if glyph.size[0] and glyph.size[1]:
                alpha = Image.frombytes("L", glyph.size, bytes(glyph))
                mask.paste(255, (x+dx, y+dy), alpha)
            x += round(face.getlength(char))

    line(98, 50, 26, "PAOS", end=185)
    line(48, 150, 39, "Edge memory", end=526)
    line(648, 144, 26, "Task 1" if done or busy else "", end=772)
    line(834, 142, 26, phase.capitalize(), end=968)
    for x, name, job in [(148, "Desktop", "Request"), (474, "Edge", "Memory sample"),
                         (800, "Server", "Analysis")]:
        line(x, 254, 26, name, end=x+166)
        line(x, 284, 18, job, end=x+166)
    line(386, 424, 18, "Total / KiB", end=628)
    line(677, 424, 18, "Available / KiB", end=940)
    line(386, 472, 36, str(total) if done else "--", end=638)
    line(677, 472, 36, str(available) if done else "--", end=940)
    value = f"{available * 100 // total}%" if done else "--"
    width = sum(round(faces[39].getlength(c)) for c in value)
    line(195-width//2, 514, 39, value, 126, 264)
    if done:
        status = pressure
        advice = ("Defer new tasks until more memory is available." if low else
                  "Keep the current workload on Edge.")
    elif busy:
        status = "Awaiting sample"
        advice = "Wait here, or close with X and return with R."
    else:
        status = "No sample yet"
        advice = "Start a check to request a sample from Edge."
    line(386, 551, 26, status, end=936)
    line(386, 594, 18, advice, end=940)
    line(100, 738, 18, "Shut down" if done else "Close panel" if busy else "Start check",
         end=615)

    # Account for integer scaling and RGB565 quantization; ignore antialiasing edges.
    # 与访客相同的整数缩放；只比对确定的前景与背景，兼容 RGB565 量化。
    dw = min(w, h*4//3)
    dh = dw*3//4
    left, top = (w-dw)//2, (h-dh)//2
    expected = mask.load()
    screen = image.convert("RGB")
    pixels = screen.load()

    # Check flat interiors, clear of rounded edges and text. Allow one RGB565
    # step per channel. / 只检查纯色内部，避开文字与圆角，允许 RGB565 一级量化误差。
    accent = (0xffc672 if low else 0x57e1c5) if done else 0x83baff if busy else 0xadbed3
    for x0, y0, x1, y1, color in [
        (20, 100, 40, 160, 0x081321),     # Background / 背景
        (350, 25, 430, 59, 0x0c1b2c),     # Header / 顶栏
        (371, 370, 489, 387, 0x102338),   # Sample area / 采样区
        (97, 270, 101, 276, 0x83baff),    # Desktop / 桌面
        (420, 254, 430, 264, 0x57e1c5),   # Edge / 边缘节点
        (747, 246, 763, 249, 0xc1aaff),   # Server / 服务器
        (811, 130, 817, 136, accent),     # State / 当前状态
    ]:
        rgb = (color >> 16, color >> 8 & 255, color & 255)
        for y in range((y0*dh+H-1)//H, (y1*dh+H-1)//H):
            for x in range((x0*dw+W-1)//W, (x1*dw+W-1)//W):
                if any(abs(a-b) > 8 for a, b in zip(rgb, pixels[left+x, top+y])):
                    raise ValueError(f"wrong {phase} panel color at ({x+left}, {y+top})")

    for x0, y0, x1, y1 in boxes:
        for y in range((y0*dh+H-1)//H, (y1*dh+H-1)//H):
            sy = y*H//dh
            for x in range((x0*dw+W-1)//W, (x1*dw+W-1)//W):
                sx = x*W//dw
                alpha = expected[sx, sy]
                bright = max(pixels[left+x, top+y])
                if (alpha >= 208 and bright < 145) or (alpha <= 20 and bright > 112):
                    raise ValueError(f"wrong {phase} panel text at ({sx}, {sy})")


# A RAM surface with guarded row padding. / 带行间哨兵的内存帧缓冲。
FIXTURE = r"""
#define PANEL_FIXTURE
#include "panel.c"
#include <stdlib.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    if (argc != 4)
        return 2;
    unsigned w = atoi(argv[1]), h = atoi(argv[2]), b = atoi(argv[3]);
    if (w < 800 || w > 1920 || h < 600 || h > 1080 || (b != 2 && b != 4))
        return 2;
    unsigned stride = w*b + 13;
    unsigned char *surface = malloc(h*stride);
    if (!surface)
        return 2;
    memset(surface, 0x55, h*stride);
    struct display d = {surface, w, h, stride, b};
    struct stream input = {0};
    int ch;
    while ((ch = getchar()) != EOF) {
        int result = consume(&input, ch);
        if (result < 0)
            return 1;
        if (result)
            present(&d, 0);
    }
    if (input.n || input.task.stage == EMPTY)
        return 1;
    for (unsigned y = 0; y < h; ++y) {
        unsigned char *row = surface+y*stride;
        for (unsigned x = w*b; x < stride; ++x)
            if (row[x] != 0x55)
                return 2;
        if (fwrite(row, 1, w*b, stdout) != w*b)
            return 2;
    }
    present(&d, 1);
    for (unsigned i = 0; i < h*stride; ++i)
        if (surface[i] != (i%stride < w*b ? 0 : 0x55))
            return 2;
    free(surface);
    return 0;
}
"""


class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(__file__).resolve().parent
        spec = importlib.util.spec_from_file_location("pc_font", folder.parent/"pc"/"font.py")
        font = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(font)
        # Windows builds a local fixture only. QEMU checks always use the guest's font.
        # Windows 备用字体仅供本机测试，真实截图始终按镜像原字体核验。
        if sys.platform == "win32" and not Path(font.FONT).is_file():
            font.FONT = "C:/Windows/Fonts/msyh.ttc"
        if not shutil.which("gcc") or not Path(font.FONT).is_file():
            raise unittest.SkipTest("panel fixture requires GCC and a supported font")
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        work = Path(tmp.name)
        selected = patch.dict(globals(), FONT=font.FONT)
        selected.start()
        cls.addClassCleanup(selected.stop)
        font.generate(work / "font.h")
        cls.exe = work / "viewer.exe"
        subprocess.run(["gcc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O2",
                        "-I", str(folder), "-I", str(work), "-x", "c", "-",
                        "-o", str(cls.exe)], input=FIXTURE.encode(), check=True, timeout=90)

    def frame(self, message, size=(1024, 768), bpp=4):
        from PIL import Image

        data = subprocess.run([str(self.exe), *map(str, size), str(bpp)], input=message,
                              stdout=subprocess.PIPE, timeout=15, check=True).stdout
        return Image.frombytes("RGB", size, data, "raw", "BGRX" if bpp == 4 else "BGR;16")

    def test_request_and_restart(self):
        before = self.frame(b"IDLE\n")
        verify_frame(before, "ready")
        busy = self.frame(b"IDLE\nBUSY 1\n")
        verify_frame(busy, "pending")
        self.assertEqual(busy.tobytes(), self.frame(b"BUSY 1\n").tobytes())
        with self.assertRaises(ValueError):
            verify_frame(before, "pending")

    def test_completion_without_detaching(self):
        for initial in (b"IDLE\nBUSY 1\n", b"BUSY 1\n"):
            with self.subTest(initial=initial):
                finished = self.frame(initial + b"DONE 1 100 20 NORMAL\n")
                verify_frame(finished, "complete", 100, 20, "NORMAL")
                with self.assertRaises(ValueError):
                    verify_frame(finished, "restored", 100, 20, "NORMAL")
        restored = self.frame(b"DONE 1 100 20 NORMAL\n")
        with self.assertRaises(ValueError):
            verify_frame(restored, "complete", 100, 20, "NORMAL")

    def test_memory_boundaries(self):
        for t, a, pressure, size, bpp in [
            (100, 19, "LOW", (800, 600), 2),
            (100, 20, "NORMAL", (1024, 768), 4),
            (1, 0, "LOW", (1280, 800), 4),
            (16777216, 16777216, "NORMAL", (1920, 1080), 2),
        ]:
            with self.subTest(size=size):
                shot = self.frame(f"DONE 1 {t} {a} {pressure}\n".encode(), size, bpp)
                verify_frame(shot, "restored", t, a, pressure)
                if size[0]*3 > size[1]*4:
                    self.assertEqual(shot.getpixel((0, 0)), (0, 0, 0))

    def test_bad_screenshot_or_result(self):
        shot = self.frame(b"DONE 1 2048 600 NORMAL\n")
        for wrong in [(2048, 601, "NORMAL"), (2049, 600, "NORMAL"),
                      (2048, 600, "LOW"), (0, 0, "LOW"), (2048, 2049, "NORMAL")]:
            with self.assertRaises(ValueError):
                verify_frame(shot, "restored", *wrong)
        for region in [(648, 116, 772, 152), (386, 525, 936, 559),
                       (386, 573, 940, 601), (474, 224, 636, 291)]:
            edited = shot.copy()
            edited.paste("black", region)
            with self.assertRaises(ValueError):
                verify_frame(edited, "restored", 2048, 600, "NORMAL")

    def test_wrong_color_channels_or_status(self):
        from PIL import Image

        shot = self.frame(b"DONE 1 100 17 LOW\n")
        red, green, blue = shot.split()
        with self.assertRaisesRegex(ValueError, "panel color"):
            verify_frame(Image.merge("RGB", (blue, green, red)), "restored", 100, 17, "LOW")
        shot.paste("#57e1c5", (811, 130, 817, 136))
        with self.assertRaisesRegex(ValueError, "panel color"):
            verify_frame(shot, "restored", 100, 17, "LOW")

    def test_malformed_or_stale_updates(self):
        for packet in (b"", b"IDLE", b"\n", b"IDLE\r\n", b"IDLE\0\n", b"A"*64+b"\n",
                       b"BUSY 2\n", b"IDLE\nIDLE\n", b"BUSY 1\nIDLE\n",
                       b"IDLE\nDONE 1 100 20 NORMAL\n", b"BUSY 1\nBUSY 1\n",
                       b"BUSY 1\nDONE 2 100 20 NORMAL\n", b"BUSY 1\nDONE 1 100 20 LOW\n",
                       b"IDLE\nBUSY 1\nDONE 1 100 20 NORMAL\nDONE 1 100 20 NORMAL\n",
                       b"BUSY 1\nDONE 1 100 20 NORMAL\nBUSY 1\n",
                       b"DONE 1 100 20 NORMAL\nDONE 1 100 19 LOW\n",
                       b"DONE 1 0 0 LOW\n", b"DONE 1 2 3 NORMAL\n",
                       b"DONE 1 16777217 0 LOW\n", b"DONE 1 010 1 LOW\n",
                       b"DONE 1 5 1 LOW\n", b"DONE 1 5 0 NORMAL\n",
                       b"DONE 1 5 0 LOW \n", b"DONE 1 5 0 LOW\nIDLE\n"):
            with self.subTest(packet=packet):
                run = subprocess.run([str(self.exe), "800", "600", "4"], input=packet,
                                     stdout=subprocess.PIPE, timeout=10)
                self.assertEqual((run.returncode, run.stdout), (1, b""))


if __name__ == "__main__":
    unittest.main()
