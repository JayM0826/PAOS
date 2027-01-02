"""Bake only the native task glyphs. / 仅在构建时生成原生任务字形。"""
from pathlib import Path
import re
import sys

WORDS = ("的本次允许并运行确认结果已保存本次委托结束系统资源进程数量可用内存应用空间返回取消任务无效输入修改或取消查看计划报告单次只读授权按回车预览中文拼音请核对。查看查询显示获取统计检查请帮我一下读取多少有几个可用内存进程数量和以及然后再并系统资源空间磁盘处理器"
         "任务输入中文拼音按回车预览取消确认计划单次授权执行保存报告结果已完成临时委托结束停止失败应用返回"
         "仅限本地规则不联网选择工具访问范围或无效请求修改清空示例与只读。")


def charset():
    source = Path(__file__).with_name("native.py").read_text(encoding="utf-8")
    return "".join(sorted(set(WORDS + "".join(re.findall("[\u3000-\u303f\u3400-\u9fff\uff01-\uff5e]", source)))))


def bake(destination):
    from PIL import Image, ImageDraw, ImageFont
    from ..fabric.panel_assets import FONT
    chars = charset()
    if not 1 <= len(chars) <= 512:
        raise ValueError("unexpected task vocabulary")
    content = bytearray(chars.encode("utf-8") + b"\n")
    for width in (24, 36, 54):
        font = ImageFont.truetype(FONT, (width - width // 6) * 2, layout_engine=ImageFont.Layout.BASIC)
        for char in chars:
            image = Image.new("L", (width * 2, width * 2))
            ImageDraw.Draw(image).text((width, width - 1), char, 255, font=font, anchor="mm")
            if not image.getbbox() and char != "\u3000":
                raise ValueError("missing glyph")
            content.extend(image.resize((width, width), Image.Resampling.LANCZOS).tobytes())
    (destination / "cjk.bin").write_bytes(content)


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
