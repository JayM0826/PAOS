"""Guest display for a bounded memory comparison. / 只呈现内存比较任务的受限视图。"""

import fcntl
import mmap
import os
from pathlib import Path
import zlib

from ..fabric import panel as fb

QUERIES = ("compare device memory", "show memory usage")
WINNERS = ("desktop", "edge", "server")
PREFIXES = tuple(query[:n] for query in QUERIES for n in range(1, len(query) + 1))
SIZES = (800, 1200)
FIELD = (104, 222, 416, 52)  # logical x, y, width, height / 输入区逻辑坐标
ROOT = Path(__file__).parent


def variant(phase, text):
    """Only constant asset names. / 文件名仅由固定表和索引组成。"""
    if type(phase) is str and type(text) is str:
        if phase == "QUERY":
            if not text:
                return "query"
            if text in PREFIXES:
                return f"typed-{PREFIXES.index(text)}"
        elif phase == "CONFIRM" and text in QUERIES:
            return f"confirm-{QUERIES.index(text)}"
        elif phase in ("RESULT", "RESUME") and text in WINNERS:
            return f"{phase.lower()}-{WINNERS.index(text)}"
    raise ValueError("unsupported assistant view")


def field(side):
    return tuple(n * side // 800 for n in FIELD)


def _pixels(name, side):
    _, _, width, height = field(side)
    expected = width * height * 4 if name.startswith("typed-") else side * side * 3
    with (ROOT / f"{name}-{side}.bgra.z").open("rb") as source:
        compressed = source.read(expected + 1)
    decoder = zlib.decompressobj()
    data = decoder.decompress(compressed, expected + 1)
    if len(data) != expected or not decoder.eof or decoder.unused_data or len(compressed) > expected:
        raise ValueError("bad assistant asset")
    return data


def _paint(screen, layout, name):
    width, height, start, stride, end = layout
    side = 1200 if width >= 1200 and height >= 900 else 800
    pixels = _pixels(name, side)
    if not name.startswith("typed-"):
        fb.draw(screen, layout, pixels, side)
        return
    # Only redraw the input region between the initial QUERY and CONFIRM.
    # 输入过程中只更新文本区，避免每个按键都重绘整屏。
    x, y, w, h = field(side)
    left = (width - side) // 2 + x
    top = (height - side * 3 // 4) // 2 + y
    if len(screen) < end or left + w > width or top + h > height:
        raise ValueError("invalid input area")
    for row in range(h):
        offset = start + (top + row) * stride + left * 4
        screen[offset:offset + w * 4] = pixels[row * w * 4:(row + 1) * w * 4]


def show(phase: str, text: str = "") -> None:
    name = variant(phase, text)
    if ROOT != Path("/distribution/assistant") or os.geteuid() != 1101:
        raise PermissionError("guest viewer required")
    with open("/dev/fb0", "r+b", buffering=0, opener=fb._open_fb) as device:
        fd = device.fileno()
        layout = fb.geometry(fcntl.ioctl(fd, fb.GET_FIXED, bytes(80)),
                             fcntl.ioctl(fd, fb.GET_VARIABLE, bytes(160)))
        with mmap.mmap(fd, layout[-1], flags=mmap.MAP_SHARED, prot=mmap.PROT_WRITE) as screen:
            _paint(screen, layout, name)
