"""Bounded operator inventory. / 受限操作员资源计数。"""
from contextlib import nullcontext
import sys
import unittest
from unittest.mock import patch

from . import resource_status as status


class ResourceStatus(unittest.TestCase):
    def test_exact_counts_without_opening_entries(self):
        for kind, field, path in (("process", "threads", "/proc/self/task"),
                                  ("network", "interfaces", "/sys/class/net"),
                                  ("device", "block_devices", "/sys/block")):
            with self.subTest(kind=kind), patch.object(sys, "platform", "linux"), \
                    patch.object(status.os, "scandir", return_value=nullcontext([object(), object()])) as read:
                self.assertEqual(status.snapshot(kind), {"kind": kind, field: 2})
                read.assert_called_once_with(path)

    def test_no_path_or_platform_fallback(self):
        with patch.object(status.os, "scandir") as read:
            with patch.object(sys, "platform", "linux"):
                for kind in (None, [], True, "self", "process/1", "/sys/block", "device\n"):
                    with self.assertRaises(ValueError):
                        status.snapshot(kind)
            with patch.object(sys, "platform", "win32"), self.assertRaises(ValueError):
                status.snapshot("network")
            read.assert_not_called()

    def test_absent_and_partial_reads_are_not_reported_as_zero(self):
        def interrupted():
            yield object()
            raise OSError("private")

        with patch.object(sys, "platform", "linux"), patch.object(status.os, "scandir") as read:
            read.side_effect = [FileNotFoundError("private"), nullcontext(interrupted()),
                                nullcontext([]), nullcontext([])]
            for kind in ("device", "network", "process"):
                with self.assertRaises(ValueError) as exc:
                    status.snapshot(kind)
                self.assertNotIn("private", str(exc.exception))
            self.assertEqual(status.snapshot("device"), dict(kind="device", block_devices=0))

    def test_scan_stops_at_first_excess_entry(self):
        over = iter(range(4098))
        with patch.object(sys, "platform", "linux"), patch.object(status.os, "scandir") as read:
            read.side_effect = [nullcontext(range(4096)), nullcontext(over)]
            self.assertEqual(status.snapshot("network")["interfaces"], 4096)
            with self.assertRaises(ValueError):
                status.snapshot("network")
            self.assertEqual(next(over), 4097)

    @unittest.skipUnless(sys.platform == "linux", "Linux procfs")
    def test_live_process(self):
        self.assertGreaterEqual(status.snapshot("process")["threads"], 1)
