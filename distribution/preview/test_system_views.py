"""Full aggregate view checks. / Full 汇总视图验证。"""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .system_views import sample


class Views(unittest.TestCase):
    def test_no_arbitrary_path(self):
        with patch("os.scandir", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                sample("../proc.read")

    def test_unavailable(self):
        with patch("os.scandir", side_effect=PermissionError("private")):
            for cap in ("process.read", "network.read", "devices.read"):
                with self.assertRaisesRegex(ValueError, "^view unavailable$"):
                    sample(cap)

    @unittest.skipUnless(sys.platform == "linux", "Linux Full")
    def test_real(self):
        for key, field in (("process", "processes"), ("network", "interfaces"),
                           ("devices", "block_devices")):
            (name, data), = sample(key + ".read")
            self.assertEqual(name, key + ".json")
            self.assertGreaterEqual(json.loads(data)[field], int(key == "process"))

    @unittest.skipUnless(sys.platform == "linux", "Linux sysfs")
    def test_network(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        net = root / "net"
        net.mkdir()
        (net / "bonding_masters").touch()
        for key, flags in (("private", "0x9\n"), ("hidden", "0x1003\n")):
            (root / key).mkdir()
            (root / key / "flags").write_text(flags)
            (net / key).symlink_to(root / key)
        import os
        scan = os.scandir
        with patch("os.scandir", side_effect=lambda _: scan(net)):
            self.assertEqual(sample("network.read"), [
                ("network.json", '{"interfaces":2,"non_loopback":1}')])
            self.assertEqual(sample("devices.read"), [("devices.json", '{"block_devices":2}')])
            (root / "private" / "flags").write_text("0x9\nmore")
            with self.assertRaises(ValueError):
                sample("network.read")
            for i in range(256):
                (net / str(i)).touch()
            self.assertEqual(sample("process.read"), [("process.json", '{"processes":256}')])
            (root / "private" / "flags").write_text("0x9\n")
            with self.assertRaises(ValueError):
                sample("network.read")
