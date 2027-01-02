"""Local Full workspace. No network or desktop server.
Full 本地工作区，直接使用帧缓冲，不需要网络或桌面服务。
"""
from functools import lru_cache
from pathlib import Path

from ..unified.raster import Canvas

NIGHT, WHITE, MUTED = 0x081321, 0xEFF6FF, 0xADC1D9
CARD, PANEL, RIM = 0x12253A, 0x0D1C2D, 0x294157
MINT, SKY, AMBER = 0x74F2C6, 0x92C8FF, 0xFFCA82


def _label(text, limit):
    # Clip explicitly. Never let a control code address the glyph atlas.
    # 截断时显示省略号，控制字符不能直接用于字形索引。
    short = text[:limit - 3] + "..." if len(text) > limit else text
    return "".join(c if " " <= c <= "~" else "?" for c in short)


@lru_cache(maxsize=1)
def _atlas():
    raw = Path(__file__).with_name("cjk.bin").read_bytes()
    chars, body = raw.split(b"\n", 1)
    chars = chars.decode("utf-8")
    if not 1 <= len(chars) <= 512 or len(body) != len(chars) * (24**2 + 36**2 + 54**2):
        raise ValueError("invalid task glyphs")
    pos = 0
    tables = {}
    for width in (24, 36, 54):
        table = tables[width] = {}
        for char in chars:
            table[char] = body[pos:pos + width**2]
            pos += width**2
    return tables


def _row(c, x, y, text, ink, bg, columns=60, title=False):
    # ASCII uses the original raster. Mixed rows use two cells per Han glyph.
    # 纯英文保留原点阵，混排每个汉字占两格。
    if text.isascii():
        c.text(x, y, _label(text, columns), ink, (4 if len(text) <= 30 else 3) if title else 2)
        return
    size = 3 if title else 2
    width = c.side * 12 * size // 800
    glyphs = _atlas()[width]
    fg, back = ink.to_bytes(3, "little"), bg.to_bytes(3, "little")
    palette = [bytes((a * i + b * (255 - i)) // 255 for a, b in zip(fg, back)) + b"\xff"
               for i in range(256)]
    pos = 0
    for char in text:
        cells = 2 if not char.isascii() else 1
        if pos + cells > columns:
            break
        if cells == 1:
            c.text(x + pos * 6 * size, y, _label(char, 1), ink, size)
        else:
            bitmap = glyphs[char]
            left = x * c.side // 800 + pos * width // 2
            top = (y - 2 * size) * c.side // 800
            for line in range(width):
                offset = ((top + line) * c.side + left) * 4
                alpha = bitmap[line * width:(line + 1) * width]
                c.image[offset:offset + width * 4] = b"".join(palette[i] for i in alpha)
        pos += cells


def _workspace(c, title, lines):
    # Tab names and shortcuts are supplied by the controller.
    # 页签及快捷键由控制器提供。
    items = lines[0].split("2 ", 1)
    for i, label in enumerate((items[0], "2 " + items[1])):
        x = 30 + i * 376
        selected = label[1:].strip() == title
        c.rect(x, 139, 364, 48, MINT if selected else CARD, 10)
        c.text(x + 18, 156, _label(label.strip(), 27), NIGHT if selected else WHITE)

    for i, (label, color) in enumerate(zip(lines[1:4], (SKY, MINT, WHITE))):
        x = 30 + 251 * i
        value = label.split(None, 1)
        c.rect(x, 203, 238, 88, CARD, 12)
        c.text(x + 16, 219, value[0].upper(), MUTED)
        if len(value) == 2:
            if i == 1 and value[1].lower().startswith(("locked", "denied", "revoked")):
                color = AMBER
            c.text(x + 16, 252, _label(value[1], 17), color, 3 if len(value[1]) <= 11 else 2)
    c.rect(30, 307, 740, 124, RIM, 12)
    c.rect(31, 308, 738, 122, PANEL, 11)
    c.rect(46, 325, 5, 15, MINT, 2)
    c.text(61, 325, lines[4].upper(), MINT)
    for index, line in enumerate(lines[5:7]):
        c.text(46, 362 + 32 * index, line, WHITE, 3 if len(line) <= 39 else 2)
    for index, line in enumerate(lines[7:10]):
        c.text(40, 456 + 30 * index, line, MUTED)
        for i in range(len(line)):
            if line[i].isupper() and line[i:i + 3] == line[i] + "  " and (not i or line[i-1] == " "):
                x, y = 40 + i * 12, 456 + 30 * index
                c.rect(x - 6, y - 5, 22, 24, RIM, 5)
                c.text(x, y, line[i], WHITE)


def pixels(side, title, lines, status):
    c = Canvas(side, NIGHT)
    c.rect(30, 20, 34, 34, MINT, 10)
    c.rect(39, 27, 17, 15, NIGHT, 5)
    c.rect(39, 33, 5, 15, NIGHT)
    c.rect(44, 32, 7, 5, MINT, 2)
    c.text(77, 26, "PAOS", WHITE, 3)
    c.text(492, 31, "FULL  /  DEVELOPER  01", MUTED)
    c.rect(30, 71, 740, 1, RIM)
    _row(c, 30, 92, title, WHITE, NIGHT, 35 if title.isascii() else 40, title=True)
    rows = [_label(line, 60) for line in lines[:10]]
    if (len(rows) >= 7 and "Resource monitor" in rows[0] and "2 " in rows[0]
            and "Process count" in rows[0]
            and all(row.startswith(key) for row, key in zip(rows[1:4], ("Storage", "Access", "Reports")))):
        _workspace(c, title, rows)
    else:
        c.rect(30, 139, 740, 400, CARD, 14)
        for index, line in enumerate(lines[:10]):
            _row(c, 40, 157 + 38 * index, line, MINT if index == 0 else WHITE, CARD)
    c.rect(30, 552, 740, 1, RIM)
    warning = any(word in status.lower() for word in ("denied", "failed", "error", "invalid"))
    color = AMBER if warning else MINT
    c.circle(37, 576, 5, color)
    _row(c, 52, 569, status, color, NIGHT)
    return c.image


class Screen:
    def __init__(self):
        import fcntl
        import mmap
        from ..fabric import panel as fb
        with open("/dev/fb0", "r+b", buffering=0, opener=fb._open_fb) as device:
            fd = device.fileno()
            self.layout = fb.geometry(fcntl.ioctl(fd, fb.GET_FIXED, bytes(80)),
                                      fcntl.ioctl(fd, fb.GET_VARIABLE, bytes(160)))
            self.side = 1200 if self.layout[0] >= 1200 and self.layout[1] >= 900 else 800
            self.buffer = mmap.mmap(fd, self.layout[-1], flags=mmap.MAP_SHARED, prot=mmap.PROT_WRITE)

    def draw(self, title, lines, status):
        from ..fabric import panel as fb
        fb.draw(self.buffer, self.layout, pixels(self.side, title, lines, status), self.side)

    def close(self):
        self.buffer.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
