"""Bake the three desktop views with the PC Live build font. / 构建双语桌面图像。"""

from pathlib import Path
import sys
import zlib

from PIL import Image, ImageDraw, ImageFont

if __package__:
    from .panel import PHASES
else:
    from panel import PHASES

FONT = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
NAVY, INK, MUTED = "#081321", "#f0f7ff", "#b5ccdf"
TEAL, AMBER, BLUE = "#57e1c5", "#ffcd82", "#88caff"
TILE, LINE = "#102338", "#29536a"


def compose(phase, width):
    accent, title, message = {
        "READY": (BLUE, "Ready   就绪", "Peers discovered   已发现设备"),
        "NORMAL": (TEAL, "Normal   正常", "Micro acknowledged   Micro 已回执"),
        "LOW": (AMBER, "Low   偏低", "Micro acknowledged   Micro 已回执"),
    }[phase]
    # Supersample strokes and labels together. / 图形和文字一起超采样。
    scale = 2
    image = Image.new("RGBA", (800 * scale, 600 * scale), NAVY)
    draw = ImageDraw.Draw(image)

    def box(x, y, w, h, color, radius=0):
        draw.rounded_rectangle((x*scale, y*scale, (x+w)*scale-1, (y+h)*scale-1),
                               radius*scale, fill=color)

    def label(x, y, size, value, color=INK, max_width=500):
        font = ImageFont.truetype(FONT, size*scale, layout_engine=ImageFont.Layout.BASIC)
        if font.getlength(value) > max_width * scale:
            raise ValueError("panel text overflow")
        draw.text((x*scale, y*scale), value, font=font, fill=color, anchor="lm")

    # PC Live mark and palette. / 沿用既有启动盘标志和色板。
    box(40, 36, 35, 27, TEAL, 10)
    box(40, 47, 9, 28, TEAL)
    box(49, 44, 17, 11, NAVY, 5)
    box(63, 67, 9, 9, TEAL, 4)
    label(90, 54, 31, "PAOS")
    box(193, 42, 1, 27, LINE)
    label(216, 54, 18, "Desktop   桌面", MUTED)
    label(598, 54, 16, "Task 01    /    任务 01", MUTED, 162)
    box(40, 102, 720, 1, LINE)
    label(40, 143, 22, "Edge memory   边缘节点内存", MUTED)
    label(38, 205, 54, title, accent)
    label(41, 266, 19, message)

    # The ring is a state symbol, not a capacity gauge. / 圆环只提示状态。
    for r, color in ((94, LINE), (76, LINE), (56, accent)):
        draw.ellipse(tuple(v*scale for v in (636-r, 201-r, 636+r, 201+r)),
                     outline=color, width=(3 if r == 56 else 1)*scale)
    for x, y in ((542, 201), (681, 140), (712, 256)):
        box(x-5, y-5, 10, 10, accent, 5)
    if phase == "NORMAL":
        draw.line([(1220, 400), (1257, 439), (1329, 363)], fill=accent, width=14, joint="curve")
    elif phase == "LOW":
        box(632, 170, 8, 42, accent, 4)
        box(631, 222, 10, 10, accent, 5)
    else:
        for x in (614, 636, 658):
            box(x-6, 195, 12, 12, accent, 6)

    box(40, 321, 720, 184, TILE, 17)
    for i, (name, action, chinese) in enumerate((
        ("Edge", "Sample memory", "采集内存"),
        ("Server", "Classify sample", "判断等级"),
        ("Micro", "Display result", "显示结果"),
    )):
        y = 351 + i * 61
        if i:
            box(66, y - 30, 668, 1, LINE)
        label(66, y, 15, f"0{i+1}", accent)
        label(119, y, 21, name)
        label(342, y, 18, action, MUTED)
        label(644, y, 18, chinese, MUTED, 88)
    label(40, 552, 17, "Isolated network   隔离网络", MUTED)
    label(567, 552, 17, "Read only   只读视图", MUTED, 193)
    return image.resize((width, width * 3 // 4), Image.Resampling.LANCZOS)


def build(directory):
    for phase in PHASES:
        for width in (800, 1200):
            frame = compose(phase, width)
            data = frame.tobytes("raw", "BGRA")
            (directory / f"{phase}-{width}.bgra.z").write_bytes(zlib.compress(data))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
