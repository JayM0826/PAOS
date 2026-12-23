"""Portable boot boundaries with file fixtures. / 仅用普通文件验证独立启动边界。"""
import ast
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from distribution.fabric import image_pack


HERE = Path(__file__).resolve().parent
INIT = (HERE / "init.sh").read_text(encoding="utf-8")
BUILD = (HERE.parent / "pc/build.sh").read_text(encoding="utf-8")


class Image(unittest.TestCase):
    def test_allowlist(self):
        table = BUILD.split("image_pack.ASSISTANT = ", 1)[1].split("\nimage_pack.package", 1)[0]
        modules = ast.literal_eval(table)
        self.assertEqual(modules, {"standalone": ("__init__", "guest", "panel"),
                                   "assistant": ("__init__", "core", "keyboard", "panel"),
                                   "fabric": ("jobs", "panel"),
                                   "inference": ("__init__", "budget")})
        with tempfile.TemporaryDirectory() as tmp:
            for folder, names in modules.items():
                dest = Path(tmp) / folder
                image_pack.guest_code(HERE.parent / folder, dest, names)
                self.assertEqual({p.name for p in dest.iterdir()}, {name + ".py" for name in names})
        self.assertIn('distribution.standalone.panel "$root/$target"', BUILD)
        self.assertIn('drivers=(evdev xhci_pci hid_generic usbhid)', BUILD)
        self.assertIn('set paos_mode=PAOS_STANDALONE', BUILD)

    def test_mounts_and_launch(self):
        self.assertEqual(re.findall(r"^/busybox mount -t (\w+)", INIT, re.M),
                         ["devtmpfs", "proc", "sysfs", "tmpfs", "tmpfs"])
        self.assertIn('size=64m,nr_inodes=1024,"$private" tmpfs /state', INIT)
        self.assertIn('grant 0400 "$key"', INIT)
        self.assertIn('grant 0600 /dev/fb0', INIT)
        self.assertIn('--reuid=1101 --regid=1101 --clear-groups --bounding-set=-all', INIT)
        self.assertIn('--no-new-privs /usr/bin/python3 -EsBu -m distribution.standalone.guest\n', INIT)
        self.assertIn('[ "$status" = 0 ] || fail runtime\n/busybox poweroff -f', INIT)
        # The ordinary desktop must not load a firmware transport.
        # 只有显式标记的 Full 无盘来宾可装载固件传输。
        self.assertIn('if [ "$module" = /drivers/qemu_fw_cfg.ko ] && [ "$core_lab" != yes ]; then continue; fi', INIT)
        before, trial = INIT.split('if [ "$core_lab" = yes ]; then')
        lab, after = trial.split('\nif [ "$local_disk" = yes ]; then local_volume; fi')
        self.assertEqual(before.count("fw_cfg"), 1)
        self.assertNotIn("fw_cfg", after)
        self.assertIn('for name in app pin; do', lab)
        self.assertLess(lab.index('|| fail seal'), lab.index('--reuid=1101'))
        self.assertIn('mode=000,nosuid,nodev,noexec tmpfs /sys/firmware/qemu_fw_cfg', lab)
        for value in ("/persist", "blkid", "mkfs", "/dev/sd", "/dev/nvme", "swapon"):
            self.assertNotIn(value, INIT)

    @unittest.skipUnless(Path("/bin/bash").is_file(), "Linux PC image builder")
    def test_unexpected_driver(self):
        guard = BUILD.split('driver_plan "${3:-}" < "$work/deps" > "$work/plan"\n', 1)[1]
        guard = guard.split(': > "$root/load"', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            for path in ("usb/host/xhci-pci", "hid/usbhid/usbhid", "usb/storage/usb-storage",
                         "net/ethernet/e1000", "nvme/host/nvme", "firmware/qemu_fw_cfg"):
                with self.subTest(path=path):
                    (Path(tmp) / "plan").write_text(f"insmod /lib/modules/v/kernel/drivers/{path}.ko\n")
                    script = 'set -eu\nwork=.\nfail() { exit 9; }\nset -- a b --standalone\n' + guard
                    result = subprocess.run(["/bin/bash", "-c", script], cwd=tmp, timeout=5)
                    self.assertEqual(result.returncode, 0 if path.startswith(("usb/host", "hid/")) else 9)


@unittest.skipUnless(Path("/bin/busybox").is_file(), "Debian PC image builder")
class Admission(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def shell(self, script, expected):
        result = subprocess.run(["/bin/busybox", "sh", "-c", "set -eu\n" + script],
                                cwd=self.root, timeout=4, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), expected)

    def test_usb(self):
        check = INIT[INIT.index("eligible()"):INIT.index("# Firmware")]
        check = check.replace("/sys/class/input", "./input").replace("/dev/input", "./input")
        check = check.replace('/busybox sleep "$delay"', ":").replace('[ -c "$key" ]', '[ -d "$key" ]')
        check += '\ngrant() { echo "$1 $2"; }\nkeyboard\necho "$PAOS_KEYBOARD"'
        self.shell(check, "0")
        for n in range(2):
            event = self.root / f"input/event{n}/device"
            (event / "id").mkdir(parents=True)
            (event / "capabilities").mkdir()
            for bus, mask in (("0011", "ffffffffffffffff"), ("0003", "0"),
                              ("0003", "x"), ("0003", "fffffffffffffffff"),
                              ("0003", "207f07fd3ff03f8"), ("0003", "0 ffffffffffffffff")):
                (event / "id/bustype").write_text(bus + "\n")
                (event / "capabilities/key").write_text(mask + "\n")
                unique = n + int(bus == "0003" and mask.startswith("0 ")) == 1
                self.shell(check, "0400 ./input/event0\n1" if unique else "0")

    def test_core_markers(self):
        gate = INIT[INIT.index("core_lab=no"):INIT.index("while read -r module")]
        gate = gate.replace("/standalone-init", "./unified").replace("/sys/class/dmi/id/", "./")
        gate = gate.replace("/busybox cat", "cat")
        (self.root / "product_serial").write_text("PAOS-CORE-220")
        (self.root / "sys_vendor").write_text("QEMU")
        def check(local, expected):
            self.shell("local_disk=" + local + "\n" + gate + 'echo "$core_lab"', expected)
        check("no", "no")
        (self.root / "unified").touch()
        check("no", "yes")
        check("yes", "no")
        (self.root / "sys_vendor").write_text("other")
        check("no", "no")
        (self.root / "sys_vendor").write_text("QEMU")
        (self.root / "product_serial").write_text("other")
        check("no", "no")

    def test_network(self):
        check = INIT[INIT.index("set -- /sys/class/net"):INIT.index('if [ "$core_lab" = yes ]; then')]
        check = check.replace("/sys/class/net", "./net")
        script = 'fail() { echo "$1"; exit 0; }\n' + check + '\necho ok'
        self.shell(script, "network")
        lo = self.root / "net/lo"
        lo.mkdir(parents=True)
        for flags, expected in (("0x9", "network"), ("0x8", "ok")):
            (lo / "flags").write_text(flags + "\n")
            self.shell(script, expected)
        (lo.parent / "eth0").mkdir()
        self.shell(script, "network")
