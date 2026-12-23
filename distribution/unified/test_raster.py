"""Offline framebuffer checks. / 离屏帧缓冲验证。"""
import unittest

from .raster import Canvas, _FONT


def pixel(canvas, x, y):
    offset = (y * canvas.side + x) * 4
    return bytes(canvas.image[offset:offset + 4])


BLACK = b"\0\0\0\xff"
INK = b"\x56\x34\x12\xff"
RGB = 0x123456


class RasterTests(unittest.TestCase):
    def test_opaque_bgr_and_exact_extent(self):
        for side, height in ((800, 600), (1200, 900)):
            c = Canvas(side, RGB)
            self.assertEqual(len(c.image), side * height * 4)
            self.assertEqual(pixel(c, 0, 0), INK)
            self.assertEqual(pixel(c, side - 1, height - 1), INK)
        for invalid in (0, -1, 800.0, 1024, 1 << 31):
            with self.assertRaises(ValueError):
                Canvas(invalid, 0)

    def test_clip_preserves_rows_and_length(self):
        for side, extent in ((800, 2), (1200, 3)):
            c = Canvas(side, 0)
            c.rect(-2, -2, 4, 4, RGB)
            c.rect(798, 598, 4, 4, RGB)
            c.circle(-10, 300, 5, RGB)
            c.text(800, 120, "A", RGB)
            c.line(-100, 600, 900, 600, RGB)
            self.assertEqual(len(c.image), 3 * side * side)
            self.assertEqual(c.image.count(INK), 2 * extent ** 2)
            self.assertEqual(pixel(c, extent - 1, extent - 1), INK)
            self.assertEqual(pixel(c, side - 1, 0), BLACK)
            self.assertEqual(pixel(c, side - extent, c.height - extent), INK)

    def test_rounding_and_circle_symmetry(self):
        for side in (800, 1200):
            c = Canvas(side, 0)
            c.rect(0, 0, 80, 40, RGB, radius=10)
            self.assertEqual(pixel(c, 0, 0), BLACK)
            self.assertEqual(pixel(c, 40, 0), INK)
            c.circle(400, 300, 10, RGB)
            x, y, r = side // 2, c.height // 2, side // 80
            for i in range(-r, r):
                for j in range(-r, r):
                    inside = (i + 0.5)**2 + (j + 0.5)**2 <= r**2
                    self.assertEqual(pixel(c, x + i, y + j), INK if inside else BLACK)

    def test_lines_all_directions(self):
        for x, y in ((50, 50), (30, 52), (60, 5), (50, 42), (72, 50)):
            c = Canvas(800, 0)
            c.line(50, 50, x, y, RGB)
            self.assertEqual(pixel(c, x, y), INK)
            self.assertEqual(pixel(c, 50, 50), INK)
            self.assertEqual(c.image.count(INK), 1 + max(abs(x - 50), abs(y - 50)))
            c.line(x, y, 50, 50, 0)
            self.assertNotIn(INK, c.image)
        c.line(10, 10, 10, 20, RGB, width=3)
        self.assertEqual(c.image.count(INK), 13 * 3)

    def test_printable_ascii_has_distinct_glyphs(self):
        c = Canvas(800, 0)
        c.text(0, 0, "".join(map(chr, range(32, 127))), RGB, size=1)
        cells = set()
        for x in range(0, 95 * 6, 6):
            cell = tuple(pixel(c, x + i, j) for j in range(7) for i in range(5))
            self.assertEqual(cell == (BLACK,) * 35, x == 0)
            self.assertTrue(all(pixel(c, x + 5, j) == BLACK for j in range(7)))
            cells.add(cell)
        self.assertEqual(len(cells), 95)

    def test_text_origin_scale_and_advance(self):
        for side, unit in ((800, 2), (1200, 3)):
            c = Canvas(side, 0)
            c.text(2, 2, "L L", RGB)
            self.assertEqual(c.image.count(INK), 22 * unit * unit)
            for x in (unit, 13 * unit):
                self.assertEqual(pixel(c, x, unit), INK)
                self.assertEqual(pixel(c, x + unit, unit), BLACK)
                self.assertEqual(pixel(c, x + 5 * unit - 1, 8 * unit - 1), INK)

    def test_odd_size_matches_direct_pixel_expansion(self):
        c = Canvas(1200, 0)
        label = "".join(map(chr, range(32, 127)))
        for start in range(0, len(label), 40):
            y, line = 1 + start, label[start:start + 40]
            c.text(1, y, line, RGB, size=3)
            for index, char in enumerate(line):
                for row, bits in enumerate(_FONT[char]):
                    top = y + row * 3
                    for col in range(6):
                        left = 1 + index * 18 + col * 3
                        expected = INK if bits & (16 >> col) else BLACK
                        x1, x2 = left * 3 // 2, (left + 3) * 3 // 2
                        for py in range(top * 3 // 2, (top + 3) * 3 // 2):
                            pos = (py * 1200 + x1) * 4
                            self.assertEqual(c.image[pos:pos + (x2 - x1) * 4], expected * (x2 - x1))
