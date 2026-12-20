"""Exercise the guest state machine on Linux pipes. / Linux 管道测试访客状态机。"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


SOURCE = Path(__file__).with_name("init.c")
START = b"DELEGATE 1 30\n"
ACCEPT = b"ACCEPT 1\nPOLL 1\n"
COMMAND = b"SET 1 ON\n"
ACK = b"ACK 1 ON\n"
DONE = b"STORED 1\n"


class EdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.binary = Path(temp.name) / "edge"
        subprocess.run(["cc", "-std=c11", "-DEDGE_HOST_TEST", "-O2",
                        "-Wall", "-Wextra", "-Werror", SOURCE, "-o", cls.binary],
                       check=True, timeout=30)

    def exchange(self, inputs, expected):
        result = subprocess.run([self.binary], input=inputs, capture_output=True,
                                timeout=3, check=True)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout, b"EDGE READY\n" + expected)

    def test_receipt_survives_repeated_fetch(self):
        for reading in [b"0", b"12", b"29"]:
            with self.subTest(reading=reading):
                self.exchange(START + b"LUX 1 " + reading + b"\n" + ACK + b"FETCH 1\n" * 2,
                              ACCEPT + COMMAND + DONE + (b"RESULT 1 " + reading + b" ON\n") * 2)

    def test_threshold_consumes_delegation(self):
        for reading in [b"30", b"31", b"65535"]:
            with self.subTest(reading=reading):
                self.exchange(START + b"LUX 1 " + reading + b"\nLUX 1 29\n" + START + ACK,
                              ACCEPT + b"DENY\n" * 4)

    def test_invalid_samples_cannot_trigger_actuation(self):
        for value in [b"", b"01", b"65536", b"4294967296", b"-1", b"+1", b"1 ", b" 1",
                      b"1\0", b"1\xff", b"1.0", b"1\rLUX 1 2"]:
            with self.subTest(value=value):
                self.exchange(START + b"LUX 1 " + value + b"\nLUX 1 3\n",
                              ACCEPT + b"DENY\n" + COMMAND)

    def test_replay_wrong_phase_and_wrong_task(self):
        self.exchange(b"DELEGATE 1 29\nDELEGATE 2 30\nFETCH 1\nLUX 1 3\n" +
                      START * 2 + ACK + b"LUX 2 3\nLUX 1 2\nLUX 1 2\n" +
                      b"ACK 2 ON\nACK 1 OFF\nFETCH 1\n" + ACK * 2 +
                      START + b"FETCH 2\nFETCH 1\n",
                      b"DENY\n" * 4 + ACCEPT + b"DENY\n" * 3 + COMMAND +
                      b"DENY\n" * 4 + DONE + b"DENY\n" * 3 + b"RESULT 1 2 ON\n")

    def test_framing_no_tail_injection(self):
        self.exchange(b"\n" + b"x" * 300 + START + b"\0" + START +
                      b"DELEGATE 1 30\r\n" + START + b"LUX 1 0",
                      b"DENY\n" * 4 + ACCEPT)

    def test_flood_ends_session(self):
        self.exchange(b"x" * 1024 + b"\n" + START, b"DENY\n")

    def test_session_budget(self):
        self.exchange(b"?\n" * 32 + START, b"DENY\n" * 32)


if __name__ == "__main__":
    unittest.main()
