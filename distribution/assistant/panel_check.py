"""Verify QMP captures in the Linux builder. / 在 Linux 构建端核验屏幕。"""

from functools import lru_cache
import re

from PIL import Image

from . import assets, panel

MAX_BYTES = 1920 * 1080 * 3 + 128
_HEADER = re.compile(rb"P6\n([1-9][0-9]{2,3}) ([1-9][0-9]{2,3})\n255\n")


class PendingFrame(ValueError):
    """The user-visible pixels have not reached the requested phase."""


@lru_cache(maxsize=12)
def _expected(phase, text, width, height):
    side = 1200 if width >= 1200 and height >= 900 else 800
    image = Image.new("RGB", (width, height), assets.NAVY)
    image.paste(assets.compose(phase, text, side), ((width-side)//2, (height-side*3//4)//2))
    return image.tobytes()


def check_bytes(data: bytes, phase: str, text: str = "") -> None:
    """Only accept one exact P6 frame. / 仅接收一张完整且逐像素一致的 P6 图。"""
    panel.variant(phase, text)
    if type(data) is not bytes or not 0 < len(data) <= MAX_BYTES:
        raise ValueError("invalid capture size")
    header = _HEADER.match(data)
    if header is None:
        raise ValueError("invalid QMP header")
    width, height = map(int, header.groups())
    if not (800 <= width <= 1920 and 600 <= height <= 1080
            and len(data) - header.end() == width * height * 3):
        raise ValueError("invalid QMP dimensions")
    if memoryview(data)[header.end():] != _expected(phase, text, width, height):
        raise PendingFrame("assistant display mismatch")
