"""Compare private QMP snapshots with both expected panels. / 核对两次面板截图。"""

import argparse
import os
from pathlib import Path
import stat

from PIL import Image

if __package__:
    from .panel_assets import compose
else:
    from panel_assets import compose


def check_frame(actual, phase):
    width, height = actual.size
    if actual.mode != "RGB" or not (800 <= width <= 1920 and 600 <= height <= 1080):
        raise ValueError("unsupported desktop capture")
    side = 1200 if width >= 1200 and height >= 900 else 800
    expected = compose(phase, side).convert("RGB")
    left, top = (width - side) // 2, (height - expected.height) // 2
    view = actual.crop((left, top, left + side, top + expected.height))
    if view.tobytes() != expected.tobytes():
        raise ValueError(f"desktop pixels disagree with {phase}")


def verify(directory, status):
    if status not in ("NORMAL", "LOW"):
        raise ValueError("unsupported task result")
    sizes = []
    for name, phase in (("ready", "READY"), ("result", status)):
        path = directory / f"{name}.ppm"
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 1920 * 1080 * 3 + 128:
            raise ValueError("invalid capture file")
        with open(path, "rb", opener=lambda name, flags: os.open(
                name, flags | os.O_NOFOLLOW | os.O_NONBLOCK)) as source:
            if not os.path.samestat(info, os.fstat(source.fileno())):
                raise ValueError("capture changed")
            with Image.open(source, formats=["PPM"]) as image:
                check_frame(image, phase)
                sizes.append(image.size)
    if sizes[0] != sizes[1]:
        raise ValueError("desktop resolution changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("status", choices=("NORMAL", "LOW"))
    args = parser.parse_args()
    verify(args.directory, args.status)
    print("Panel pixels verified / 两次画面像素核对通过")
