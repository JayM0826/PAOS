"""Offscreen assistant regressions. / 离屏验证，不访问任何显示设备。"""

import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

from PIL import Image

from . import assets, panel, panel_check


class ViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        assets.build(cls.root)
        cls.enterClassContext(patch.object(panel, "ROOT", cls.root))

    def screen(self, width, height, phase, text):
        layout = (width, height, 0, width * 4, width * height * 4)
        buf = bytearray(layout[-1])
        if phase == "QUERY" and text:
            panel._paint(buf, layout, "query")
        panel._paint(buf, layout, panel.variant(phase, text))
        result = io.BytesIO()
        image = Image.frombytes("RGBA", (width, height), bytes(buf), "raw", "BGRA")
        image.convert("RGB").save(result, format="PPM")
        return result.getvalue()

    def test_phases_and_winners(self):
        frames = [("QUERY", "")] + [("CONFIRM", q) for q in panel.QUERIES]
        frames += [(phase, winner) for phase in ("RESULT", "RESUME")
                   for winner in ("desktop", "edge", "server")]
        for size in ((1280, 800), (1920, 1080)):
            for phase, text in frames:
                with self.subTest(size=size, phase=phase, choice=text):
                    data = self.screen(*size, phase, text)
                    panel_check.check_bytes(data, phase, text)

    def test_every_keystroke_updates_only_the_text_box(self):
        for width, height in ((800, 600), (1200, 900)):
            x, y, w, h = panel.field(width)
            layout = (width, height, 4, (width+3)*4, (width+3)*height*4)
            screen = bytearray(layout[-1])
            panel._paint(screen, layout, "query")
            base = bytes(screen)
            for query in panel.QUERIES:
                for i in range(1, len(query)+1):
                    text = query[:i]
                    panel._paint(screen, layout, panel.variant("QUERY", text))
                    strip = assets._input(text, width).tobytes("raw", "BGRA")
                    expected = bytearray(base)
                    for row in range(h):
                        offset = layout[2] + (y + row)*layout[3] + x*4
                        expected[offset:offset+w*4] = strip[row*w*4:(row+1)*w*4]
                    self.assertTrue(screen == expected)
                panel_check.check_bytes(self.screen(width, height, "QUERY", query), "QUERY", query)

    def test_stale_wrong_or_changed_view(self):
        result = self.screen(1280, 800, "RESULT", "server")
        for who in ("edge", "desktop"):
            with self.assertRaises(panel_check.PendingFrame):
                panel_check.check_bytes(result, "RESULT", who)
        with self.assertRaises(panel_check.PendingFrame):
            panel_check.check_bytes(result, "RESUME", "server")
        first, second = panel.QUERIES
        with self.assertRaises(panel_check.PendingFrame):
            panel_check.check_bytes(self.screen(800, 600, "CONFIRM", first), "CONFIRM", second)
        for index in (-1, len(result)//2):
            changed = bytearray(result)
            changed[index] ^= 1
            with self.assertRaises(panel_check.PendingFrame):
                panel_check.check_bytes(bytes(changed), "RESULT", "server")

    def test_phase_whitelist_before_device_or_path_access(self):
        for phase, text in (("QUERY", "show a private value"), ("CONFIRM", "show"),
                            ("CONFIRM", "show memory usage\n"), ("RESULT", "../desktop"),
                            ("RESUME", "720021"), ("RESUME", "Edge"), ("RESULT", None),
                            (False, "server"), ("RESULT", []), ("unknown", "")):
            with self.assertRaises(ValueError):
                panel.show(phase, text)
        with self.assertRaises(PermissionError):
            panel.show("QUERY")

    def test_malformed_capture_fails_without_refresh(self):
        query = self.screen(800, 600, "QUERY", "")
        for bad in (None, b"", query[:-1], query+b"\n", query+query,
                    query.replace(b"255\n", b"256\n", 1), query.replace(b"800", b"799", 1),
                    b"P6\n9999 9999\n255\n", b"\0" * (panel_check.MAX_BYTES + 1)):
            try:
                panel_check.check_bytes(bad, "QUERY")
            except panel_check.PendingFrame:
                self.fail("malformed input must not trigger another screen capture")
            except ValueError:
                pass
            else:
                self.fail("malformed input accepted")

    def test_damaged_assets(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(panel, "ROOT", Path(tmp)):
            short = zlib.compress(bytes(800 * 600 * 4 - 1))
            good = zlib.compress(bytes(800 * 600 * 4))
            for corrupt in (short, good[:-1], good + b"x", zlib.compress(bytes(800 * 600 * 4 + 1))):
                (Path(tmp) / "query-800.bgra.z").write_bytes(corrupt)
                with self.assertRaises(ValueError):
                    panel._pixels("query", 800)
