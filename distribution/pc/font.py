"""Build the guest's grayscale glyph atlas. / 生成访客系统灰度字形表。"""

from pathlib import Path
import sys

FONT = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
SIZES = (18, 26, 36, 27, 39, 54)


def alphabet():
    source = Path(__file__).with_name("ui.c").read_text(encoding="utf-8")
    return sorted(set(chr(i) for i in range(32, 127)) |
                  {c for c in source if ord(c) >= 128})


def generate(target):
    from PIL import ImageFont

    def load(size):
        return ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.BASIC)

    write_atlas(target, load)


def write_atlas(target, load):
    chars = alphabet()
    pixels = bytearray()
    with Path(target).open("w", encoding="ascii", newline="\n") as out:
        out.write("struct glyph { const char *key; unsigned int start; "
                  "int w, h, x, y, advance; };\n")
        out.write(f"static const struct glyph atlas[][{len(chars)}] = {{\n")
        for size in SIZES:
            face = load(size)
            missing = bytes(face.getmask("\U0010ffff", mode="L"))
            out.write("{\n")
            for char in chars:
                mask, (x, y) = face.getmask2(char, mode="L", anchor="ls")
                data = bytes(mask)
                if char != " " and (not any(data) or data == missing):
                    raise ValueError(f"missing glyph U+{ord(char):04X}")
                key = "".join(f"\\x{b:02x}" for b in char.encode())
                w, h = mask.size
                advance = round(face.getlength(char))
                out.write(f'{{"{key}",{len(pixels)},{w},{h},{x},{y},{advance}}},\n')
                pixels.extend(data)
            out.write("},\n")
        out.write("};\nstatic const unsigned char coverage[] = {\n")
        for i in range(0, len(pixels), 32):
            out.write(",".join(map(str, pixels[i:i + 32])) + ",\n")
        out.write("};\n")


if __name__ == "__main__":
    generate(sys.argv[1])
