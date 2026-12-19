"""Exercise both USB launch paths up to a failing QMP handshake.
两种虚拟 USB 启动都在 QMP 握手时注入故障，不启动 QEMU 或访问设备。
"""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

if __package__:
    from . import boot_test as boot, no_uart, system_probe
else:
    import boot_test as boot
    import no_uart
    import system_probe


class UsbRegression(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.image = self.root / boot.IMAGE
        with self.image.open("wb") as stream:
            stream.truncate(192 * boot.LIMIT)
        self.evidence = self.root / "evidence"
        self.evidence.mkdir()
        self.variables = self.root / "base.fd"
        self.variables.write_bytes(b"fresh firmware")
        self.enterContext(patch.object(boot, "VARS", self.variables))
        # Route all simulated scratch spaces to the fixture, including /tmp.
        factory = tempfile.TemporaryDirectory
        self.enterContext(patch.object(tempfile, "TemporaryDirectory",
                                       side_effect=lambda **kw: factory(dir=self.root)))
        self.enterContext(patch.object(boot.time, "sleep"))
        self.enterContext(patch.object(boot.socket, "AF_UNIX", "local", create=True))
        self.attempts = []

    def launch(self, argv, *, cwd, stdin, **kwargs):
        self.assertEqual(stdin, boot.subprocess.DEVNULL)
        self.assertEqual(cwd.parent, self.root)
        self.assertEqual((cwd / "vars.fd").read_bytes(), b"fresh firmware")
        (cwd / "vars.fd").write_bytes(b"guest changed variables")
        (cwd / "qmp").touch()
        (cwd / "frame.ppm").write_bytes(b"private frame")
        if argv[argv.index("-serial") + 1] != "none":
            (cwd / "serial").write_bytes(b"PC READY\n")
        self.attempts.append((argv, cwd))
        return self.process

    def test_qmp_failure_cannot_publish_or_reuse_diagnostic_state(self):
        # Neither stale experiment media nor old serial observations are inputs.
        # 上次实验的状态卷和串口结果不可充当启动输入。
        (self.root / "state.fat").write_bytes(b"prior lab")
        log = self.evidence / "main-serial.log"
        log.write_bytes(b"PC READY\nPC STOP\n")
        for serial in (False, True):
            self.process = MagicMock()
            self.process.__enter__.return_value = self.process
            self.process.poll.return_value = None
            sock = MagicMock()
            sock.__enter__.return_value = sock
            sock.makefile.return_value = io.BytesIO(
                b'{"QMP":{}}\n{"id":"qmp_capabilities","error":{"class":"GenericError"}}\n')
            with self.subTest(serial=serial), patch.object(boot.subprocess, "Popen", self.launch), \
                    patch.object(boot.socket, "socket", return_value=sock) as socket_factory, \
                    self.assertRaisesRegex(RuntimeError, "QMP failed: qmp_capabilities"):
                if serial:
                    system_probe.run(self.image, self.evidence)
                else:
                    with no_uart.machine(self.image):
                        self.fail("accepted failed handshake")
            self.process.kill.assert_called_once()
            socket_factory.assert_called_once_with("local")
            argv, scratch = self.attempts[-1]
            sock.connect.assert_called_once_with(str(scratch / "qmp"))
            self.assertFalse(scratch.exists())
            self.assertEqual(list(self.evidence.iterdir()), [log])
            self.assertEqual(log.read_bytes(), b"PC READY\nPC STOP\n")
            self.assertEqual(self.variables.read_bytes(), b"fresh firmware")
            self.check_topology(argv, scratch, serial)
        self.assertNotEqual(self.attempts[0][1], self.attempts[1][1])

    def check_topology(self, argv, scratch, serial):
        def options(flag):
            return [argv[i + 1] for i, value in enumerate(argv) if value == flag]

        self.assertEqual(options("-nic"), ["none"])
        self.assertEqual(options("-monitor"), ["none"])
        self.assertEqual(options("-qmp"), [f"unix:{scratch}/qmp,server=on,wait=off"])
        self.assertEqual(options("-serial"), [f"file:{scratch}/serial" if serial else "none"])
        self.assertIn("-nodefaults", argv)
        self.assertIn("-no-reboot", argv)
        for flag in ("-net", "-netdev", "-kernel", "-initrd", "-append", "-bios", "-cdrom",
                     "-boot", "-hda", "-blockdev", "-virtfs", "-fsdev", "-readconfig"):
            self.assertNotIn(flag, argv)
        self.assertCountEqual(options("-drive"), [
            f"if=pflash,unit=0,format=raw,readonly=on,file={boot.CODE}",
            f"if=pflash,unit=1,format=raw,file={scratch}/vars.fd",
            f"if=none,id=usb,format=raw,readonly=on,file={self.image}"])
        self.assertCountEqual(options("-device"), [
            "qemu-xhci,id=xhci", "usb-kbd,bus=xhci.0,id=keyboard",
            "usb-storage,bus=xhci.0,id=live,drive=usb,removable=on"])
