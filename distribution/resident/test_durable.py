"""Exercise launch boundaries without a VM. / 不启动虚拟机的进程交接检查。"""
from contextlib import ExitStack, nullcontext
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from . import durable as d


DEVICE = {"desktop": "1" * 16, "edge": "2" * 16}
USB = 'BdsDxe: starting Boot0001 "UEFI QEMU USB" from PciRoot(0x0)/Pci(0x3,0x0)/USB(0x1,0x0)'


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class DurableTests(TestCase):
    """Synthetic guest records exercise the real scripts and evidence checker.
    合成来宾事件仅测试真实按键脚本及记录核对逻辑。
    """

    def setUp(self):
        self.stack = self.enterContext(ExitStack())
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.output = self.root / "out"
        self.output.mkdir(mode=0o700)
        self.store = self.root / "vault"
        self.image = self.root / "boot.img"
        self.image.write_bytes(b"x" * 192)
        self.micro = self.root / "micro.elf"
        self.micro.write_bytes(b"\x7fELF\x01\x01\x01" + bytes(9) +
                               b"\x02\x00\x28\x00\x01\x00\x00\x00" + bytes(32))
        self.pins = dict(image_sha256=hashlib.sha256(self.image.read_bytes()).hexdigest(),
                         micro_sha256=hashlib.sha256(self.micro.read_bytes()).hexdigest())
        self.enterContext(patch.object(d, "MIB", 1))
        self.enterContext(patch.object(d.resident.fabric, "launch", side_effect=AssertionError("VM")))
        self.keys = []
        self.enterContext(patch.object(d.resident, "press",
                                       side_effect=lambda _, key: self.keys.append(key)))
        self.fault = None
        self.order = []
        volumes = {}
        for role in d.resident.ROLES:
            (self.root / role).mkdir()
            (self.root / role / "ca.crt").write_bytes(b"fixture")
            fd = volumes[role] = os.memfd_create(role)
            self.stack.callback(os.close, fd)
            os.ftruncate(fd, d.STATE_SIZE)
        self.state = SimpleNamespace(generation=0, devices={}, root=self.root, volumes=volumes,
                                     begin=lambda: self.order.append("begin"), commit=self.commit,
                                     domain=hashlib.sha256(b"fixture").hexdigest())
        self.session = Mock(side_effect=lambda *a, **kw: nullcontext(self.state))
        package = sys.modules[__package__]
        self.enterContext(patch.object(package, "vault", SimpleNamespace(session=self.session),
                                       create=True))

        def boot(t, usb, elf):
            self.order.append("boot")
            t.stack.callback(self.order.append, "closed")
            self.assertEqual(os.pread(usb, 192, 0), self.image.read_bytes())
            self.assertEqual(os.pread(elf, 1024, 0), self.micro.read_bytes())
            t.control["desktop"] = Mock()

        def attach(t, role, line):
            t.micro = Mock()
            t.micro.poll.return_value = None

        def capture(t, event):
            (t.output / f"{t.index:03d}-{event.lower()}.ppm").write_bytes(b"test sample")

        self.enterContext(patch.object(d.resident.Trial, "boot", boot))
        self.enterContext(patch.object(d.resident.fabric.Lab, "react", attach))
        self.enterContext(patch.object(d.resident.Trial, "screen", capture))
        self.enterContext(patch.object(d.resident.Trial, "collect", lambda t, _: self.collect(t)))

    def commit(self, devices):
        self.assertEqual(self.order[-1], "closed")
        self.order.append("commit")
        if self.fault == "publication":
            raise OSError("uncertain")
        self.state.devices = dict(devices)
        self.state.generation += 1

    def collect(self, t):
        n = self.state.generation
        edge = [f"RESIDENT EDGE {n+1} {DEVICE['edge']} 1 {n}", "FABRIC UART ready",
                "RESIDENT PEER READY", "RESIDENT PEER DONE 1"]
        desktop = [f"RESIDENT READY {n+1} {DEVICE['desktop']} 1 {n}"]
        if n == 0 or self.fault == "regrant":
            desktop += ["RESIDENT CONFIRM", "RESIDENT ALLOWED"]
        desktop.append(f"RESIDENT DONE {n+1} edge")
        if self.fault == "timeout":
            raise TimeoutError()
        for role, events in (("desktop", desktop), ("edge", edge)):
            data = [USB, f"PAOS INIT {role} {d.resident.ROLES[role]}", *events,
                    "RESIDENT STOP", f"PAOS EXIT {role} 0"]
            raw = ("\r\n".join(data) + "\r\n").encode("ascii")
            if role == "edge" and self.fault == "peer":
                raw = raw.replace(b"PEER DONE 1", b"PEER DONE 0")
            if role == "desktop" and self.fault == "recorded-regrant":
                raw = raw.replace(b"RESIDENT DONE", b"RESIDENT ALLOWED\r\nRESIDENT DONE")
            (t.output / (role + ".log")).write_bytes(raw)
        for role, events in (("edge", edge[:-1]), ("desktop", desktop)):
            t.react(role, USB)
            t.react(role, f"PAOS INIT {role} {d.resident.ROLES[role]}")
            for line in events:
                t.react(role, line)
        t.react("edge", edge[-1])
        for role in ("desktop", "edge"):
            t.react(role, "RESIDENT STOP")
            t.react(role, f"PAOS EXIT {role} 0")
            t.check_exit(role, 0, False)

    def launch(self, create=True, approve=True, **pins):
        return d.run(self.image, self.micro, self.store, self.output, approve=approve, create=create,
                     **(self.pins | pins))

    def test_first_grant_then_reopen_without_grant(self):
        for n in range(3):
            self.output = self.root / f"out-{n}"
            self.output.mkdir(mode=0o700)
            self.keys.clear()
            result = self.launch(create=n == 0)
            self.assertEqual(result["completed"], n+1)
            self.assertEqual(result["boots"], n+1)
            self.assertEqual(result["tasks"], 1)
            self.assertEqual(result["grants"], int(n == 0))
            self.assertEqual(self.keys, ["ret", "q"] if n else ["a", "y", "ret", "q"])
            self.assertTrue(all(type(x) is int for x in result.values()))
            report = json.loads((self.output / "report.json").read_text())
            self.assertEqual(report["devices"], DEVICE)
            self.assertEqual(report["boot"]["completed"], n+1)
            self.assertEqual(self.state.devices, DEVICE)
        self.assertEqual(self.order, ["begin", "boot", "closed", "commit"] * 3)

    def test_bad_pins_never_open_vault(self):
        for overrides in (dict(image_sha256="0"*64), dict(micro_sha256="f"*64),
                          dict(image_sha256="A"*64), dict(micro_sha256=None)):
            with self.subTest(overrides=overrides), self.assertRaises(RuntimeError):
                self.launch(**overrides)
        self.session.assert_not_called()

    def test_no_implicit_approval_or_overwrites(self):
        for opts in (dict(approve=1), dict(approve=False), dict(create=1)):
            with self.assertRaises(RuntimeError):
                self.launch(**opts)
        self.store = self.output / "store"
        with self.assertRaises(RuntimeError):
            self.launch()
        self.store = self.root / "store"
        (self.output / "old").touch()
        with self.assertRaises(RuntimeError):
            self.launch()
        self.session.assert_not_called()

    def test_reject_wrong_epoch_scope_and_devices(self):
        for generation, create, devices in ((0, False, {}), (1, True, DEVICE), (1, False, {}),
                                            (1, False, dict.fromkeys(DEVICE, "0"*16)),
                                            (32, False, DEVICE), (True, False, DEVICE)):
            self.state.generation, self.state.devices = generation, devices
            with self.assertRaises(RuntimeError):
                self.launch(create=create)
        self.assertEqual(self.order, [])

    def test_aliasing_or_wrong_enrollment(self):
        desktop = self.state.volumes["desktop"]
        self.state.volumes["desktop"] = self.state.volumes["edge"]
        with self.assertRaises(RuntimeError):
            self.launch()
        self.state.volumes["desktop"] = desktop
        (self.root / "edge/ca.crt").write_bytes(b"wrong")
        with self.assertRaises(RuntimeError):
            self.launch()
        self.assertEqual(self.order, [])

    def test_disagreement_and_incomplete_launch_never_publish(self):
        self.state.generation = 1
        self.state.devices = dict(DEVICE)
        for fault in ("regrant", "peer", "recorded-regrant", "timeout", "publication"):
            self.order.clear()
            self.fault = fault
            self.output = self.root / fault
            self.output.mkdir(mode=0o700)
            with self.subTest(fault=fault), self.assertRaises((TimeoutError, ValueError,
                                                               RuntimeError, OSError)):
                self.launch(create=False)
            self.assertEqual(self.order[:3], ["begin", "boot", "closed"])
            self.assertEqual("commit" in self.order, fault == "publication")
            self.assertEqual(self.state.generation, 1)
            self.assertFalse((self.output / "report.json").exists())

    def test_cli_redacts_failure(self):
        argv = ["image", "elf", "store", "out", "--approve", "--image-sha256", "1"*64,
                "--micro-sha256", "2"*64]
        with patch.object(d, "run", side_effect=OSError("private test marker")), \
                patch("resource.setrlimit"), patch.object(d.os, "umask"), \
                patch.object(sys, "stderr", StringIO()) as err, patch.object(sys, "stdout", StringIO()) as out:
            self.assertEqual(d.main(argv), 1)
            self.assertNotIn("private test marker", err.getvalue())
            self.assertEqual(out.getvalue(), "")


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class InterruptedTests(TestCase):
    def test_actual_vault_blocks_relaunch_after_interrupted_start(self):
        from . import vault

        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            store, out = root / "vault", root / "out"
            out.mkdir(mode=0o700)
            pins = ("a"*64, "b"*64)
            with vault.session(store, *pins, create=True, approve=True) as state:
                with patch.object(d.resident.Trial, "boot", side_effect=TimeoutError), \
                        patch.object(d.resident.fabric, "launch", side_effect=AssertionError("VM")), \
                        self.assertRaises(TimeoutError):
                    d._round(state, out, None, None, True)
            with vault.inspect(store) as snapshot:
                self.assertTrue(snapshot.dirty)
                self.assertEqual(snapshot.generation, 0)
            with self.assertRaises(vault.VaultError), vault.session(store, *pins, approve=True):
                self.fail("unsafe retry")
            self.assertFalse((out / "report.json").exists())
