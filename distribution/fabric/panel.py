"""Desktop snapshot for the private x86_64 guest. / 隔离来宾的桌面快照。"""

import fcntl
import mmap
import os
import struct
import sys
import zlib

PHASES = ("READY", "NORMAL", "LOW")
BACKGROUND = b"\x21\x13\x08\xff"  # PC Live navy, BGRA
GET_VARIABLE, GET_FIXED = 0x4600, 0x4602


def geometry(fixed, variable):
    # Linux x86_64 fb_fix_screeninfo and fb_var_screeninfo. Mirror PC Live's
    # buffer bounds and format checks. / 与 PC Live 使用相同的布局和边界检查。
    size, kind, visual, stride = struct.unpack_from("<24xII4xI8xI", fixed)
    width, height, xvirt, yvirt, x, y, bits, gray = struct.unpack_from("<8I", variable)
    rgb = struct.unpack_from("<9I", variable, 32)
    alpha, length, right, nonstd = struct.unpack_from("<4I", variable, 68)
    if (kind != 0 or visual != 2 or bits != 32 or gray or nonstd
            or rgb != (16, 8, 0, 8, 8, 0, 0, 8, 0)
            or (length and (alpha, length, right) != (24, 8, 0))):
        raise ValueError("unsupported pixel format")
    if not (800 <= width <= 1920 and 600 <= height <= 1080
            and x + width <= xvirt <= stride // 4 and stride % 4 == 0
            and y + height <= yvirt):
        raise ValueError("unsupported screen geometry")
    start = y * stride + 4 * x
    end = start + (height - 1) * stride + width * 4
    if end > min(size, 64 * 1024 * 1024):
        raise ValueError("frame exceeds mapping")
    return width, height, start, stride, end


def pixels(phase, width):
    if phase not in PHASES or width not in (800, 1200):
        raise ValueError("invalid panel")
    size = width * width * 3  # 4:3 display, four bytes per pixel
    with open(f"/fabric/{phase}-{width}.bgra.z", "rb") as source:
        compressed = source.read(size + 1)
    decoder = zlib.decompressobj()
    data = decoder.decompress(compressed, size + 1)
    if len(data) != size or not decoder.eof or decoder.unused_data or len(compressed) > size:
        raise ValueError("invalid frame data")
    return data


def draw(target, layout, data, frame_width):
    width, height, start, stride, end = layout
    frame_height = frame_width * 3 // 4
    if (width < frame_width or height < frame_height or len(target) < end
            or len(data) != frame_width * frame_height * 4):
        raise ValueError("invalid frame size")
    x = (width - frame_width) // 2
    top = (height - frame_height) // 2
    margin = BACKGROUND * width
    left, right = BACKGROUND * x, BACKGROUND * (width - frame_width - x)
    for y in range(height):
        offset = start + y * stride
        row = margin
        if top <= y < top + frame_height:
            index = (y - top) * frame_width * 4
            row = left + data[index:index + frame_width * 4] + right
        target[offset:offset + len(row)] = row


def show(phase):
    if phase not in PHASES:
        raise ValueError("invalid phase")
    with open("/dev/fb0", "r+b", buffering=0, opener=_open_fb) as fb:
        fd = fb.fileno()
        layout = geometry(fcntl.ioctl(fd, GET_FIXED, bytes(80)),
                          fcntl.ioctl(fd, GET_VARIABLE, bytes(160)))
        width = 1200 if layout[0] >= 1200 and layout[1] >= 900 else 800
        data = pixels(phase, width)
        with mmap.mmap(fd, layout[-1], flags=mmap.MAP_SHARED, prot=mmap.PROT_WRITE) as screen:
            draw(screen, layout, data, width)


def _open_fb(path, flags):
    return os.open(path, flags | os.O_NOFOLLOW)


if __name__ == "__main__":
    if len(sys.argv) != 2 or __file__ != "/fabric/panel.py" or os.geteuid() != 1101:
        sys.exit(2)
    try:
        show(sys.argv[1])
    except (OSError, ValueError, zlib.error):
        sys.exit(1)
    print("PANEL", sys.argv[1])
