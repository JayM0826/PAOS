"""Host-only frame replay and synthetic USB tests. / 主机逐帧核验与模拟 USB 测试。"""
from collections import deque
from contextlib import contextmanager
import io
import os
from pathlib import Path
import re
import stat
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

from PIL import Image

from . import panel


@contextmanager
def _artwork():
    with TemporaryDirectory() as tmp, patch.object(panel, "ROOT", Path(tmp)):
        panel.build(panel.ROOT)
        yield


def _require(ok):
    if not ok:
        raise ValueError("invalid standalone evidence")


def _read(path, limit):
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    _require(len(raw) == info.st_size)
    return raw


def _png(data):
    # Accept only the runner's noninterlaced RGB PNGs. Bound dimensions and the
    # complete inflated data before decoding. / 解码前限制尺寸与解压总量。
    _require(len(data) >= 45 and data[:16] == b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
    w, h = struct.unpack_from(">II", data, 16)
    _require(800 <= w <= 1920 and 600 <= h <= 1080 and data[24:29] == b"\x08\x02\0\0\0")
    pos, compressed = 33, bytearray()
    while data[pos+4:pos+8] == b"IDAT":
        length, = struct.unpack_from(">I", data, pos)
        _require(length > 0 and pos+length+12 <= len(data))
        compressed.extend(data[pos+8:pos+8+length])
        pos += length+12
    _require(data[pos:] == b"\0\0\0\0IEND\xaeB\x60\x82")
    size = (w*3+1)*h
    inflater = zlib.decompressobj()
    try:
        _require(len(inflater.decompress(compressed, size+1)) == size
                 and inflater.eof and not inflater.unused_data)
        with Image.open(io.BytesIO(data), formats=["PNG"]) as img:
            img.verify()
        with Image.open(io.BytesIO(data), formats=["PNG"]) as img:
            return img.copy()
    except (OSError, SyntaxError, zlib.error):
        raise ValueError("bad PNG") from None


def _frame(state, size):
    w, h = size
    side = 1200 if w >= 1200 and h >= 900 else 800
    bgra = bytes(panel.pixels(state, side))
    card = Image.frombytes("RGBA", (side, side*3//4), bgra, "raw", "BGRA")
    image = Image.new("RGB", size, (8, 19, 33))
    image.paste(card, ((w-side)//2, (h-card.height)//2))
    return image


def _trace(log, keyboard):
    n = r"(0|[1-9][0-9]{0,9})"
    prefix = "PAOS INIT standalone\n" + f"STANDALONE READY {n} {n} {n} {int(keyboard)}\n"
    tail = ("STANDALONE PAGE 2\n" + f"STANDALONE DONE 1 {n}\n"
            + "STANDALONE PAGE 1\n" + f"STANDALONE DONE 2 {n}\n"
            + "STANDALONE STOP\nPAOS EXIT standalone 0\n")
    match = re.fullmatch(prefix + (tail if keyboard else ""), log.decode("ascii"))
    _require(match)
    total, available, cpus, *values = map(int, match.groups())
    state = dict(page=1, total=total, available=available, cpus=cpus, tasks=0,
                 core=True, keyboard=keyboard, status="ready")
    yield "000-ready.png", state
    for index, value in enumerate(values, 1):
        state = dict(state, page=3-index, status="ready")
        yield f"{2*index-1:03}-page.png", state
        state = dict(state, available=value, tasks=index, status="done")
        yield f"{2*index:03}-done.png", state


def _audit(root):
    count = 0
    for role in ("desktop", "readonly"):
        folder = root / role
        _require(not folder.is_symlink() and folder.is_dir())
        expected = dict(_trace(_read(folder / "guest.log", 4096), role == "desktop"))
        _require(set(expected) == {p.name for p in folder.glob("*.png")})
        size = None
        for name, state in expected.items():
            actual = _png(_read(folder / name, 8 << 20))
            size = size or actual.size
            if size != actual.size or actual.tobytes() != _frame(state, size).tobytes():
                raise ValueError(f"pixel mismatch in {role}/{name}")
            count += 1
    return count


def audit(root):
    with _artwork():
        return _audit(Path(root))


class Display(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(_artwork())
        cls.state = dict(page=1, total=8000, available=4000, cpus=2, tasks=0,
                         core=True, keyboard=True, status="ready")

    def test_available_share_and_geometry(self):
        for side in panel.SIDES:
            for available in (0, 4000, 8000):
                image = panel.pixels(dict(self.state, available=available), side)
                self.assertEqual(len(image), 3 * side * side)
                start = (side * (290 * side // 800) + 56 * side // 800) * 4
                span = 688 * side // 800
                self.assertEqual(image[start:start+span*4].count(b"\xc5\xe1\x57\xff"),
                                 available * span // 8000)

    def test_ram_workspace_uses_only_local_observations(self):
        from ..unified import workspace
        from ..unified.desk import Desk

        desk = Desk()
        with patch.object(workspace, "render", wraps=workspace.render) as render:
            for key in ("f1", "f2", "f3", "f4", "f5", "f8", "f9"):
                desk.handle(key)
                view = desk.snapshot([])
                for side in panel.SIDES:
                    with self.subTest(key=key, side=side):
                        image = panel.pixels(self.state, side, desk=view)
                        self.assertEqual(len(image), 3 * side * side)
                        render.assert_called_with(side, view, dict(self.state, ram_only=True), [])
            render.reset_mock()
            self.assertEqual(panel.pixels(self.state, 800), panel.pixels(self.state, 800, desk=None))
            render.assert_not_called()

    def test_disk_dashboard_and_workspace_agree(self):
        from ..unified.desk import Desk
        state = dict(self.state, local_disk=True)
        desk = Desk()
        for side in panel.SIDES:
            for page in (1, 2):
                before = panel.pixels(dict(self.state, page=page), side)
                after = panel.pixels(dict(state, page=page), side)
                self.assertNotEqual(before, after)
                self.assertEqual(before[side*side:], after[side*side:])
            for key in ("f1", "f2", "f3", "f4", "f5", "f8", "f9"):
                desk.handle(key)
                view = dict(desk.snapshot([]), local_disk=True)
                self.assertEqual(len(panel.pixels(state, side, desk=view)), 3*side*side)

    def test_disk_marker_requires_matching_true(self):
        from ..unified.desk import Desk
        view = Desk().snapshot([])
        state = dict(self.state, local_disk=True)
        self.assertRaises(ValueError, panel.pixels, state, 800, desk=view)
        self.assertRaises(ValueError, panel.pixels, self.state, 800, desk=dict(view, local_disk=True))
        for bad in (False, None, 0, 1, "yes", {}):
            self.assertRaises(ValueError, panel.pixels, dict(state, local_disk=bad), 800)
            self.assertRaises(ValueError, panel.pixels, state, 800, desk=dict(view, local_disk=bad))

    def test_reject_mixed_or_hidden_workspace_data(self):
        from ..unified.desk import Desk

        desk = Desk()
        desk.handle("f2")
        desk.handle("x")
        note = desk.snapshot([])
        for change in (dict(storage="saved"), dict(rows=[]), dict(offset=1), dict(offset=False),
                       dict(app="home"), dict(app="unknown"), dict(documents={}), dict(notes={})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                panel.pixels(self.state, 800, desk=dict(note, **change))
        with self.assertRaises(ValueError):
            panel.pixels(dict(self.state, keyboard=False), 800, desk=note)
        for app in ("documents", "apps"):
            with self.assertRaises(ValueError):
                panel.pixels(self.state, 800, desk=dict(Desk().snapshot([]), app=app, **{app: {}}))

    def test_snapshot_and_assets(self):
        for change in (dict(total=0), dict(cpus=False), dict(keyboard=1), dict(page=3),
                       dict(available=8001), dict(tasks=-1), dict(core="yes"), dict(private=1)):
            with self.assertRaises(ValueError):
                panel.pixels({**self.state, **change}, 800)
        with patch.object(panel, "ROOT", Path("/untrusted")):
            with self.assertRaises(PermissionError):
                panel.show(self.state)
        with TemporaryDirectory() as tmp, patch.object(panel, "ROOT", Path(tmp)):
            path = panel.ROOT / "page1-800.bgra.z"
            for size, trailer in ((3*800*800, b"x"), (3*800*800+1, b"")):
                path.write_bytes(zlib.compress(bytes(size)) + trailer)
                with self.assertRaises(ValueError):
                    panel.pixels(self.state, 800)

    def test_usb_and_readonly_captures(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for role, flag in (("desktop", 1), ("readonly", 0)):
                folder = root / role
                folder.mkdir()
                text = f"PAOS INIT standalone\nSTANDALONE READY 8000 4000 2 {flag}\n"
                if flag:
                    text += ("STANDALONE PAGE 2\nSTANDALONE DONE 1 3200\nSTANDALONE PAGE 1\n"
                             "STANDALONE DONE 2 4100\nSTANDALONE STOP\nPAOS EXIT standalone 0\n")
                (folder / "guest.log").write_bytes(text.encode())
                for name, state in _trace(text.encode(), flag == 1):
                    _frame(state, (1280, 800)).save(folder / name)
            self.assertEqual(_audit(root), 6)
            good = folder / "000-ready.png"
            original = good.read_bytes()
            good.write_bytes((root / "desktop/000-ready.png").read_bytes())
            with self.assertRaisesRegex(ValueError, "pixel mismatch"):
                _audit(root)
            good.write_bytes(original)
            for data in (original[:16]+b"\xff"*8+original[24:], original[:-4], original+b"junk"):
                with self.assertRaises(ValueError):
                    _png(data)
            (folder / "guest.log").write_text("STANDALONE READY 8000 4000 2 1\n")
            with self.assertRaises(ValueError):
                _audit(root)


class Input(unittest.TestCase):
    def setUp(self):
        self.fd, writer = os.pipe()
        os.close(writer)
        self.events = deque()
        self.now = 10_000_000
        kb = panel.kb
        self.enterContext(patch.object(kb, "_open_keyboard", return_value=self.fd))
        self.enterContext(patch.object(kb, "_now", side_effect=lambda: self.now))
        self.get = self.enterContext(patch.object(kb, "_get", side_effect=lambda fd, op, n:
                                     b"\xff"*n if op == 0x21 else bytes(n)))
        self.enterContext(patch.object(kb.select, "select", return_value=([self.fd], [], [])))
        self.enterContext(patch.object(kb, "os")).read.side_effect = self.read

    def read(self, fd, n):
        if not self.events:
            raise BlockingIOError
        return self.events.popleft()

    def queue(self, code, *, old=False, repeat=False):
        self.now += 1000
        sec, us = divmod(self.now, 1_000_000)
        for ev in ((1, code, 1), (0, 0, 0), (1, code, 2 if repeat else 0), (0, 0, 0)):
            self.events.append(panel.kb._EVENT.pack(sec-int(old), us, *ev))

    def test_only_fresh_complete_keys(self):
        keys = panel.Keyboard()
        self.addCleanup(keys.close)
        self.queue(16)  # queued quit is drained / 丢弃旧的关机键
        for code, action in ((2, "1"), (3, "2"), (28, "enter"), (16, "q"), (21, "invalid")):
            keys.arm()
            self.queue(code)
            self.assertEqual(keys.read(), action)
            with self.assertRaises(PermissionError):
                keys.read()
        for kwargs in ({"old": True}, {"repeat": True}):
            keys.arm()
            self.queue(28, **kwargs)
            with self.assertRaises(PermissionError):
                keys.read()

    def test_workspace_input_is_opt_in_and_frame_scoped(self):
        keys = panel.Keyboard()
        self.addCleanup(keys.close)

        def stroke(code, expected):
            keys.arm()
            self.queue(code)
            self.assertEqual(keys.read(), expected)

        stroke(59, "invalid")
        stroke(66, "invalid")
        keys.set_local(False)
        for code in (59, 60, 61, 62, 63, 66, 67):
            stroke(code, f"f{code-58}")
        for code in (1, 4, 14, 21, 57, 64, 65, 103):
            stroke(code, "invalid")
        keys.arm()
        keys.set_local(True)
        with self.assertRaises(PermissionError):
            keys.read()
        for code, expected in ((1, "esc"), (11, "0"), (14, "backspace"), (16, "q"),
                               (21, "y"), (28, "enter"), (57, "space"), (64, "f6"),
                               (65, "f7"), (66, "f8"), (67, "f9"), (103, "up"),
                               (105, "left"), (106, "right"), (108, "down"), (68, "invalid")):
            stroke(code, expected)
        keys.arm()
        with self.assertRaises(PermissionError):
            keys.set_local(1)
        with self.assertRaises(PermissionError):
            keys.read()
        keys.set_local(False)
        stroke(21, "invalid")
        stroke(16, "q")

    def test_missing_number_keys(self):
        self.get.side_effect = None
        self.get.return_value = bytes(96)
        with self.assertRaises(PermissionError):
            panel.Keyboard()
        with self.assertRaises(OSError):
            os.fstat(self.fd)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -B -m distribution.standalone.test_panel RESULTS")
    print("PASS", audit(sys.argv[1]), "QMP frames / 帧")
