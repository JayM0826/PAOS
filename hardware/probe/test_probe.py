"""Host fixtures for the inventory, report and QEMU oracle. / 板级报告与验收测试。"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from PIL import Image

from . import run


class TestProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.bin = Path(scratch.name) / "probe"
        subprocess.run(["gcc", "-DPROBE_HOST_TEST", "-O2", "-Wall", "-Wextra", "-Werror",
                        Path(__file__).with_name("probe.c"), "-o", cls.bin], check=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def report(self):
        output = subprocess.run([self.bin], cwd=self.root, capture_output=True,
                                timeout=4, check=True)
        self.assertNotIn(b"PRIVATE", output.stdout + output.stderr)
        return output.stdout

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def fixture(self):
        self.put("firmware/efi/fw_platform_size", b"64\n")
        self.put("class/graphics/fb0/name", b"EFI VGA\n")
        for i, code in enumerate(("030000", "0c0330", "010601")):
            self.put(f"bus/pci/devices/{i}/class", f"0x{code}\n".encode())
        self.put("bus/usb/devices/x:0/bInterfaceClass", b"08\n")
        for k, v in (("Class", "03"), ("SubClass", "01"), ("Protocol", "01")):
            self.put("bus/usb/devices/y:0/bInterface" + k, (v + "\n").encode())
        self.put("class/input/event0/device/id/bustype", b"0003\n")

    def test_fixture(self):
        self.fixture()
        self.put("bus/usb/devices/x/serial", b"PRIVATE\n")
        self.put("bus/pci/devices/3/class", b"0x010802\n")
        self.assertEqual(run.check(self.report(), True), run.expected(True))

    def test_invalid_or_absent(self):
        self.assertNotIn(b"=1 ", self.report())
        self.fixture()
        self.put("bus/pci/devices/3/class", b"0x010802\nPRIVATE\n")
        self.assertEqual(run.check(self.report(), False), run.expected(False))
        self.put("bus/usb/devices/y:0/bInterfaceProtocol", b"02\n")
        self.assertIn(b" keyboard=0 ", self.report())
        self.put("class/input/event0/device/id/bustype", b"0003\x00\n")
        self.assertIn(b" input=0 ", self.report())

    def test_reject_drift(self):
        self.fixture()
        data = self.report().lstrip()
        for bad in (b"X" + data, data.rstrip(), data + data, data + b"EXTRA\n"):
            with self.assertRaises(run.Failure):
                run.check(bad, False)
        with self.assertRaises(run.Failure):
            run.check(data, True)
        with self.assertRaises(run.Failure):
            run.screen(Image.new("RGB", (640, 480)), False)

    def test_screen(self):
        image = Image.new("RGB", (640, 480))
        image.paste("cyan", (0, 0, 80, 8))
        for start in range(40, 200, 20):
            image.paste("green", (10, start, 30, start + 10))
        run.screen(image, False)
        with self.assertRaises(run.Failure):
            run.screen(image, True)

    @unittest.skipIf(os.geteuid() == 0, "ordinary user only")
    def test_refuse_block_kernel(self):
        self.put("bzImage", b"fixture")
        config = Path(__file__).with_name("probe.config").read_bytes()
        for extra in (b"CONFIG_BLOCK=y\n", b"CONFIG_NET=y\n"):
            self.put("x86.config", config + extra)
            out = self.root / extra.decode().split("=")[0]
            result = subprocess.run(["bash", Path(__file__).with_name("image.sh"),
                                     self.root, out], timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((out / "probe.img").exists())
