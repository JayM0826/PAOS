"""Synthetic transcripts only. / 仅验证离线合成记录，不启动任何设备。"""
import unittest
from itertools import permutations

if __package__:
    from . import boot_records as boot
else:
    import boot_records as boot


SHA = "ab" * 32
FAT = (b"mkfs.fat 4.2 (2021-01-31)\nfsck.fat 4.2 (2021-01-31)\n"
       b"esp.img: 7 files, 39044/383102 clusters\n")
LINES = (
    f"PAOS_LIVE_IMAGE_SHA256={SHA}\n".encode(),
    b"PASS PC Live QEMU UEFI removable USB, keyboard, display, refresh and guest poweroff\n",
    (f"PASS PC NO UART UEFI USB image_sha256={SHA} usb_bytes_read=512 "
     "home device refresh home guest-shutdown\n").encode(),
    b"PASS PC SYSTEM UEFI USB 4rltq English Chinese text guest-shutdown\n",
)
LOG = b"".join(LINES)


class BootRecords(unittest.TestCase):
    def reject(self, data, sha=SHA):
        with self.assertRaisesRegex(ValueError, "^invalid PC boot records$"):
            boot.verify(data, sha)

    def test_ordered_summaries_with_or_without_fat_output(self):
        self.assertIsNone(boot.verify(FAT + LOG, SHA))
        self.assertIsNone(boot.verify(LOG.replace(b"512", b"1"), SHA))

    def test_missing_duplicate_or_reordered(self):
        for line in LINES:
            self.reject(LOG.replace(line, b""))
            self.reject(LOG.replace(line, line * 2))
        for order in permutations(LINES):
            if order != LINES:
                self.reject(b"".join(order))

    def test_digest_must_be_canonical_and_independently_pinned(self):
        for sha in ("cd" * 32, SHA[:-1], SHA.upper(), SHA + "\n", SHA.encode(), None):
            self.reject(LOG, sha)
        for line in (LINES[0], LINES[2]):
            self.reject(LOG.replace(line, line.replace(SHA.encode(), b"0" * 64)))
        self.reject(LOG.replace(SHA.encode(), SHA.upper().encode()), SHA.upper())
        self.reject(LOG.replace(SHA.encode(), b"g" * 64), "g" * 64)

    def test_usb_read_count_is_positive_decimal(self):
        for number in (b"", b"0", b"01", b"-1", b"+1", b"5e2", b"1_2", b"18446744073709551616"):
            self.reject(LOG.replace(b"512", number))

    def test_exact_lines_without_injected_text_or_control_bytes(self):
        for fragment in (b"echo ", b"FAIL ", b"PASS ", b"\x00", b"\x1b[2K", b"\xff"):
            self.reject(LOG.replace(b"PASS PC", fragment + b"PASS PC", 1))
        for change in (LOG[:-1], LOG + b"\n", LOG.replace(b"\n", b"\r\n"), FAT + FAT + LOG,
                       LOG.replace(b"4rltq", b"4ltq"), LOG.replace(b"refresh ", b""),
                       LOG + b"physical=pass\n", b"." * boot.LIMIT + LOG, bytearray(LOG), None):
            self.reject(change)


if __name__ == "__main__":
    unittest.main()
