"""Synthetic QMP and RGB frames only. / 只用合成 QMP 记录和截图，不启动虚拟机。"""
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from PIL import Image

if __package__:
    from . import no_uart as lab
else:
    import no_uart as lab


def frame(sample=None, graphical=True):
    image = Image.new("RGB", (800, 600))
    if graphical:
        image.paste((10, 230, 190), (48, 96, 748, 128))
    y = 180 if sample is None else 390
    x = 80 + 30 * (sample or 0)
    image.paste("white", (x, y, x + 25, y + 30))
    return image


class Replay:
    """Only QMP and screen methods. No serial helpers. / 不提供串口或标记读取方法。"""

    def __init__(self):
        self.image = Path("/out") / lab.boot.IMAGE
        self.initial_vars = b"fixture"
        self.keys = ""
        self.process = Mock()
        self.process.poll.return_value = None
        self.process.wait.return_value = 0
        self.events = []
        self.reason = "guest-shutdown"
        self.stopped = True
        self.stats = dict(rd_bytes=8192, wr_bytes=0, rd_operations=16, wr_operations=0)
        self.chars = [dict(label="compat_monitor0")]
        self.readonly = True
        self.frames = [frame(None, False), frame(), frame(1), frame(2), frame()]
        self.quit = False

    def shot(self, name):
        return self.frames.pop(0)

    def key(self, key):
        self.keys += key
        if key == "q" and self.reason:
            self.events.append(dict(event="SHUTDOWN", data=dict(guest=True, reason=self.reason)))

    def qmp(self, cmd, **kwargs):
        if cmd == "query-chardev":
            return self.chars
        if cmd == "qom-list":
            return [dict(name="live", type="child<usb-storage>"), dict(name="keyboard", type="child<usb-kbd>")]
        if cmd == "query-block":
            return [dict(device="usb", inserted=dict(ro=self.readonly, drv="raw", file=str(self.image)))]
        if cmd == "query-blockstats":
            return [dict(device="usb", stats=self.stats)]
        if cmd == "query-status":
            if self.stopped and self.keys.endswith("q"):
                return dict(running=False, status="shutdown")
            return dict(running=True, status="running")
        if cmd == "quit":
            self.quit = True
            return
        raise AssertionError(cmd)


class NoUart(unittest.TestCase):
    def setUp(self):
        self.vm = Replay()
        # Glyph rasterization is a builder check. Assert exact expected labels below.
        # 本地核对字形比对参数，真实字体由构建容器验证。
        self.labels = self.enterContext(patch.object(lab.visual, "displayed"))
        self.enterContext(patch.object(lab.boot, "digest", return_value="c" * 64))

    def test_command(self):
        root = Path("/tmp/private")
        with patch.object(lab.boot, "regular", return_value=192 * lab.boot.LIMIT):
            args = lab.command(self.vm.image, root)
        self.assertEqual(args[args.index("-serial") + 1], "none")
        self.assertEqual(args.count("-serial"), 1)
        self.assertIn("-nodefaults", args)
        self.assertIn("-no-shutdown", args)
        self.assertEqual(args[args.index("-nic") + 1], "none")
        self.assertEqual([args[i+1] for i, option in enumerate(args) if option == "-drive"], [
            f"if=pflash,unit=0,format=raw,readonly=on,file={lab.boot.CODE}",
            f"if=pflash,unit=1,format=raw,file={root}/vars.fd",
            f"if=none,id=usb,format=raw,readonly=on,file={self.vm.image}"])
        for forbidden in ("-kernel", "-initrd", "-bios", "-cdrom", "-hda", "-append", "-boot"):
            self.assertNotIn(forbidden, args)

    def test_home_device_refresh_return_and_poweroff(self):
        self.assertEqual(lab.exercise(self.vm), 8192)
        self.assertEqual(self.vm.keys, "1r0q")
        self.assertTrue(self.vm.quit)
        self.assertEqual([call.args[1] for call in self.labels.call_args_list], [
            "Local session", "Memory", "/proc/meminfo", 1, "Memory", "/proc/meminfo", 2, "Local session"])

    def test_firmware_or_unmatched_glyphs_time_out_without_keys(self):
        self.labels.side_effect = RuntimeError("wrong glyphs")
        with patch.object(lab.time, "monotonic", side_effect=[0, 1, 2, 181]), self.assertRaises(TimeoutError):
            lab.exercise(self.vm)
        self.assertFalse(self.vm.keys)

    def test_stale_refresh(self):
        self.vm.frames[3] = frame(1)
        with self.assertRaises(RuntimeError):
            lab.exercise(self.vm)
        self.assertEqual(self.vm.keys, "1r")

    def test_negative_controls(self):
        for field, value in (("chars", [dict(label="serial0")]), ("readonly", False),
                             ("reason", None), ("reason", "host-qmp-quit")):
            vm = Replay()
            setattr(vm, field, value)
            with self.subTest(field=field, value=value), self.assertRaises(RuntimeError):
                lab.exercise(vm)
        for key, value in (("rd_bytes", 0), ("wr_bytes", 1), ("rd_operations", 0), ("wr_operations", 1),
                           ("rd_bytes", True), ("wr_bytes", False)):
            vm = Replay()
            vm.stats[key] = value
            with self.subTest(counter=key), self.assertRaises((RuntimeError, ValueError)):
                lab.exercise(vm)
        self.vm.process.wait.return_value = 1
        with self.assertRaises(RuntimeError):
            lab.exercise(self.vm)

    def test_missing_poweroff_state_times_out(self):
        self.vm.stopped = False
        with patch.object(lab.time, "monotonic", side_effect=[0] * 10 + [31]), \
                patch.object(lab.time, "sleep"), self.assertRaises(TimeoutError):
            lab.exercise(self.vm)
        self.assertFalse(self.vm.quit)
