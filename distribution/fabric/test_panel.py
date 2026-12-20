"""Test the guest frame without opening any device. / 离屏测试，不访问设备。"""

import io
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zlib

from PIL import Image

if __package__:
    from . import panel, panel_assets, panel_check
else:
    import panel
    import panel_assets
    import panel_check


def screen():
    fixed, variable = bytearray(80), bytearray(160)
    struct.pack_into("<I", fixed, 24, 4 * 810 * 606)
    struct.pack_into("<I", fixed, 36, 2)
    struct.pack_into("<I", fixed, 48, 4 * 810)
    struct.pack_into("<7I", variable, 0, 802, 602, 810, 606, 4, 2, 32)
    struct.pack_into("<12I", variable, 32, 16, 8, 0, 8, 8, 0, 0, 8, 0, 24, 8, 0)
    return fixed, variable


class GuestPanel(unittest.TestCase):
    def test_linux_x86_64_abi(self):
        # Verify the offsets in geometry() against the builder's actual headers.
        # 对照构建机头文件独立核实布局和 ioctl 常量。
        source = """
        #include <linux/fb.h>
        #include <stddef.h>
        #define CHECK(S,F,O) _Static_assert(offsetof(struct S,F)==O, #S #F)
        _Static_assert(sizeof(struct fb_fix_screeninfo)==80, "fixed");
        _Static_assert(sizeof(struct fb_var_screeninfo)==160, "variable");
        CHECK(fb_fix_screeninfo, smem_len, 24);
        CHECK(fb_fix_screeninfo, type, 28);
        CHECK(fb_fix_screeninfo, visual, 36);
        CHECK(fb_fix_screeninfo, line_length, 48);
        CHECK(fb_var_screeninfo, bits_per_pixel, 24);
        CHECK(fb_var_screeninfo, red, 32);
        CHECK(fb_var_screeninfo, green, 44);
        CHECK(fb_var_screeninfo, blue, 56);
        CHECK(fb_var_screeninfo, transp, 68);
        CHECK(fb_var_screeninfo, nonstd, 80);
        _Static_assert(FBIOGET_VSCREENINFO==0x4600 && FBIOGET_FSCREENINFO==0x4602, "ioctl");
        """
        subprocess.run(["gcc", "-x", "c", "-std=c11", "-Werror", "-fsyntax-only", "-"],
                       text=True, input=source, check=True)

    def test_stride_offsets_padding_and_bounds(self):
        layout = panel.geometry(*screen())
        self.assertEqual(layout, (802, 602, 6496, 3240, 6496 + 601 * 3240 + 3208))
        frame = b"X" * (800 * 600 * 4)
        target = bytearray(b"Y" * (layout[-1] + 37))
        panel.draw(target, layout, frame, 800)
        self.assertEqual(target[:6496], b"Y" * 6496)
        self.assertEqual(target[6496:9736], panel.BACKGROUND * 802 + b"Y" * 32)
        self.assertEqual(target[9736:12976], panel.BACKGROUND + b"X" * 3200 +
                         panel.BACKGROUND + b"Y" * 32)
        self.assertEqual(target[-37:], b"Y" * 37)
        with self.assertRaises(ValueError):
            panel.draw(target, layout, frame[:-1], 800)
        with self.assertRaises(ValueError):
            panel.draw(bytearray(layout[-1] - 1), layout, frame, 800)

    def test_reject_unsafe_framebuffer(self):
        for index, offset, value in ((0, 24, 65536), (0, 28, 1), (0, 36, 1),
                                     (0, 48, 3241), (0, 48, 3200), (1, 0, 799),
                                     (1, 4, 1200), (1, 16, 9), (1, 20, 5),
                                     (1, 24, 24), (1, 28, 1), (1, 32, 0),
                                     (1, 68, 5), (1, 80, 1)):
            info = screen()
            struct.pack_into("<I", info[index], offset, value)
            with self.subTest(index=index, offset=offset), self.assertRaises(ValueError):
                panel.geometry(*info)

    def test_no_device_fallback_or_arbitrary_phase(self):
        with patch("builtins.open", side_effect=FileNotFoundError) as fb:
            for phase in ("normal", "READY\n", "ACK", "../LOW"):
                with self.assertRaises(ValueError):
                    panel.show(phase)
            fb.assert_not_called()
            with self.assertRaises(FileNotFoundError):
                panel.show("LOW")

    def test_reject_truncated_trailing_or_oversized_asset(self):
        valid = zlib.compress(bytes(800 * 600 * 4))
        for bad in (valid[:-1], valid + b"x", zlib.compress(bytes(800 * 600 * 4 + 1))):
            with patch("builtins.open", return_value=io.BytesIO(bad)), self.assertRaises(ValueError):
                panel.pixels("READY", 800)

    def test_all_assets_and_capture_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            panel_assets.build(directory)
            for side in (800, 1200):
                for phase in panel.PHASES:
                    asset = directory / f"{phase}-{side}.bgra.z"
                    with patch("builtins.open", return_value=io.BytesIO(asset.read_bytes())):
                        pixels = panel.pixels(phase, side)
                    size = side, side * 3 // 4
                    got = Image.frombytes("RGBA", size, pixels, "raw", "BGRA").convert("RGB")
                    shot = Image.new("RGB", (side + 32, size[1] + 32))
                    shot.paste(got, (16, 16))
                    name = "ready" if phase == "READY" else "result"
                    shot.save(directory / f"{name}.ppm")
                    if name == "result":
                        panel_check.verify(directory, phase)
            with self.assertRaises(ValueError):
                panel_check.verify(directory, "NORMAL")  # LOW is still on screen
            blank = Image.new("RGB", (800, 600))
            with self.assertRaises(ValueError):
                panel_check.check_frame(blank, "READY")


if __name__ == "__main__":
    unittest.main()
