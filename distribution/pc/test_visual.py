"""Portable screen checks and native renderer fixture / 屏幕验收反例及本地绘制测试。"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import font
import visual

try:
    from PIL import Image
except ImportError:
    Image = None


HERE = Path(__file__).resolve().parent
FACE = Path(r"C:\Windows\Fonts\msyh.ttc") if sys.platform == "win32" else Path(font.FONT)


class Observations(unittest.TestCase):
    def test_no_replay_or_changed_total(self):
        old = dict(id=3, ms=7780, total=8192, available=4096)
        for bad in (old, old | {"id": 4}, old | {"ms": 8000},
                    old | {"ms": 8000, "id": 4, "total": 8193}):
            with self.assertRaises(RuntimeError):
                visual.refreshed(old, bad)
        for invalid in ("PC DEVICE id=1 ms=0 total=10 available=1",
                        "PC DEVICE id=1 ms=2 total=10 available=11",
                        "PC DEVICE id=3 ms=7 total=10 available=5 extra",
                        "PC RESULT id=1 ms=7 total=10 available=5"):
            with self.assertRaises(RuntimeError):
                visual.parse_sample(invalid)

    @unittest.skipUnless(Image, "Pillow required for pixel evidence")
    def test_blank_stale_cursor_only_and_wrong_mode(self):
        blank = Image.new("RGB", (800, 600))
        stale = blank.copy()
        stale.paste("white", (0, 0, 120, 60))
        cursor = stale.copy()
        cursor.paste("white", (350, 350, 355, 362))
        for gui in (False, True):
            with self.assertRaises(RuntimeError):
                visual.frame(blank, gui)
        with self.assertRaises(RuntimeError):
            visual.frame(stale, True)
        for other in (stale.copy(), cursor, Image.new("RGB", (1366, 768))):
            with self.assertRaises(RuntimeError):
                visual.changed(stale, other)
        with self.assertRaises(RuntimeError):
            visual.geometry(Image.new("RGB", (799, 600)))
        self.assertEqual(visual.memory_crop(stale).size, (704, 197))


# Run the native composition code without a kernel device. The Linux fbdev
# mapping and stride checks are separate. / 独立测试绘制逻辑，不替代虚拟机验证。
RASTER = r"""
#include "ui.c"
int main(int argc, char **argv)
{
    if (argc != 3) return 1;
    int w = atoi(argv[1]), h = atoi(argv[2]);
    struct canvas c = {.width=w, .height=h, .scale=w>=1200 && h>=900 ? 3 : 2,
                       .pixels=calloc((size_t)w*h, 4)};
    if (!c.pixels) return 1;
    c.left = (w - px(&c, 752))/2;
    c.top = (h - px(&c, 560))/2;
    struct live_view v = {.sample_id=2, .uptime_ms=7000, .total_kib=8192,
                          .available_kib=4096, .pid=17, .tasks=48, .model_present=1,
                          .cpus=2, .init_present=1};
    for (int page = HOME; page <= RESULT + 2; ++page) {
        enum page target = page;
        if (page == RESULT + 1) {
            target = DEVICE;
            ++v.sample_id;
            v.uptime_ms += 100;
        } else if (page == RESULT + 2) {
            target = CONFIRM;
            v = (struct live_view){0};
        }
        for (int zh=0; zh<2; ++zh) {
            compose(&c, target, &v, zh);
            if (c.failed) return 1;
            char name[40];
            snprintf(name, sizeof name, "%d-%d.bin", page, zh);
            FILE *f = fopen(name, "wb");
            if (!f || fwrite(c.pixels, 4, (size_t)w*h, f)!=(size_t)w*h || fclose(f)) return 1;
        }
    }
    free(c.pixels);
    return 0;
}
"""


@unittest.skipUnless(Image and FACE.is_file() and shutil.which("gcc"), "local font, Pillow and GCC")
class NativeScreens(unittest.TestCase):
    def test_keyboard_evidence_and_numeric_corruption(self):
        # Windows uses a local font strictly for portability tests. Production
        # and Linux evidence use the same pinned MicroHei as the image build.
        with tempfile.TemporaryDirectory() as folder, patch.object(font, "FONT", str(FACE)):
            root = Path(folder)
            font.generate(root / "font.h")
            exe = root / ("raster.exe" if sys.platform == "win32" else "raster")
            subprocess.run(["gcc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-DPAOS_GUI", "-DPAOS_QUERY", "-I", folder, "-I", str(HERE),
                            "-x", "c", "-", "-o", str(exe)], input=RASTER,
                           text=True, check=True, timeout=60)
            for w, h in ((800, 600), (1200, 900)):
                subprocess.run([exe, str(w), str(h)], cwd=root, timeout=20, check=True)
                self.check_frames(root, w, h)

    def check_frames(self, root, w, h):
        def page(index, zh=0):
            data = (root / f"{index}-{zh}.bin").read_bytes()
            return Image.frombytes("RGB", (w, h), data, "raw", "BGRX")

        before = dict(id=2, ms=7000, total=8192, available=4096)
        line = "PC DEVICE id=2 ms=7000 total=8192 available=4096"
        after = "PC DEVICE id=3 ms=7100 total=8192 available=4096"
        visual.memory(page(5), before)
        for field in before:
            with self.assertRaises(RuntimeError):
                visual.memory(page(5), before | {field: before[field] + 1})
        for i, title in ((1, "Memory"), (4, "Show memory usage?"), (5, "Memory result")):
            visual.displayed(page(i), title, 24, 190, 480, 26)
            visual.displayed(page(i), "/proc/meminfo", 515, 188, 213, 18)
            for zh in (0, 1):
                self.assertEqual(visual.memory_crop(page(i, zh)).tobytes(),
                                 visual.memory_crop(page(5, zh)).tobytes())

        for zh, prompts, limit, home, missing in [
            (0, ("Previous snapshot. Confirm one new local read within 60 s of pressing A.",
                 "No data read yet. Confirm one local read within 60 s of pressing A."),
             "A uses one of 8 launches per boot. Cancelling still counts.",
             "A   Ask about memory usage   /   8 per boot. Cancellations count.", "Missing"),
            (1, ("上次快照。按 A 后 60 秒内确认，重新读取一次本机内存。",
                 "尚未读取。按 A 后 60 秒内确认，读取一次本机内存。"),
             "按 A 派发一次，每次开机限 8 次，取消不退。",
             "A   询问内存用量   /   每次开机限 8 次，取消不退。", "未找到"),
        ]:
            visual.displayed(page(0, zh), ("X restarts the UI without resetting the limit.",
                                           "按 X 重启界面，剩余次数不变。")[zh], 24, 340, 456, 18)
            for index in (0, 4, 7):
                for x, width, en, cn in ((221, 96, "L 中文", "L English"),
                                         (337, 129, "T ASCII only", "T 仅英文文本"),
                                         (484, 126, "X Restart UI", "X 重启界面"),
                                         (629, 123, "Q Power off", "Q 关机")):
                    visual.displayed(page(index, zh), (en, cn)[zh], x, 545, width, 18)
            visual.displayed(page(0, zh), home, 24, 459, 704, 18)
            visual.displayed(page(7, zh), missing, 677, 34, 75, 18)
            for i, prompt in zip((4, 7), prompts):
                visual.displayed(page(i, zh), prompt, 24, 438, 704, 18)
                visual.displayed(page(i, zh), limit, 24, 466, 704, 18)

        class VM:
            sample = before
            messages = iter(["PC GUI", "PC HOME", "PC GUI", "PC HOME",
                             "PC GUI", "PC TASKS ms=7000 pid=17 count=48",
                             "PC GUI", "PC SERVICES ms=7000 pid=17 init=1 model=1",
                             "PC GUI", line, "PC READ count=3 source=/proc/meminfo", "PC GUI",
                             after, "PC TEXT", after, "PC TEXT", "PC TASKS", "PC TEXT", "PC HOME"])
            screens = iter([(0, 0), (0, 1), (0, 0), (2, 0), (3, 0), (1, 0), (6, 0)])
            keys = ""

            def lines(self):
                return ["PC GUI", "PC HOME"]

            def key(self, key):
                self.keys += key

            def wait(self, prefix):
                return next(self.messages)

            def shot(self, name):
                if "text" in name:
                    text = Image.new("RGB", (w, h))
                    start = len(self.keys) * 32
                    text.paste("white", (start, 12, start+80, 32))
                    return text
                return page(*next(self.screens))

        vm = VM()
        visual.run(vm, root)
        self.assertEqual(vm.keys, "ll231rt20")
        report = json.loads((root / "visual.json").read_bytes())
        self.assertEqual(report["refreshed"]["id"], 3)
        self.assertTrue(report["text_navigation"])


if __name__ == "__main__":
    unittest.main()
