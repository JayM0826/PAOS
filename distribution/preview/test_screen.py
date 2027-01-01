"""Native dashboard rendering without opening devices. / 不接触硬件的原生桌面布局测试。"""
import unittest

from .screen import AMBER, MINT, NIGHT, pixels


LINES = [
    "1  Resource monitor     2  Process count", "Storage   RAM session",
    "Access    Locked", "Reports   0 retained", "Latest result", "No samples yet", "",
    "G  Grant 5 min    R  Run    V  Revoke", "H  History        Q  Power off",
]


def color(frame, x, y, side):
    index = ((y * side // 800) * side + x * side // 800) * 4
    return int.from_bytes(frame[index:index + 3], "little")


class NativeCanvas(unittest.TestCase):
    def test_tabs_and_denied_status(self):
        for side in (800, 1200):
            with self.subTest(side=side):
                monitor = pixels(side, "Resource monitor", LINES, "Ready")
                count = pixels(side, "Process count", LINES, "Access denied")
                self.assertEqual(len(monitor), 3 * side * side)
                self.assertEqual(len(count), len(monitor))
                self.assertEqual(color(monitor, 130, 146, side), MINT)
                self.assertNotEqual(color(count, 130, 146, side), MINT)
                self.assertEqual(color(count, 510, 146, side), MINT)
                self.assertEqual(color(monitor, 37, 576, side), MINT)
                self.assertEqual(color(count, 37, 576, side), AMBER)
                self.assertEqual(color(monitor, 799, 599, side), NIGHT)

    def test_control_characters_and_long_rows(self):
        title = "History"
        expected = pixels(800, title, ["?" * 57 + "..."] * 10, "invalid?")
        actual = pixels(800, title, ["\x1b" * 1024] * 11, "invalid\n")
        self.assertEqual(expected, actual)
        self.assertNotEqual(expected, pixels(800, title, [], "invalid"))

    def test_storage_and_result_updates(self):
        before = pixels(800, "Resource monitor", LINES, "Ready")
        for index, text in [(1, "Storage   Private disk"), (2, "Access   Authorized"),
                            (3, "Reports   1 retained"), (5, "cpu=2 memory_mib=1300"),
                            (6, "delta_memory_mib=na")]:
            with self.subTest(row=index):
                lines = LINES.copy()
                lines[index] = text
                self.assertTrue(before != pixels(800, "Resource monitor", lines, "Ready"))
