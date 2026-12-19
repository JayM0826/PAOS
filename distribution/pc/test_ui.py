"""PC Live display tests / 访客图形界面测试。

Batch 24 · G1/G3/G5/G6 · WP-053A · REQ-010 · ADR-021/028/029
Demo / 演示: Home → Device → Tasks → Services → Confirm → Result → System (28).
Display only, no authority, boot or hardware tests. / 仅显示，不授权，不测试启动或硬件。
"""

import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("pc_font", HERE / "font.py")
font = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(font)


class Catalogue(unittest.TestCase):
    def test_translations(self):
        source = (HERE / "ui.c").read_text(encoding="utf-8")
        pairs = re.findall(r'TR\("([^"]+)", "([^"]+)"\)', source)
        self.assertEqual(len(pairs), source.count("TR(") - 1)
        for en, zh in pairs:
            if en != "L 中文":
                self.assertTrue(en.isascii(), en)
                self.assertRegex(zh, "[一-鿿]")
            self.assertEqual(re.findall(r"\b[A-Z0-4]\b", en),
                             re.findall(r"\b[A-Z0-4]\b", zh))
        for pair in [("Home", "主页"), ("Device", "设备"), ("Tasks", "任务"),
                     ("Services", "服务"), ("Snapshot ID", "快照编号"),
                     ("System", "系统"), ("System status", "系统状态"),
                     ("4   View system", "4   查看系统"),
                     ("X Restart UI", "X 重启界面"),
                     ("Q Power off", "Q 关机"),
                     ("Uptime / ms", "运行时间 / ms"), ("L 中文", "L English")]:
            self.assertIn(pair, pairs)

    def test_atlas_encoding_and_missing_glyph(self):
        class Mask(bytes):
            size = (1, 1)

        class Face:
            missing = None

            def getmask(self, char, mode):
                return Mask([99])

            def getmask2(self, char, mode, anchor):
                return Mask([99 if char == self.missing else 255]), (0, -1)

            def getlength(self, char):
                return 1

        face = Face()
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "font.h"
            font.write_atlas(target, lambda size: face)
            header = target.read_bytes()
            self.assertEqual(header.count(b'{"'), len(font.SIZES) * len(font.alphabet()))
            self.assertIn(br'"\xe4\xb8\xad"', header)
            self.assertNotIn(b"\r", header)
            face.missing = "中"
            with self.assertRaisesRegex(ValueError, "4E2D"):
                font.write_atlas(target, lambda size: face)

    def test_alphabet(self):
        chars = font.alphabet()
        self.assertEqual(chars, sorted(set(chars)))
        self.assertEqual(chars[:95], list(map(chr, range(32, 127))))
        self.assertTrue(set("内存快照编号运行时间任务服务确认取消本机会话命令已找到未秒派发每次开机限不退仅英文文本") <= set(chars))
        self.assertTrue(set("开机重启界面剩余次数不变关机") <= set(chars))
        self.assertTrue(set("系统状态受限账户非回环网络接口数块设备挂载交换项临时内存卷容量不可用重试") <= set(chars))
        self.assertLess(len(chars), 512)


# Substitute only framebuffer metadata. Exercise actual shared mapping and pixels.
# 仅模拟帧缓冲元数据，检查真实共享映射和像素。
HARNESS = r"""
#include <assert.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/fb.h>
#include <string.h>

static struct fb_fix_screeninfo fixed;
static struct fb_var_screeninfo mode;
static int info(int fd, unsigned long request, void *data)
{
    if (fd < 0) return -1;
    if (request == FBIOGET_FSCREENINFO)
        memcpy(data, &fixed, sizeof fixed);
    else if (request == FBIOGET_VSCREENINFO)
        memcpy(data, &mode, sizeof mode);
    else return -1;
    return 0;
}

#define ioctl info
#include "ui.c"

static void exercise(unsigned w, unsigned h)
{
    unsigned stride = (w + 16) * 4;
    unsigned n = stride * (h + 4);
    fixed = (struct fb_fix_screeninfo){
        .visual = FB_VISUAL_TRUECOLOR, .line_length = stride, .smem_len = n
    };
    mode = (struct fb_var_screeninfo){
        .xres = w, .yres = h, .xoffset = 3, .yoffset = 2,
        .xres_virtual = w + 6, .yres_virtual = h + 4, .bits_per_pixel = 32,
        .red = {16,8,0}, .green = {8,8,0}, .blue = {0,8,0}
    };
    FILE *file = tmpfile();
    assert(file);
    int fd = fileno(file);
    assert(ftruncate(fd, n) == 0);
    unsigned char *p = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    assert(p != MAP_FAILED);
    memset(p, 0xa5, n);
    unsigned char *saved = malloc(n);
    assert(saved);
    struct live_view v = {0};
    for (int page = HOME; page <= SYSTEM; ++page) {
        assert(pc_draw(fd, page, &v, 0) == 0);
        memcpy(saved, p, n);
        assert(pc_draw(fd, page, &v, 1) == 0);
        assert(memcmp(saved, p, n));
    }
    v = (struct live_view){.sample_id=17, .uptime_ms=4237, .total_kib=8192,
                           .available_kib=2048, .pid=125, .tasks=47, .model_present=1,
                           .cpus=2, .init_present=1};
    unsigned first = 2 * stride + 12;
    for (int zh = 0; zh <= 1; ++zh) {
        for (int page = HOME; page <= RESULT; ++page)
            assert(pc_draw(fd, page, &v, zh) == 0);
        memcpy(saved, p, n);
        unsigned start = first + ((h - (h >= 900 ? 840 : 560))/2 +
                                  (h >= 900 ? 322 : 215)) * stride;
        unsigned span = (h >= 900 ? 295 : 197) * stride;
        for (int page = DEVICE; page <= CONFIRM; page += 3) {
            assert(pc_draw(fd, page, &v, zh) == 0);
            assert(!memcmp(saved + start, p + start, span));
        }
        unsigned long long *fields[] = {&v.sample_id, &v.uptime_ms,
                                         &v.total_kib, &v.available_kib};
        for (int i = 0; i < 4; ++i) {
            ++*fields[i];
            assert(pc_draw(fd, RESULT, &v, zh) == 0);
            assert(memcmp(saved + start, p + start, span));
            --*fields[i];
        }
    }
    assert(*(uint32_t *)(p + first) == NAVY);
    unsigned teal = 0;
    for (unsigned i = 0; i < n; i += 4) {
        unsigned x = i % stride, y = i / stride;
        uint32_t pixel = *(uint32_t *)(p + i);
        if (y < 2 || y >= h + 2 || x < 12 || x >= 12 + w*4)
            assert(pixel == 0xa5a5a5a5);
        else if (pixel == TEAL)
            ++teal;
    }
    assert(teal > 5000);
    v.sample_id = v.uptime_ms = v.total_kib = v.available_kib = UINT64_MAX;
    assert(pc_draw(fd, DEVICE, &v, 1) == 0);
    memcpy(saved, p, n);
    assert(pc_draw(fd, HOME, NULL, 0) != 0);
    assert(pc_draw(fd, SYSTEM + 1, &v, 0) != 0);
    assert(pc_draw(-1, HOME, &v, 0) != 0);
#define BAD(field, value) do { unsigned old = field; field = value; \
    assert(pc_draw(fd, HOME, &v, 0) != 0); field = old; } while (0)
    BAD(mode.bits_per_pixel, 24);
    BAD(mode.red.offset, 0);
    BAD(mode.green.msb_right, 1);
    BAD(mode.xres, 799);
    BAD(mode.yres, 599);
    BAD(mode.xoffset, UINT32_MAX);
    BAD(mode.yoffset, UINT32_MAX);
    BAD(fixed.line_length, w * 4);
    BAD(fixed.smem_len, first + (h - 1)*stride + w*4 - 1);
    assert(!memcmp(saved, p, n));
    free(saved);
    assert(munmap(p, n) == 0);
    fclose(file);
}

int main(void)
{
    exercise(800, 600);
    exercise(1366, 768);
    exercise(1920, 1080);
    return 0;
}
"""


@unittest.skipUnless(sys.platform == "linux", "Linux fbdev and pinned font required")
class Framebuffer(unittest.TestCase):
    def test_render(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            font.generate(root / "font.h")
            (root / "render.c").write_text(HARNESS, encoding="ascii")
            subprocess.run(["gcc", "-std=gnu11", "-static", "-O2", "-Wall",
                            "-Wextra", "-Werror", "-DPAOS_GUI", "-DPAOS_QUERY",
                            "-I", str(root), "-I", str(HERE), "render.c",
                            "-o", "render"], cwd=root, check=True)
            subprocess.run([str(root / "render")], cwd=root, check=True, timeout=30)


SYSTEM_FRAMES = r"""
#include "ui.c"
#include <assert.h>

_Static_assert(HOME == 0 && DEVICE == 1 && TASKS == 2 && SERVICES == 3 &&
               CONFIRM == 4 && RESULT == 5 && SYSTEM == 6, "page order");

int main(void)
{
    FILE *out = fopen("frames.bin", "wb");
    assert(out);
    for (int scale = 2; scale <= 3; ++scale) {
        int w = 400 * scale, h = 300 * scale;
        struct canvas c = {.width=w, .height=h, .scale=scale,
                           .left=12*scale, .top=10*scale, .pixels=calloc((size_t)w*h, 4)};
        assert(c.pixels);
        for (int zh = 0; zh <= 1; ++zh) {
            struct live_view v = {.system_valid=1, .interfaces=2, .mounts=3,
                                  .swaps=4, .state_kib=65536};
            const enum page pages[] = {HOME, CONFIRM, SYSTEM, SYSTEM, SYSTEM, SYSTEM};
            for (int i = 0; i < 6; ++i) {
                if (i == 3) { v.system_valid = 0; v.state_kib = UINT64_MAX; }
                if (i == 4) v = (struct live_view){0};
                if (i == 5) v.system_valid = 1;
                compose(&c, pages[i], &v, zh);
                assert(!c.failed);
                assert(fwrite(c.pixels, 4, (size_t)w*h, out) == (size_t)w*h);
            }
        }
        free(c.pixels);
    }
    return fclose(out);
}
"""


class SystemPage(unittest.TestCase):
    def test_native_bilingual_status_and_unavailable(self):
        # Use the same pixel oracle as the VM. / 与虚拟机共用像素校验。
        from PIL import Image
        with patch.object(sys, "path", [str(HERE), *sys.path]):
            import visual

        face = Path(r"C:\Windows\Fonts\msyh.ttc") if sys.platform == "win32" else Path(font.FONT)
        if not face.is_file() or not shutil.which("gcc"):
            self.skipTest("local font and GCC required")
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, {"font": font}), \
                patch.object(font, "FONT", str(face)):
            root = Path(folder)
            font.generate(root / "font.h")
            exe = root / ("frames.exe" if sys.platform == "win32" else "frames")
            subprocess.run(["gcc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O2",
                            "-DPAOS_GUI", "-DPAOS_QUERY", "-I", folder, "-I", str(HERE),
                            "-x", "c", "-", "-o", str(exe)], input=SYSTEM_FRAMES,
                           text=True, check=True, timeout=60)
            subprocess.run([exe], cwd=root, check=True, timeout=20)
            with (root / "frames.bin").open("rb") as frames:
                for w, h in ((800, 600), (1200, 900)):
                    for zh in (0, 1):
                        home, confirm, live, stale, unknown, zero = [
                            Image.frombytes("RGB", (w, h), frames.read(w*h*4), "raw", "BGRX")
                            for _ in range(6)]
                        visual.displayed(home, ("4   View system", "4   查看系统")[zh], 259, 395, 174, 18)
                        visual.frame(live, True)
                        # Key 4 owns the fifth highlight. / 确认页不应选中系统标签。
                        for screen, active in ((home, 0), (confirm, None), (live, 4)):
                            for i in range(5):
                                x = i * 152 + 6
                                color = visual.crop(screen, x, 94, x+1, 95).getpixel((0, 0))
                                self.assertEqual(color, (87, 225, 197) if i == active else (16, 35, 56))
                        visual.displayed(live, ("System status", "系统状态")[zh], 24, 190, 480, 26)
                        visual.displayed(live, ("Restricted account", "受限账户")[zh], 515, 188, 213, 18)
                        self.assertEqual(stale.tobytes(), unknown.tobytes())
                        visual.displayed(unknown, ("System status unavailable. Press R to retry.",
                                                   "系统状态不可用。按 R 重试。")[zh], 24, 459, 704, 18)
                        for x, y, value, en, cn in (
                                (40, 286, 2, "Non-loopback interfaces", "非回环网络接口数"),
                                (400, 286, 3, "Block device mounts", "块设备挂载数"),
                                (40, 391, 4, "Swap entries", "交换项数"),
                                (400, 391, 65536, "RAM state volume size / KiB", "临时内存状态卷容量 / KiB")):
                            visual.displayed(live, (en, cn)[zh], x, y-43, 310, 18)
                            visual.displayed(live, value, x, y, 310)
                            visual.displayed(unknown, "--", x, y, 310)
                            visual.displayed(zero, 0, x, y, 310)


if __name__ == "__main__":
    unittest.main()
