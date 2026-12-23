"""Check the fixed QEMU demo locally. / 本地核对固定演示的实际画面。"""
import argparse
from pathlib import Path

from ..resident.run import FRAME
from .desk import Desk
from .workspace import render


def visible(path):
    with path.open("rb") as stream:
        data = stream.read(1920 * 1080 * 3 + 129)
    match = FRAME.match(data)
    if not match:
        raise ValueError("missing QEMU frame header")
    w, h = map(int, match.groups())
    if not (800 <= w <= 1920 and 600 <= h <= 1080 and len(data) == match.end()+3*w*h):
        raise ValueError("bad frame geometry")
    side = 1200 if w >= 1200 and h >= 900 else 800
    left, top = (w-side)//2, (h-side*3//4)//2
    start = match.end() + 3*(top*w + left)
    return side, b"".join(data[pos:pos+side*3]
                          for pos in range(start, start+3*w*(side*3//4), 3*w))


def check(root):
    """Check known synthetic text, then its survival across a task and app switches.
    只核对固定合成文本及任务、应用切换前后的一致性。
    """
    class Empty:
        def load(self):
            return ("", "", "")

    desk = Desk(Empty())
    for index, key in enumerate(("f1", "1", "p", "a", "o", "s"), 1):
        desk.handle(key)
        snapshot = desk.snapshot([])
        name = "home" if index == 1 else "notes"
        side, actual = visible(root / f"{index:03d}-desk-{name}.ppm")
        expected = render(side, snapshot, {}, [])
        if any(actual[i::3] != expected[2-i::4] for i in range(3)):
            raise ValueError(f"unexpected desktop frame {index}")
    if visible(root / "017-desk-notes.ppm") != (side, actual):
        raise ValueError("note changed after switching apps")
    for index, name in enumerate(("insights", "devices", "files"), 12):
        size, data = visible(root / f"{index:03d}-desk-{name}.ppm")
        if size != side or data == actual:
            raise ValueError("missing app transition")
        # Compare the navigation rail independently of changing measurements.
        # 导航栏不受实时测量影响。
        desk.handle(f"f{index-9}")
        state = dict(status="ready", worker=1, edge=False, blocked=False,
                     allowed=False, credit=0, remaining=0)
        expected = render(side, desk.snapshot([]), state, [])
        for y in range(side*3//4):
            pos = y*side
            end = pos + 184*side//800
            if any(data[3*pos+i:3*end:3] != expected[4*pos+2-i:4*end:4] for i in range(3)):
                raise ValueError(f"wrong app rail {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("showcase", type=Path)
    check(parser.parse_args().showcase / "launch-01")
    print("PASS 10 workspace frames / 桌面画面")
