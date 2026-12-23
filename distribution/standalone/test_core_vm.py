"""No VM, network or hardware. Check the pinned Core handoff with local doubles.
仅用本地替身检查摘要绑定和核心交接，不启动虚拟机、不联网、不操作实机。
"""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import core_vm as vm
from .test_run import HANDOFF


RAW = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}\n'
PIN = sha256(RAW).hexdigest()
MANIFEST = vm.app_manifest.parse(RAW, PIN)
RESULT = dict(id="org.demo.meter", view="available_mib", value=480, task="app.1")


def serial(**changes):
    body = json.dumps(dict(RESULT, **changes), sort_keys=True).encode("ascii")
    return HANDOFF + b"PAOS INIT core\r\nPAOS_CORE " + body + b"\r\nPAOS EXIT core 0\r\n"


@unittest.skipUnless(sys.platform == "linux", "Linux pipe semantics")
class Closure(unittest.TestCase):
    def test_exit_requires_eof(self):
        reader, writer = os.pipe()
        with os.fdopen(reader, "rb") as stream:
            with os.fdopen(writer, "wb", buffering=0) as other:
                with self.assertRaises(vm.Failure):
                    vm._closed(stream)
                other.write(b"x")
                with self.assertRaises(vm.Failure):
                    vm._closed(stream)
            vm._closed(stream)


class Protocol(unittest.TestCase):
    def test_offline_usb_and_only_fixed_firmware_inputs(self):
        args = vm.command(9, Path("/tmp/work"))
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertNotIn("-netdev", args)
        self.assertEqual(args[args.index("-serial")+1], "stdio")
        self.assertEqual(args[args.index("-smbios")+1], "type=1,serial=PAOS-CORE-220")
        self.assertEqual([args[i+1] for i, x in enumerate(args) if x == "-fw_cfg"],
                         ["name=opt/paos/app,file=app", "name=opt/paos/pin,file=pin"])
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/9", args)
        self.assertEqual(args.count("-drive"), 3)
        self.assertIn("usb-kbd,bus=xhci.0,id=keyboard", args)

    def test_exact_receipts(self):
        self.assertEqual(vm.trace(serial(), MANIFEST), RESULT)
        self.assertEqual(vm.trace(serial(value=0), MANIFEST)["value"], 0)
        total = dict(MANIFEST, view="total_mib")
        self.assertEqual(vm.trace(serial(view="total_mib", value=65536), total)["value"], 65536)
        with self.assertRaises(vm.Failure):
            vm.trace(serial(view="total_mib", value=0), total)

    def test_reject_unknown_or_mismatched_fields_and_lines(self):
        for raw in (serial(value=True), serial(value=-1), serial(value=65537), serial(value=1.5),
                    serial(view="total_mib"), serial(id="org.other.meter"), serial(task="app.2"),
                    serial(task="../hidden"), serial(extra="hidden"), serial()*2,
                    serial().replace(b'{"id"', b'{"id": "hidden", "id"'),
                    serial().replace(b"USB", b"SATA"), serial().replace(b"EXIT core 0", b"EXIT core 1"),
                    serial().replace(b"PAOS_CORE", b"hidden\nPAOS_CORE"), serial()+b"hidden\n",
                    b"hidden\n"+serial(), serial().replace(b'{"id"', b'{"hidden"'), b"x"*8193):
            with self.assertRaises(vm.Failure) as error:
                vm.trace(raw, MANIFEST)
            self.assertNotIn("hidden", str(error.exception))

    def test_reject_bad_pin_before_opening_image(self):
        with patch.object(vm.usb, "snapshot") as snapshot, self.assertRaises(ValueError):
            vm.run(None, "0"*64, None, RAW, "f"*64)
        snapshot.assert_not_called()


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Boot(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.image = self.root / "full.img"
        self.image.write_bytes(b"set paos_mode=PAOS_UNIFIED\n"*2)
        self.evidence = self.root / "evidence"
        self.args = self.image, "a"*64, self.evidence, RAW, PIN
        self.app = self.root / "manifest.json"
        self.app.write_bytes(RAW)
        self.app.chmod(0o600)
        self.argv = ["--app", str(self.app), "--pin", PIN, "--sha256", "a"*64,
                     str(self.image), str(self.evidence)]

    def test_cli_refuses_nonregular_paths_and_duplicate_pins(self):
        alias = self.root / "link"
        alias.symlink_to(self.app)
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        with patch.object(vm, "run", return_value=RESULT) as launch:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(vm.main(self.argv), 0)
            launch.assert_called_once_with(*self.args)
            launch.reset_mock()
            for path in (fifo, alias, self.root):
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(vm.main(["--app", str(path), *self.argv[2:]]), 1)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(vm.main(self.argv + ["--pin", PIN]), 1)
            launch.assert_not_called()

    def simulate(self, powered=True, written=0, tail=b""):
        machine = Mock()
        machine._read.return_value = {"QMP": {}}
        machine.events = [dict(event="SHUTDOWN", data=dict(guest=powered, reason="guest-shutdown"))]
        machine.qmp.side_effect = [
            {}, dict(status="shutdown", running=False), [dict(device="usb", inserted=dict(ro=True))],
            [dict(device="usb", stats=dict(rd_bytes=4096, wr_bytes=written))], None]

        def start(args, cwd, **kwargs):
            self.assertEqual((cwd / "app").read_bytes(), RAW)
            self.assertEqual((cwd / "pin").read_bytes(), PIN.encode("ascii"))
            self.assertNotIn(PIN, str(args))
            self.assertNotIn("org.demo.meter", str(args))
            (cwd / "qmp").touch()
            read, write = os.pipe()
            with os.fdopen(write, "wb") as out:
                out.write(serial()+tail)
            process = Mock(stdin=io.BytesIO(), stdout=os.fdopen(read, "rb"))
            process.poll.return_value = None
            process.wait.return_value = 0
            return process

        with ExitStack() as stack:
            stream = stack.enter_context(self.image.open("rb"))
            stack.enter_context(patch.object(vm.usb, "snapshot", return_value=stream.fileno()))
            stack.enter_context(patch.object(vm.usb.disk, "verify_gpt"))
            stack.enter_context(patch.object(vm.usb.boot, "VM", return_value=machine))
            stack.enter_context(patch.object(vm.usb.boot, "VARS", Mock(read_bytes=lambda: b"")))
            stack.enter_context(patch.object(vm.subprocess, "Popen", side_effect=start))
            stack.enter_context(patch.object(vm.socket, "socket"))
            return vm.run(*self.args)

    def test_no_overwrite_or_retry(self):
        self.assertEqual(self.simulate(), RESULT)
        report = json.loads((self.evidence / "core_vm.json").read_bytes())
        self.assertEqual(report["app_sha256"], PIN)
        self.assertEqual(report["result"], RESULT)
        self.assertIs(report["guest_poweroff"], True)
        self.assertEqual(report["usb_write_bytes"], 0)
        with self.assertRaises(FileExistsError):
            self.simulate()

    def test_reject_host_shutdown(self):
        with self.assertRaises(vm.Failure):
            self.simulate(powered=False)

    def test_reject_media_write(self):
        with self.assertRaises(vm.Failure):
            self.simulate(written=512)

    def test_failed_probe_does_not_log_serial(self):
        with self.assertRaises(vm.Failure):
            self.simulate(tail=b"hidden")
        self.assertEqual((self.evidence / "core_vm.json").read_bytes(), b"")
