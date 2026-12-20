"""No physical UART or host memory reads. / 不接触物理串口或读取宿主内存。"""
import os
import select
import stat
import subprocess
import sys
import unittest
from threading import Lock
from unittest.mock import Mock, call, patch

from distribution.fabric import jobs


class Jobs(unittest.TestCase):
    def test_canonical_sample(self):
        for total, available in [(8192, 0), (8192, 8192), (786432, 786432)]:
            line = f"SAMPLE 1 {total} {available}"
            self.assertEqual(jobs.parse_sample(line), (total, available))
            with patch.object(jobs, "_local", return_value=(line + "\n").encode()) as local:
                self.assertEqual(jobs.sample(), line)
                local.assert_called_once_with("sample")

    def test_invalid_frames_do_not_launch(self):
        good = "SAMPLE 1 10000 2000"
        with patch.object(jobs, "_local") as local:
            for bad in [None, False, b"SAMPLE 1 10000 2000", good + "\n", good + "\0",
                        good + " extra", " " + good, "SAMPLE 01 10000 2000", "SAMPLE 2 10000 2000",
                        "SAMPLE 1 0 0", "SAMPLE 1 8191 0", "SAMPLE 1 786433 0",
                        "SAMPLE 1 010000 1", "SAMPLE 1 10000 00", "SAMPLE 1 10000 +1",
                        "SAMPLE 1 10000 １", "SAMPLE 1 10000 10001", "SAMPLE 1 10000 " + "7"*4096]:
                with self.subTest(frame=str(bad)[:50]), self.assertRaises(ValueError):
                    jobs.classify(bad)
            local.assert_not_called()

    def test_bad_helper_response_is_not_a_result(self):
        for output in [b"SAMPLE 1 10000 1000", b"SAMPLE 1 10000 1000\n\n", b"\xff\n"]:
            with patch.object(jobs, "_local", return_value=output):
                with self.assertRaises(ValueError):
                    jobs.sample()
                with self.assertRaises(ValueError):
                    jobs.classify("SAMPLE 1 10000 1000")

    def test_fixed_local_commands_and_threshold(self):
        with patch.object(subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            for available, status in [(0, "LOW"), (1999, "LOW"), (2000, "NORMAL"), (9999, "NORMAL")]:
                result = jobs.classify(f"SAMPLE 1 10000 {available}")
                self.assertEqual(result, f"RESULT 1 {status}")
                self.assertEqual(jobs.parse_result(result), status)
            fixed = call(["/bin/fabric-route", "route"], env={}, timeout=7,
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(run.call_args_list, [fixed] * 4)

    def test_failed_route_never_classifies(self):
        with patch.object(subprocess, "run") as run:
            for code, err in [(1, b""), (-9, b""), (0, b"stderr")]:
                run.return_value = subprocess.CompletedProcess([], code, b"", err)
                with self.assertRaises(ValueError):
                    jobs.classify("SAMPLE 1 10000 1999")
            run.side_effect = subprocess.TimeoutExpired("helper", 7)
            with self.assertRaises(TimeoutError):
                jobs.classify("SAMPLE 1 10000 2000")

    def test_result_rejected_before_opening_port(self):
        with patch.object(jobs, "_open_uart") as uart:
            for bad in [None, b"RESULT 1 NORMAL", "RESULT 01 LOW", "RESULT 2 NORMAL", "RESULT 1 UNKNOWN",
                        "RESULT 1 LOW\n", "RESULT 1 NORMAL\0", "RESULT 1 LOW\nSTOP", "ACK 1 NORMAL"]:
                with self.subTest(frame=bad), self.assertRaises(ValueError):
                    jobs.display(bad)
            uart.assert_not_called()


class Uart(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(jobs, "_show", Lock()))
        self.output = self.enterContext(patch("builtins.print"))
        self.enterContext(patch.object(jobs, "_open_uart", return_value=55))
        self.closed = self.enterContext(patch.object(os, "close"))
        self.read = self.enterContext(patch.object(os, "read"))
        self.write = self.enterContext(patch.object(os, "write", side_effect=lambda _, b: len(b)))
        self.wait = self.enterContext(patch.object(select, "select",
                                                   side_effect=lambda r, w, e, t: ([] if w else r, w, e)))

    def test_split_reply_and_shutdown(self):
        self.read.side_effect = [b"READY ", b"MICRO\n", b"ACK 1 L", b"OW\n", b"BYE MICRO\n"]
        self.assertEqual(jobs.display("RESULT 1 LOW"), "ACK 1 LOW")
        self.closed.assert_called_once_with(55)
        with self.assertRaises(ValueError):
            jobs.display("RESULT 1 LOW")
        self.assertEqual(self.write.call_args_list, [call(55, b"SHOW 1 LOW\n"), call(55, b"STOP\n")])

    def test_no_retry_after_wrong_ack(self):
        self.read.side_effect = [b"READY MICRO\n", b"ACK 1 LOW\n"]
        for _ in range(2):
            with self.assertRaises(ValueError):
                jobs.display("RESULT 1 NORMAL")
        self.write.assert_called_once_with(55, b"SHOW 1 NORMAL\n")
        self.closed.assert_called_once_with(55)

    def test_no_early_or_trailing_frame(self):
        self.read.return_value = b"READY MICRO\nA"
        with self.assertRaises(ValueError):
            jobs.display("RESULT 1 NORMAL")
        self.write.assert_not_called()
        self.assertEqual(self.output.call_args_list, [
            call("FABRIC UART ready", flush=True),
            call("FABRIC UART failed READY", flush=True),
        ])

    def test_partial_write_consumes_attempt(self):
        self.read.return_value = b"READY MICRO\n"
        self.write.side_effect = None
        self.write.return_value = 3
        with self.assertRaises(OSError):
            jobs.display("RESULT 1 LOW")
        with self.assertRaises(ValueError):
            jobs.display("RESULT 1 LOW")
        self.write.assert_called_once()

    def test_expired_before_write(self):
        self.read.return_value = b"READY MICRO\n"
        with patch.object(jobs.time, "monotonic", side_effect=[10, 11, 18]):
            with self.assertRaises(TimeoutError):
                jobs.display("RESULT 1 NORMAL")
        self.write.assert_not_called()

    def test_missing_bye(self):
        self.read.side_effect = [b"READY MICRO\n", b"ACK 1 NORMAL\n", b""]
        with self.assertRaises(ValueError):
            jobs.display("RESULT 1 NORMAL")
        self.output.assert_called_with("FABRIC UART failed BYE", flush=True)
        self.closed.assert_called_once_with(55)

    def test_revoked_while_waiting_for_micro(self):
        self.read.return_value = b"READY MICRO\n"
        check = Mock(side_effect=PermissionError("revoked"))
        with self.assertRaises(PermissionError):
            jobs.display("RESULT 1 LOW", before_write=check)
        check.assert_called_once_with()
        self.write.assert_not_called()
        self.closed.assert_called_once_with(55)

    def test_recheck_cannot_extend_deadline(self):
        self.read.return_value = b"READY MICRO\n"
        check = Mock(return_value=None)
        with patch.object(jobs.time, "monotonic", side_effect=[1, 1, 1, 1, 1, 3]):
            with self.assertRaises(TimeoutError):
                jobs.display("RESULT 1 NORMAL", before_write=check)
        check.assert_called_once_with()
        self.write.assert_not_called()


@unittest.skipUnless(sys.platform == "linux", "Linux guest virtio port")
class Port(unittest.TestCase):
    def setUp(self):
        for name in ("getuid", "geteuid", "getgid", "getegid"):
            self.enterContext(patch.object(os, name, return_value=1101))
        self.enterContext(patch.object(os, "getgroups", return_value=[]))
        self.open = self.enterContext(patch.object(os, "open", return_value=55))
        self.info = self.enterContext(patch.object(os, "fstat"))
        self.close = self.enterContext(patch.object(os, "close"))

    def test_only_named_private_character_port(self):
        self.info.return_value = Mock(st_mode=stat.S_IFCHR | 0o600, st_uid=1101, st_gid=1101)
        self.assertEqual(jobs._open_uart(), 55)
        self.open.assert_called_once_with("/dev/paos-micro", os.O_RDWR | os.O_NOCTTY |
                                          os.O_NOFOLLOW | os.O_NONBLOCK)
        self.info.assert_called_once_with(55)
        self.close.assert_not_called()

    def test_reject_other_process_identities_before_open(self):
        for name, value in [("getuid", 0), ("geteuid", 0), ("getgid", 0), ("getegid", 0),
                            ("getgroups", [1101])]:
            with patch.object(os, name, return_value=value), self.assertRaises(PermissionError):
                jobs._open_uart()
        self.open.assert_not_called()

    def test_reject_wrong_device_type_owner_or_mode(self):
        for mode, owner, group in [(stat.S_IFREG | 0o600, 1101, 1101), (stat.S_IFCHR | 0o660, 1101, 1101),
                                   (stat.S_IFCHR | 0o600, 0, 1101), (stat.S_IFCHR | 0o600, 1101, 0)]:
            self.info.return_value = Mock(st_mode=mode, st_uid=owner, st_gid=group)
            with self.assertRaises(PermissionError):
                jobs._open_uart()
            self.close.assert_called_once_with(55)
            self.close.reset_mock()


if __name__ == "__main__":
    unittest.main()
