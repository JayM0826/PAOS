"""Audit first-boot QMP screenshots against serial events and the current artwork.
核对首次启动的 QMP 截图、串口事件与当前界面资源。见 PANEL.md。
"""
import argparse
from contextlib import contextmanager
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from . import panel


@contextmanager
def artwork():
    with TemporaryDirectory() as tmp, patch.object(panel, "ROOT", Path(tmp)):
        panel._read.cache_clear()
        try:
            panel.build(panel.ROOT)
            yield
        finally:
            panel._read.cache_clear()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    require(not path.is_symlink() and path.is_file(), "missing capture")
    with path.open("rb") as stream:
        data = stream.read(1920 * 1080 * 3 + 128)
    header = re.match(rb"P6\n([1-9]\d{2,3}) ([1-9]\d{2,3})\n255\n", data)
    require(header, "invalid PPM")
    w, h = map(int, header.groups())
    require(800 <= w <= 1920 and 600 <= h <= 1080 and
            len(data) == header.end() + 3*w*h, "invalid frame length")
    return Image.frombytes("RGB", (w, h), data[header.end():])


def frame(state, size):
    w, h = size
    side = 1200 if w >= 1200 and h >= 900 else 800
    raster = panel.pixels(state, side)
    inner = Image.frombytes("RGBA", (side, side*3//4), bytes(raster), "raw", "BGRA")
    screen = Image.new("RGB", size, (8, 19, 33))
    screen.paste(inner, ((w-side)//2, (h-inner.height)//2))
    return screen


def decode(image, large):
    # Serial does not publish the worker PID or the rotated ID. Require exact
    # glyphs, then check all pixels again. / 进程号与轮换后标识由字形反读，再核对整帧。
    w, h = image.size
    side = 1200 if w >= 1200 and h >= 900 else 800
    x, y, width, height, step = ((232, 148, 320, 44, 20) if large
                                  else (528, 258, 224, 32, 14))
    x, y, width, height, step = (v * side // 800 for v in (x, y, width, height, step))
    x += (w-side)//2
    y += (h-side*3//4)//2
    atlas = panel._read("large" if large else "small", side, len(panel.ATLAS)*width*height*4)
    tiles = Image.frombytes("RGBA", (width, height*len(panel.ATLAS)), atlas,
                            "raw", "BGRA").convert("RGB")
    glyphs = {}
    for char in panel.DIGITS:
        top = panel.ATLAS.index(char) * height
        glyphs[tiles.crop((0, top, step, top+height)).tobytes()] = char
    value = ""
    for x0 in range(x, x+width, step):
        block = image.crop((x0, y, x0+step, y+height)).tobytes()
        if block not in glyphs:
            break
        value += glyphs[block]
    return value


def audit(folder, approval_only):
    lines = (folder / "desktop.log").read_bytes().splitlines()
    events = [line.decode("ascii").split()[1:] for line in lines if line.startswith(b"RESIDENT ")]
    require(events and len(events[0]) == 5 and events[0][:2] == ["READY", "1"]
            and events[0][3:] == ["1", "0"], "expected fresh boot")
    state = dict(page=1, device=events[0][2], boots=1, generation=1, completed=0,
                 latest="none", edge=True, remaining=512, credit=9700, allowed=False,
                 blocked=False, approval=False, route="online-fixture", worker=0, status="ready")
    pages, checked = set(), set()
    for index, event in enumerate(events):
        name = event[0].lower()
        if name == "stop":
            break
        state.update(approval=name == "confirm", status=name)
        if name == "page":
            state.update(page=int(event[1]), status="ready")
            pages.add(state["page"])
            name += "-" + event[1]
        elif name == "confirm":
            state["status"] = "pending"
        elif name == "allowed":
            state["allowed"] = True
        elif name in ("revoked", "rotated"):
            state["allowed"] = False
        elif name == "worker":
            state["credit"] -= 300
            state["worker"] = 0
        elif name == "done":
            require(state["allowed"] and int(event[1]) == state["completed"]+1, "wrong count")
            state.update(completed=int(event[1]), remaining=state["remaining"]-1,
                         credit=state["credit"]-50, latest=event[2])
        path = folder / f"{index:03d}-{name}.ppm"
        image = read(path)
        if state["page"] == 4 and not state["worker"]:
            pid = decode(image, True)
            require(re.fullmatch("[1-9][0-9]{0,6}", pid), "missing worker PID")
            state["worker"] = int(pid)
        if name == "rotated":
            identity = decode(image, False)
            require(identity != state["device"] and int(event[1]) == state["generation"]+1,
                    "unchanged identity")
            state.update(generation=int(event[1]), device=identity)
        require(frame(state, image.size).tobytes() == image.tobytes(),
                "pixel mismatch in " + path.name)
        checked.add(path.name)
        if approval_only and name == "confirm":
            return len(checked)
    require(not approval_only and pages == set(range(1, 9)) and events[-1] == ["STOP"]
            and any("-confirm." in f for f in checked)
            and checked == {f.name for f in folder.glob("*.ppm")}, "incomplete capture")
    return len(checked)


class FrameTests(unittest.TestCase):
    def test_confirmation_rejects_stale_amount_and_bad_pixels(self):
        with artwork(), TemporaryDirectory() as tmp:
            folder = Path(tmp)
            device = "ff00123412345678"
            (folder / "desktop.log").write_text(f"RESIDENT READY 1 {device} 1 0\nRESIDENT CONFIRM\n")
            from .test_panel import STATE
            initial = dict(STATE, device=device, boots=1, generation=1, latest="none",
                           completed=0, remaining=512, credit=9700)
            frame(initial, (1280, 800)).save(folder / "000-ready.ppm")
            confirm = dict(initial, approval=True, status="pending")
            path = folder / "001-confirm.ppm"
            frame(confirm, (1280, 800)).save(path)
            self.assertEqual(audit(folder, True), 2)
            with self.assertRaises(ValueError):
                audit(folder, False)
            frame(dict(confirm, credit=9750), (1280, 800)).save(path)
            with self.assertRaisesRegex(ValueError, "pixel mismatch"):
                audit(folder, True)
            path.write_bytes(b"P6\n1280 800\n255\nshort")
            with self.assertRaises(ValueError):
                audit(folder, True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("boot", type=Path)
    parser.add_argument("--approval-only", action="store_true")
    args = parser.parse_args()
    with artwork():
        print("PASS", audit(args.boot, args.approval_only), "QMP frames / 帧")
