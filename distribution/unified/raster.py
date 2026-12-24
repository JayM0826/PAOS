"""Small guest framebuffer for 800x600 logical coordinates.
客户机帧缓冲，使用 800x600 逻辑坐标。颜色为 0xRRGGBB。
"""
from math import isqrt


# Original 5x7 glyphs, top row first, bit 4 at left.
# 自绘 5x7 点阵，每行从高位到低位，自上而下排列。
_FONT = {
    "A": (14, 17, 17, 31, 17, 17, 17),
    "B": (30, 17, 17, 30, 17, 17, 30),
    "C": (15, 16, 16, 16, 16, 16, 15),
    "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 25, 21, 19, 19, 17),
    "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "Q": (14, 17, 17, 17, 21, 18, 13),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4),
    "W": (17, 17, 17, 21, 21, 27, 17),
    "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "Z": (31, 1, 2, 4, 8, 16, 31),
    "a": (0, 0, 14, 1, 15, 17, 15),
    "b": (16, 16, 30, 17, 17, 17, 30),
    "c": (0, 0, 15, 16, 16, 16, 15),
    "d": (1, 1, 15, 17, 17, 17, 15),
    "e": (0, 0, 14, 17, 31, 16, 14),
    "f": (6, 9, 8, 28, 8, 8, 8),
    "g": (0, 15, 17, 17, 15, 1, 14),
    "h": (16, 16, 30, 17, 17, 17, 17),
    "i": (4, 0, 12, 4, 4, 4, 14),
    "j": (2, 0, 6, 2, 2, 18, 12),
    "k": (16, 16, 18, 20, 24, 20, 18),
    "l": (12, 4, 4, 4, 4, 4, 2),
    "m": (0, 0, 26, 21, 21, 21, 21),
    "n": (0, 0, 30, 17, 17, 17, 17),
    "o": (0, 0, 14, 17, 17, 17, 14),
    "p": (0, 30, 17, 17, 30, 16, 16),
    "q": (0, 15, 17, 17, 15, 1, 1),
    "r": (0, 0, 22, 25, 16, 16, 16),
    "s": (0, 0, 15, 16, 14, 1, 30),
    "t": (0, 8, 30, 8, 8, 9, 6),
    "u": (0, 0, 17, 17, 17, 17, 15),
    "v": (0, 0, 17, 17, 17, 10, 4),
    "w": (0, 0, 17, 17, 21, 21, 10),
    "x": (0, 0, 17, 10, 4, 10, 17),
    "y": (0, 17, 17, 17, 15, 1, 14),
    "z": (0, 0, 31, 2, 4, 8, 31),
    "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 2, 4, 8, 31),
    "3": (30, 1, 1, 14, 1, 1, 30),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 16, 30, 1, 1, 30),
    "6": (14, 16, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 1, 14),
    " ": (0, 0, 0, 0, 0, 0, 0),
    "!": (4, 4, 4, 4, 4, 0, 4),
    '"': (10, 10, 10, 0, 0, 0, 0),
    "#": (10, 10, 31, 10, 31, 10, 10),
    "$": (4, 15, 20, 14, 5, 30, 4),
    "%": (24, 25, 2, 4, 8, 19, 3),
    "&": (12, 18, 20, 8, 21, 18, 13),
    "'": (4, 4, 8, 0, 0, 0, 0),
    "(": (2, 4, 8, 8, 8, 4, 2),
    ")": (8, 4, 2, 2, 2, 4, 8),
    "*": (0, 4, 21, 14, 21, 4, 0),
    "+": (0, 4, 4, 31, 4, 4, 0),
    ",": (0, 0, 0, 0, 0, 4, 8),
    "-": (0, 0, 0, 31, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 0, 4),
    "/": (1, 1, 2, 4, 8, 16, 16),
    ":": (0, 0, 4, 0, 0, 4, 0),
    ";": (0, 0, 4, 0, 0, 4, 8),
    "<": (1, 2, 4, 8, 4, 2, 1),
    "=": (0, 0, 31, 0, 31, 0, 0),
    ">": (16, 8, 4, 2, 4, 8, 16),
    "?": (14, 17, 1, 2, 4, 0, 4),
    "@": (14, 17, 23, 21, 23, 16, 15),
    "[": (14, 8, 8, 8, 8, 8, 14),
    "\\": (16, 16, 8, 4, 2, 1, 1),
    "]": (14, 2, 2, 2, 2, 2, 14),
    "^": (4, 10, 17, 0, 0, 0, 0),
    "_": (0, 0, 0, 0, 0, 0, 31),
    "`": (8, 4, 0, 0, 0, 0, 0),
    "{": (3, 4, 4, 8, 4, 4, 3),
    "|": (4, 4, 4, 4, 4, 4, 4),
    "}": (24, 4, 4, 2, 4, 4, 24),
    "~": (0, 0, 8, 21, 2, 0, 0),
}


def _spans(rows):
    # Store horizontal runs once per glyph. Never cache screen or user text.
    # 按字形预存水平笔画，不缓存屏幕或用户文本。
    for j, mask in enumerate(rows):
        i = 0
        while i < 5:
            if mask & (16 >> i):
                start = i
                while mask & (16 >> i):
                    i += 1
                yield j, start, i
            i += 1


_GLYPHS = {char: tuple(_spans(rows)) for char, rows in _FONT.items()}


# Original 16x16 strokes for the bounded Home vocabulary. Each hex pair is x,y.
# 家庭版组句字形，十六进制两位分别为横、纵坐标，空格分笔。
_HAN = {
    "查": "13e3 7076 63552708 93b5f7 38c8cd3d38 3aca 0fff",
    "文": "7183 14e4 b485694c0e 45698bbeef",
    "件": "411607 343f 627445 65e5 a1af 49f9",
    "应": "7183 23e3 232a0f 486b 779a e6bcad 3efe",
    "用": "0e2a22d2debe 26d6 2ada 727e",
    "内": "1e14e4eecf 707776593b 77bc",
    "存": "13e3 61543709 363f 66d699 5afa 999f7e",
    "总": "3143 b193 34c4c83834 2a0e 5a5d6ebecc 7a9c cadbfc",
    "量": "31c1c53531 33c3 07f7 39c9cc3c39 3aca 797f 2ddd 1fef",
    "可": "12e2 c2cebf9e 3595993935",
    "已": "22d2d8 27d7 242c3dcedeeb",
    "处": "41351608 357566492d0f 265b8dddfe a1ab b6f9",
    "理": "1262 1767 424c 1d6b 72e2e87872 75e5 a2ae 7beb 5efe",
    "器": "2161652521 91d1d59591 d6e7 08f8 767899fa 785909 2b6b6f2f2b 9bdbdf9f9b",
    "数": "1043 4147 7162 0474 4407 5466 380b6e 0979 695c3e0f b185 95f5 d5986f 97bcff",
    "请": "2143 16363d5b 62e2 74d4 56f6 a1a6 7f78d8dfbe 7ada 7cdc",
    "显": "32c2c83832 35c5 696e 999e 2a4c daac 1eee",
    "示": "32c2 16e6 767e6f5e 492c0d b9ed",
    "的": "4133 13636d1d13 1868 a186 95e5edcfbe 98bb",
    "有": "13e3 7156390b 4f46c6cfad 49c9 4ccc",
    "多": "614428 52b286592a0a 4567 a6653a 98e8bc7e3f 7b9d",
    "少": "717b5a 452909 b5e8 c99c6e2f",
}


def _ink(color):
    # Same opaque spare byte as the existing BGRA atlas.
    # 保持与现有 BGRA 图集相同的不透明填充字节。
    return color.to_bytes(3, "little") + b"\xff"


class Canvas:
    def __init__(self, side, bg):
        if type(side) is not int or side not in (800, 1200):
            raise ValueError("invalid framebuffer width")
        self.side = side
        self.height = side * 3 // 4
        self.image = bytearray(_ink(bg)) * (side * self.height)

    def _px(self, n):
        return n * self.side // 800

    def _fill(self, left, top, right, bottom, ink):
        left, right = max(0, left), min(self.side, right)
        top, bottom = max(0, top), min(self.height, bottom)
        if right <= left or bottom <= top:
            return
        row = ink * (right - left)
        offset = (top * self.side + left) * 4
        for _ in range(top, bottom):
            self.image[offset:offset + len(row)] = row
            offset += self.side * 4

    def rect(self, x, y, w, h, color, radius=0):
        px = self._px
        left, top, right, bottom = px(x), px(y), px(x + w), px(y + h)
        ink = _ink(color)
        r = max(0, min(px(radius), (right - left) // 2, (bottom - top) // 2))
        self._fill(left, top + r, right, bottom - r, ink)
        # Sample pixel centers along each corner arc in half-pixel units.
        # 用半像素为单位，在像素中心采样圆角。
        for start, end, center in ((top, top + r, top + r), (bottom - r, bottom, bottom - r)):
            for row in range(max(0, start), min(end, self.height)):
                dy = 2 * (row - center) + 1
                inset = r - (isqrt(4 * r * r - dy * dy) + 1) // 2
                self._fill(left + inset, row, right - inset, row + 1, ink)

    def circle(self, cx, cy, r, color):
        self.rect(cx - r, cy - r, 2 * r, 2 * r, color, r)

    def line(self, x1, y1, x2, y2, color, width=1):
        """Inclusive endpoints. / 包含两个端点。"""
        if width <= 0:
            return
        steep = abs(y2 - y1) > abs(x2 - x1)
        if steep:
            x1, y1, x2, y2 = y1, x1, y2, x2
        if x1 > x2:
            x1, y1, x2, y2 = x2, y2, x1, y1
        dx, dy = x2 - x1, y2 - y1
        half = width // 2
        limit = 600 if steep else 800
        for x in range(max(x1, half - width + 1), min(x2 + 1, limit + half)):
            y = y1 + ((x - x1) * dy + dx // 2) // max(dx, 1)
            a, b = (y, x) if steep else (x, y)
            self.rect(a - half, b - half, width, width, color)

    def text(self, x, y, label, color, size=2):
        """Top-left origin, advance 6 * size. / 左上角定位，步长为字号的六倍。"""
        ink = _ink(color)
        px = self._px
        ys = [px(y + i * size) for i in range(8)]
        # Every six logical columns advance by an integral number of pixels.
        # 六列字距在两种分辨率下均对应整数像素。
        xs = [px(x + i * size) for i in range(6)]
        step = px(6 * size)
        for index, char in enumerate(label):
            if size == 3 and char in _HAN:
                left = x + index * 18 + 1
                for stroke in _HAN[char].split():
                    points = [(left + int(a, 16), y + 2 + int(b, 16))
                              for a, b in zip(stroke[::2], stroke[1::2])]
                    for start, end in zip(points, points[1:]):
                        self.line(*start, *end, color)
                continue
            shift = index * step
            for j, start, end in _GLYPHS[char]:
                self._fill(xs[start] + shift, ys[j], xs[end] + shift, ys[j + 1], ink)
