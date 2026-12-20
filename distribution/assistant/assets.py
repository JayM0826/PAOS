"""Render bilingual assistant artwork in the image builder. / 在构建端绘制双语界面。"""

from functools import lru_cache
from pathlib import Path
import sys
import zlib

from PIL import Image, ImageDraw, ImageFont

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from distribution.assistant import panel
from distribution.fabric.panel_assets import FONT, INK, MUTED, NAVY, TEAL, AMBER, BLUE, TILE, LINE

INPUT = "#132b40"
NAMES = {"desktop": ("Desktop", "桌面端"), "edge": ("Edge", "边缘节点"),
         "server": ("Server", "服务器")}


@lru_cache(maxsize=24)
def face(size):
    return ImageFont.truetype(FONT, size * 2, layout_engine=ImageFont.Layout.BASIC)


def coords(*points):
    return tuple(i * 2 for i in points)


class Art:
    """Double-resolution workspace. / 以双倍分辨率绘制。"""

    def __init__(self, width=800, height=600, background=NAVY):
        self.image = Image.new("RGBA", (width * 2, height * 2), background)
        self.pen = ImageDraw.Draw(self.image)

    def box(self, x, y, w, h, color, radius=0):
        self.pen.rounded_rectangle((2*x, 2*y, 2*(x+w)-1, 2*(y+h)-1),
                                   radius * 2, fill=color)

    def label(self, x, y, size, text, color=INK, *, limit=720, align="l"):
        font = face(size)
        if font.getlength(text) > limit * 2:
            raise ValueError("assistant label overflow")
        self.pen.text(coords(x, y), text, font=font, fill=color, anchor=align + "m")

    def header(self, phase):
        title, accent = {
            "QUERY": ("01    Request   输入", BLUE),
            "CONFIRM": ("02    Permission   授权", AMBER),
            "RESULT": ("03    Result   结果", TEAL),
            "RESUME": ("04    Recovery   恢复", BLUE),
        }[phase]
        # Same mark as PC Live. / 延续 PC Live 标志。
        self.box(40, 27, 35, 27, TEAL, 10)
        self.box(40, 38, 9, 28, TEAL)
        self.box(49, 35, 17, 11, NAVY, 5)
        self.box(63, 58, 9, 9, TEAL, 4)
        self.label(90, 46, 31, "PAOS")
        self.box(191, 36, 1, 24, LINE)
        self.label(213, 47, 18, "Assistant   系统助理", MUTED)
        self.label(759, 47, 17, title, accent, align="r")
        self.box(40, 89, 720, 1, LINE)

    def query(self):
        self.label(40, 135, 34, "哪台设备的可用内存最多？")
        self.label(41, 179, 21, "Which device has the most available memory?", MUTED)
        self.box(40, 206, 720, 84, TEAL, 15)
        self.box(42, 208, 716, 80, INPUT, 13)
        self.pen.line(coords(69, 237, 80, 248, 69, 259), fill=TEAL, width=6)
        self.box(599, 227, 139, 42, TEAL, 9)
        self.label(668, 248, 17, "Enter   下一步", NAVY, align="m", limit=133)
        self.label(40, 334, 18, "输入下列任一英文短句   Type either phrase", MUTED)
        for i, (phrase, zh) in enumerate(zip(panel.QUERIES, ("对比设备内存", "查看内存用量"))):
            y = 386 + i * 65
            self.label(42, y, 16, f"0{i+1}", BLUE)
            self.label(96, y, 23, phrase)
            self.label(754, y, 18, zh, MUTED, align="r")
        self.box(40, 420, 720, 1, LINE)
        self.box(40, 512, 720, 1, LINE)
        self.label(40, 550, 17, "Desktop    /    Edge    /    Server", MUTED)
        self.label(759, 550, 17, "Isolated lab   隔离实验", BLUE, align="r")

    def confirm(self, text):
        self.label(40, 136, 33, "允许本次检查？")
        self.label(319, 139, 22, "Allow this check?", MUTED)
        self.box(40, 179, 720, 58, TILE, 10)
        self.box(40, 188, 4, 40, AMBER, 2)
        self.label(66, 207, 23, text, AMBER)
        for i, (zh, en) in enumerate((
            ("仅公开问题发往本机测试服务", "Only public questions go to the guest test service."),
            ("比较三台设备的可用内存，向 Micro 发送状态", "Compare three devices and send the status to Micro."),
            ("保存回执，模拟扣除 350 微美元", "Save the receipt and deduct 350 of 1,000 simulated micro-USD."),
        )):
            y = 275 + i * 76
            self.label(43, y, 16, f"0{i+1}", AMBER)
            self.label(97, y, 20, zh)
            self.label(97, y+28, 17, en, MUTED, limit=660)
        self.box(40, 512, 311, 60, TEAL, 13)
        self.box(54, 523, 38, 38, NAVY, 7)
        self.label(73, 540, 22, "y", TEAL, align="m")
        self.label(113, 542, 18, "授权一次   Allow once", NAVY, limit=226)
        self.label(756, 542, 17, "其他按键拒绝   Other keys decline", MUTED, align="r")

    def node(self, winner, accent):
        # One icon names the selected node. No simulated capacity graph.
        # 图标标示获选节点，不推测或显示内存数值。
        x, y = 631, 213
        for r, color in ((103, "#162f46"), (84, LINE), (65, accent)):
            self.pen.ellipse(coords(x-r, y-r, x+r, y+r), outline=color, width=3)
        for dx, dy in ((-84, 0), (59, -59), (62, 82)):
            self.box(x+dx-4, y+dy-4, 8, 8, accent, 4)
        if winner == "server":
            for i in range(3):
                self.box(x-36, y-33+i*24, 72, 18, accent, 4)
                self.box(x+20, y-27+i*24, 6, 6, NAVY, 3)
        elif winner == "desktop":
            self.box(x-39, y-32, 78, 53, accent, 6)
            self.box(x-33, y-26, 66, 41, NAVY, 3)
            self.box(x-3, y+21, 6, 9, accent)
            self.box(x-19, y+29, 38, 5, accent, 2)
        else:
            for i in range(-2, 3):
                self.box(x+i*12-2, y-40, 4, 80, accent)
                self.box(x-40, y+i*12-2, 80, 4, accent)
            self.box(x-31, y-31, 62, 62, accent, 6)
            self.box(x-25, y-25, 50, 50, NAVY, 4)
            self.box(x-15, y-15, 30, 30, accent, 3)

    def receipt(self, text, restored):
        accent = BLUE if restored else TEAL
        self.label(40, 137, 20, "历史推荐   Previous recommendation" if restored
                   else "推荐设备   Recommended device", MUTED)
        name, chinese = NAMES[text]
        self.label(37, 208, 64, name, accent, limit=274)
        self.label(43 + round(face(64).getlength(name) / 2) + 16, 219, 27, chinese)
        self.label(41, 281, 21, "可用内存最多   Most available memory")
        self.node(text, accent)
        for i, (key, (name, _)) in enumerate(NAMES.items()):
            selected = key == text
            x = 40 + 244*i
            self.box(x, 338, 232, 48, accent if selected else TILE, 9)
            self.label(x+116, 362, 20, name, NAVY if selected else MUTED, align="m")
        self.label(41, 424, 16, "模拟预算   Simulated micro-USD", MUTED)
        self.label(39, 473, 35, "350")
        self.label(122, 477, 18, "已用   Used", MUTED)
        self.box(391, 450, 1, 44, LINE)
        self.label(420, 473, 35, "650")
        self.label(504, 477, 18, "剩余   Left", MUTED)
        self.box(40, 518, 720, 1, LINE)
        self.label(40, 554, 17, "已恢复回执   Restored receipt" if restored
                   else "回执已保存   Receipt saved", accent)
        self.label(758, 554, 17, "离线读取，未重发   Offline, no retry" if restored
                   else "授权已撤销   Grant revoked", MUTED, align="r")


def _input(text, side):
    _, _, w, h = panel.field(side)
    canvas = Art(*panel.FIELD[2:], INPUT)
    if text:
        canvas.label(6, 25, 24, text, limit=390)
    else:
        canvas.label(20, 25, 20, "输入英文短句   Type a phrase", MUTED)
    canvas.box(7 + round(face(24).getlength(text) / 2), 12, 2, 28, TEAL)
    return canvas.image.resize((w, h), Image.Resampling.LANCZOS)


def compose(phase, text="", width=800):
    panel.variant(phase, text)
    if type(width) is not int or width not in panel.SIZES:
        raise ValueError("unsupported view size")
    art = Art()
    art.header(phase)
    if phase == "QUERY":
        art.query()
    elif phase == "CONFIRM":
        art.confirm(text)
    else:
        art.receipt(text, phase == "RESUME")
    result = art.image.resize((width, width * 3 // 4), Image.Resampling.LANCZOS)
    if phase == "QUERY":
        result.paste(_input(text, width), panel.field(width)[:2])
    return result


def build(directory):
    views = [("QUERY", "")] + [("CONFIRM", q) for q in panel.QUERIES]
    views += [(phase, who) for phase in ("RESULT", "RESUME") for who in panel.WINNERS]
    for side in panel.SIZES:
        for phase, text in views + [("QUERY", p) for p in panel.PREFIXES]:
            name = panel.variant(phase, text)
            artwork = _input(text, side) if name.startswith("typed-") else compose(phase, text, side)
            data = artwork.tobytes("raw", "BGRA")
            (directory / f"{name}-{side}.bgra.z").write_bytes(zlib.compress(data))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
