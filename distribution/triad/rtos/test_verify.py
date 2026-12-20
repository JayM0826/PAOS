# SPDX-License-Identifier: Apache-2.0
"""Check the RTOS UART expectations, independently of both toolchains."""

import unittest

from distribution.triad.rtos.verify import CASES, READY, check


class UartOracle(unittest.TestCase):
    def test_exact_replies(self):
        for _, expected in CASES:
            record = b"boot\r\n" + READY + b"\n" + expected
            check(record + b"\n", expected)

    def test_missing_duplicate_truncated_or_extra_reply(self):
        for _, expected in CASES:
            record = READY + b"\n" + expected + b"\n"
            for malformed in [expected, b"prefix " + record, record * 2, record[:-1], record + b"\nDENY\n",
                              record.replace(b"\n", b"\r\n"), record.replace(b"12", b"99")]:
                with self.assertRaises(ValueError):
                    check(malformed, expected)


if __name__ == "__main__":
    unittest.main()
