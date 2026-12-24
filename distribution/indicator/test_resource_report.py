"""Host-only ELF boundaries. / 仅在宿主上核验 ELF 边界。"""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

if __package__:
    from . import resource_report as resources
else:
    import resource_report as resources


def image(used=1024):
    data = bytearray(256 + used)
    data[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<HHIIII", data, 16, 2, 40, 1, 193, 52, 0)
    struct.pack_into("<HHH", data, 40, 52, 32, 3)
    struct.pack_into("<8I", data, 52, 1, 256, 0, 0, 192, 192, 4, 256)
    struct.pack_into("<8I", data, 84, 1, 448, 192, 192, used-192, used-192, 5, 256)
    struct.pack_into("<8I", data, 116, 0x6474e551, 0, 0, 0, 0, 0, 6, 0)
    struct.pack_into("<II", data, 256, 0x20004000, 193)
    data[448:463] = b"READY MICRO 3\n\0"
    return data


class Budget(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = root / "indicator.elf"

    def measure(self, data):
        self.path.write_bytes(data)
        return resources.report(self.path, hashlib.sha256(data).hexdigest())

    def test_padding_is_not_loaded_and_peak_unknown(self):
        value = self.measure(image() + bytes(4096))
        self.assertEqual(value["elf_bytes"], 5376)
        self.assertEqual(value["vector_bytes"], 192)
        self.assertEqual(value["text_rodata_bytes"], 832)
        self.assertEqual(value["code_used_bytes"], 1024)
        self.assertEqual(value["code_remaining_bytes"], 64512)
        self.assertEqual(value["static_ram_bytes"], 0)
        self.assertEqual(value["stack_budget_bytes"], 16384)
        self.assertIsNone(value["stack_peak_bytes"])
        self.assertIsNone(value["runtime_ram_peak_bytes"])

    def test_exact_fit_and_one_over(self):
        self.assertEqual(self.measure(image(65536))["code_remaining_bytes"], 0)
        with self.assertRaises(resources.Failure):
            self.measure(image(65537))

    def test_truncated(self):
        for n in (51, 52, 147, 256, 447, 1279):
            with self.subTest(size=n), self.assertRaises(resources.Failure):
                self.measure(image()[:n])

    def test_wrong_map_entry_stack_or_version(self):
        for offset, value in ((28, 53), (44, 4), (68, 191), (88, 449), (92, 191),
                              (96, 0x20000000), (104, 833), (108, 7), (116, 1),
                              (136, 4), (256, 0x20004004), (260, 195), (448, 0)):
            data = image()
            struct.pack_into("<I", data, offset, value)
            with self.subTest(offset=offset), self.assertRaises(resources.Failure):
                self.measure(data)
        for entry in (1, 192, 194, 1025):
            data = image()
            for offset in (24, 260):
                struct.pack_into("<I", data, offset, entry)
            with self.subTest(entry=entry), self.assertRaises(resources.Failure):
                self.measure(data)

    def test_pin_covers_nonloaded_bytes(self):
        value = self.measure(image())
        self.path.write_bytes(image() + b"x")
        with self.assertRaises(resources.Failure):
            resources.report(self.path, value["sha256"])


if __name__ == "__main__":
    unittest.main()
