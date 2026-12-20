# SPDX-License-Identifier: Apache-2.0
"""Test strict UART0 probe reports. / 严格验证串口探测记录。"""

import unittest

from distribution.triad.rtos.verify_probe import REPORT, READY, check


class ProbeOracle(unittest.TestCase):
    def test_separate_backends(self):
        for backend, report in REPORT.items():
            check(b"boot\r\n" + READY + report, backend, 0)
            check(READY + 4 * b"DENY\n" + report, backend, 4)

    def test_reject_early_protocol_frames(self):
        for backend, report in REPORT.items():
            for prefix in (b"ACK 1 ON", b"LUX 1 12", b"DENY", b"SET 1 ON",
                           b"PROBE 1", b"POLL 1", b"MICRO READY", b"log> ACK 1 ON"):
                with self.assertRaises(ValueError):
                    check(prefix + b"\n" + READY + report, backend, 0)

    def test_reject_invalid_records(self):
        for backend, report in REPORT.items():
            other = next(r for r in REPORT.values() if r != report)
            record = READY + b"DENY\n" + report
            for invalid in (record[:-1], b"prefix" + record, record * 2,
                            b"PROBE FAILED\n" + record, b"MICRO READY\n" + record,
                            record.replace(report, other), record + b"ACK 1 ON\n",
                            READY + report, record.replace(b"DENY", b"ACK 1 ON")):
                with self.assertRaises(ValueError):
                    check(invalid, backend, 1)
