"""Offscreen report, IPC and key regressions. / 离屏报告、进程通信及按键回归。"""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import panel, reports

DOMAIN, ENROLLMENT = "a"*64, "b"*64
ROW = ("desktop", 322, 19, (False, True))
STATE = dict(page=9, device="1234567890abcdef", boots=1, generation=1,
             completed=1, remaining=511, credit=9650, worker=271, approval=False,
             allowed=True, blocked=False, edge=True, latest="desktop", status="ready",
             route="online-fixture")


def reopen():
    data = reports.encode(DOMAIN, ENROLLMENT, (ROW,))
    return reports.verify(data, DOMAIN, ENROLLMENT, ("desktop",))[0]


class ReportPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ..assistant.assets import Art

        cls.lines = []
        draw = Art.label
        size_px = tuple(2*n for n in panel.CELLS["consent"][:2])

        def record(art, x, y, size, text, *args, **kwargs):
            if art.image.size == size_px:
                cls.lines.append(text)
            return draw(art, x, y, size, text, *args, **kwargs)

        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        for mod, sub in ((panel.base, "resident"), (panel, "unified")):
            directory = Path(tmp.name) / sub
            directory.mkdir()
            cls.enterClassContext(patch.object(mod, "ROOT", directory))
            with patch.object(Art, "label", record):
                mod.build(directory)
        panel.base._read.cache_clear()
        cls.addClassCleanup(panel.base._read.cache_clear)

    def setUp(self):
        self.state = dict(STATE, report=reopen())

    def test_consent_prices_in_both_languages(self):
        for offset in (0, 1):
            notice = "\n".join(self.lines[offset::2])
            for term in ("320", "50", "40", "620", "Micro"):
                self.assertIn(term, notice)
            self.assertEqual(notice.count("300"), 2)
        for side in panel.base.SIZES:
            active = dict(self.state, approval=True)
            original = dict(STATE, approval=True, page=1)
            self.assertTrue(panel.pixels(active, side) != panel.base.pixels(original, side))

    def test_reopen_both_sizes_and_empty_state(self):
        for side in panel.base.SIZES:
            saved = panel.pixels(self.state, side)
            self.assertEqual(len(saved), side * side * 3)
            panel.base._read.cache_clear()
            restored = panel.pixels(dict(STATE, boots=2, report=reopen()), side)
            self.assertEqual(sha256(saved).digest(), sha256(restored).digest())
            unavailable = panel.pixels(dict(STATE, report=None), side)
            empty = panel.pixels(dict(STATE, completed=0, report=None), side)
            self.assertTrue(saved != empty and saved != unavailable and empty != unavailable)

    def test_fields_winner_alerts_and_revoke(self):
        first = panel.pixels(self.state, 800)
        for changes in (dict(desktop_mib=323), dict(edge_mib=18),
                        dict(edge_low=False), dict(desktop_low=True)):
            row = dict(reopen(), **changes)
            self.assertTrue(first != panel.pixels(dict(STATE, report=row), 800))
        self.assertTrue(first != panel.pixels(dict(self.state, allowed=False), 800))
        # KiB precision can break a tie in the displayed MiB fields.
        # 显示的 MiB 读数相同，原始 KiB 读数仍可分出高低。
        rendered = set()
        for winner in ("equal", "desktop", "edge"):
            row = dict(reopen(), desktop_mib=19, winner=winner)
            rendered.add(sha256(panel.pixels(dict(STATE, report=row), 800)).digest())
        self.assertEqual(len(rendered), 3)

    def test_number_and_count_are_separate_and_bounded(self):
        for size in ((1280, 800), (1200, 900)):
            for number in (1, 32, 512):
                state = dict(STATE, report=dict(reopen(), number=number), completed=512)
                image = _frame(state, *size)
                self.assertEqual(_verify(image, "saved", count=512)["number"], number)
                with self.assertRaises(ValueError):
                    _verify(image, "saved", count=511)
            _verify(_frame(dict(STATE, completed=0, report=None), *size), "empty")
        for count in (0, 513, True):
            with self.assertRaises(ValueError):
                panel._validate(dict(self.state, completed=count))

    def test_history_capture_order_and_readings(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        older = dict(self.state, completed=2)
        newer = dict(older, report=dict(reopen(), number=2, desktop_mib=350))
        for name, state in (("005-page-9", self.state), ("009-page-9", newer),
                            ("010-history", older), ("011-history", newer), ("012-history", newer)):
            _frame(state, 1280, 800).save(root / (name + ".ppm"))
        self.assertEqual(_history(root), 5)
        path = root / "010-history.ppm"
        _frame(dict(older, report=dict(reopen(), desktop_mib=333)), 1280, 800).save(path)
        with self.assertRaises(ValueError):
            _history(root)
        path.unlink()
        with self.assertRaises(ValueError):
            _history(root)

    def test_visible_shortcut_and_approval_boundary(self):
        for page in range(1, 9):
            state = dict(STATE, page=page)
            original = panel.base.pixels(state, 800)
            updated = panel.pixels(dict(state, report=reopen()), 800)
            self.assertTrue(updated != original)
            self.assertEqual(updated[:474*800*4], original[:474*800*4])
            self.assertEqual(updated[510*800*4:], original[510*800*4:])
        active = dict(self.state, approval=True)
        self.assertEqual(panel.pixels(active, 800), panel.pixels(dict(active, report=None), 800))

    def test_capture_replay_independent_of_current_grant(self):
        for size in ((1280, 800), (1200, 900)):
            original = _frame(self.state, *size)
            off = _frame(dict(self.state, allowed=False), *size)
            self.assertEqual(_verify(original, "saved"), _verify(off, "saved"))
            original.putpixel((0, 0), (255, 255, 255))
            with self.assertRaises(ValueError):
                _verify(original, "saved")
            with self.assertRaises(ValueError):
                _verify(off, "empty")
        approval = dict(STATE, report=None, approval=True, remaining=512, credit=9700)
        self.assertIsNone(_verify(_frame(approval, 1280, 800), "confirm"))

    def test_exact_fields_and_bounded_ipc(self):
        for bad in (dict(number=True), dict(number=0), dict(number=2), dict(number=513),
                    dict(edge_mib=-1), dict(edge_mib=769), dict(desktop_mib=True),
                    dict(desktop_low=1), dict(winner="edge"), dict(private="hidden")):
            with self.assertRaises(ValueError):
                panel.pixels(dict(STATE, report=dict(reopen(), **bad)), 800)
        with patch.object(panel.base.subprocess, "Popen") as spawn:
            viewer = panel.Panel()
            self.assertIn("distribution.unified.panel", spawn.call_args.args[0])
            self.assertTrue(spawn.call_args.kwargs["close_fds"])
            state = dict(self.state, report=dict(reopen(), summary_en="private" * 200))
            public = viewer.snapshot(state)
            self.assertEqual(set(public["report"]), panel.PUBLIC)
            data = json.dumps(public, separators=(",", ":")).encode("ascii") + b"\n"
            self.assertNotIn(b"private", data)
            self.assertLessEqual(len(data), 512)
            self.assertIsNone(viewer.snapshot(dict(state, page=1))["report"])
            self.assertIsNone(viewer.snapshot(dict(state, approval=True))["report"])
            self.assertEqual(panel.pixels(public, 800), panel.pixels(self.state, 800))
            viewer.close()


class Controls(unittest.TestCase):
    def test_report_is_never_a_confirmation(self):
        kb = panel.base.kb
        with (patch.object(kb, "_open_keyboard", return_value=99),
              patch.object(kb, "_arm", return_value=100), patch.object(kb, "_neutral"),
              patch.object(kb, "_stroke", side_effect=(10, 10, 19, 24, 49, 24, 49, 10)),
              patch.object(panel.base.select, "select", return_value=([99], [], [])),
              patch.object(panel.base.os, "close")):
            keys = panel.Keyboard()
            for approval, expected in ((False, "9"), (True, "n"), (False, "r"),
                                       (False, "o"), (False, "n"), (True, "n"), (True, "n")):
                keys.arm()
                self.assertEqual(keys.read(approval=approval), expected)
            keys.close()
            original = panel.base.Keyboard()
            original.arm()
            self.assertEqual(original.read(), "invalid")
            original.close()


def _require(value):
    if not value:
        raise ValueError("report screenshot mismatch")


def _capture(path):
    from PIL import Image
    import re
    _require(path.is_file() and not path.is_symlink())
    with path.open("rb") as stream:
        raw = stream.read(1920*1080*3+128)
    header = re.match(rb"P6\n([1-9]\d{2,3}) ([1-9]\d{2,3})\n255\n", raw)
    _require(header)
    width, height = map(int, header.groups())
    _require(800 <= width <= 1920 and 600 <= height <= 1080
             and len(raw) == header.end() + 3*width*height)
    return Image.frombytes("RGB", (width, height), raw[header.end():])


def _frame(state, width, height):
    from PIL import Image
    side = 1200 if width >= 1200 and height >= 900 else 800
    card = Image.frombytes("RGBA", (side, side*3//4), bytes(panel.pixels(state, side)),
                           "raw", "BGRA")
    result = Image.new("RGB", (width, height), (8, 19, 33))
    result.paste(card, ((width-side)//2, (height-card.height)//2))
    return result


def _verify(image, mode, *, count=1, require_access=False):
    """Match exact glyphs, then reconstruct the entire frame including margins.
    逐个匹配字形后重绘并核对整帧及留白。
    """
    from PIL import Image
    width, height = image.size
    side = 1200 if width >= 1200 and height >= 900 else 800

    def decode(name, x, y, numeric=False):
        w, h, entries = panel.CELLS[name]
        x, y, w, h = (n*side//800 for n in (x, y, w, h))
        x += (width-side)//2
        y += (height-side*3//4)//2
        sheet = panel.base._read(name, side, len(entries)*w*h*4, panel.ROOT)
        tiles = Image.frombytes("RGBA", (w, h*len(entries)), sheet, "raw", "BGRA").convert("RGB")
        glyphs = {tiles.crop((0, i*h, w, (i+1)*h)).tobytes(): entry
                  for i, entry in enumerate(entries)}
        value = ""
        for _ in range(3 if numeric else 1):
            cell = image.crop((x, y, x+w, y+h)).tobytes()
            if cell not in glyphs:
                break
            if not numeric:
                return glyphs[cell]
            value += glyphs[cell]
            x += w
        _require(value)
        return int(value)

    row = None
    if mode == "saved":
        row = dict(number=decode("number", 344, 408, True),
                   winner=decode("winner", 230, 136))
        for x, role in ((230, "desktop"), (522, "edge")):
            row[role+"_mib"] = decode("memory", x, 270, True)
            row[role+"_low"] = decode("alert", x, 344)
    consent = mode == "confirm"
    allowed = False if consent else decode("access", 542, 408)
    _require(not require_access or allowed)
    state = dict(STATE, report=row, allowed=allowed, remaining=512, credit=9700,
                 approval=consent, completed=count if row else 0)
    _require(_frame(state, width, height).tobytes() == image.tobytes())
    return row


def _history(first):
    """Fresh smoke run, two tasks followed by O, N, N. / 全新冒烟测试，两次任务后按 O、N、N。"""
    pages = sorted(first.glob("*-page-9.ppm"))
    steps = sorted(first.glob("*-history.ppm"))
    _require([p.name for p in pages] == ["005-page-9.ppm", "009-page-9.ppm"])
    _require([p.name for p in steps] == [f"{n:03d}-history.ppm" for n in (10, 11, 12)])
    old, new, previous, current, end = (
        _verify(_capture(path), "saved", count=count, require_access=True)
        for path, count in zip(pages + steps, (1, 2, 2, 2, 2), strict=True))
    _require(old["number"] == 1 and new["number"] == 2 and old == previous and new == current == end)
    return 5


def audit(root, *, empty=False, confirm=False, history=False):
    with TemporaryDirectory() as tmp, patch.object(panel, "ROOT", Path(tmp)/"unified"), \
            patch.object(panel.base, "ROOT", Path(tmp)/"resident"):
        for module in (panel, panel.base):
            module.ROOT.mkdir()
            module.build(module.ROOT)
        panel.base._read.cache_clear()
        try:
            first, second = root / "launch-01", root / "launch-02"
            if history:
                _require(not empty and not confirm)
                return _history(first)
            before = sorted(first.glob("*-page-9.ppm"))
            after = sorted(second.glob("*-page-9.ppm"))
            _require(len(before) >= 2 and after)
            if empty:
                _verify(_capture(before[0]), "empty")
            if confirm:
                shots = list(first.glob("*-confirm.ppm"))
                _require(len(shots) == 1)
                _verify(_capture(shots[0]), "confirm")
            saved = _verify(_capture(before[-1]), "saved")
            reopened = _verify(_capture(after[0]), "saved")
            _require(saved == reopened and saved["number"] == 1)
            return 2 + int(empty) + int(confirm)
        finally:
            panel.base._read.cache_clear()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--empty", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--history", action="store_true")
    print("PASS", audit(**vars(parser.parse_args())), "reports / 帧")
