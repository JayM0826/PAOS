"""Real journal and transactions with local QEMU and Core doubles.
使用真实日志和事务以及本地 QEMU、Core 替身，无实机和联网操作。
"""
from contextlib import ExitStack, redirect_stderr
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from distribution.unified import transaction
from . import recovery_vm as vm
from .test_run import HANDOFF


RAW = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}'
HEAD = HANDOFF + b"PAOS INIT recovery\r\n"


class Protocol(unittest.TestCase):
    def test_restricted_devices_and_mode(self):
        args = vm.command(7, 8, Path("/tmp/work"), "commit")
        self.assertIn("type=1,serial=PAOS-RECOVERY-commit", args)
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/7", args)
        self.assertIn("if=none,id=local,format=raw,file=/proc/self/fd/8", args)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-recover-240", args)
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertNotIn("-netdev", args)
        self.assertEqual(args.count("-drive"), 4)
        with self.assertRaises(vm.Failure):
            vm.command(7, 8, Path("/tmp/work"), "check,bad")

    def test_cut_requires_exact_marker_and_usb(self):
        raw = HEAD + b"PAOS_CUT prepared\r\n"
        self.assertIsNone(vm.trace(raw, "prepare"))
        for bad, mode in ((raw, "commit"), (raw, "check"), (raw*2, "prepare"),
                          (raw+b"hidden", "prepare"), (raw.replace(b"USB", b"IDE"), "prepare"),
                          (b"hidden\n"+raw, "prepare"), (raw+b"x"*8192, "prepare")):
            with self.assertRaises(vm.Failure) as exc:
                vm.trace(bad, mode)
            self.assertNotIn("hidden", str(exc.exception))

    def test_duplicate_digest_never_starts(self):
        with patch.object(vm, "run") as launch, redirect_stderr(io.StringIO()):
            self.assertEqual(vm.main(["full", "evidence", "--sha256", "a"*64, "--sha256", "b"*64]), 1)
            launch.assert_not_called()


class Cut(Exception):
    pass


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.image = self.root / "full.img"
        self.image.write_bytes(b"set paos_mode=PAOS_UNIFIED\n"*2)
        self.evidence = self.root / "evidence"
        self.started = []
        self.killed = []
        self.issue = None

    def guest(self, fd, mode):
        if mode in vm._CUT:
            def hook(stage):
                if stage == vm._CUT[mode]:
                    raise Cut
            with self.assertRaises(Cut):
                transaction.revoke(fd, 1, {"demo": "after"}, hook)
            if self.issue == "lost-prepare":
                os.pwrite(fd, self.seed, 0)
            return HEAD + b"PAOS_CUT " + vm._CUT[mode].encode() + b"\n"
        if mode == "seed":
            state = transaction.initialize(fd, RAW, vm._PIN, {"demo": "before"})
            self.seed = os.pread(fd, vm.journal.SIZE, 0)
        elif mode == "execute":
            result = dict(id="org.demo.meter", view="available_mib", value=456, task="app.1")
            with patch.object(transaction.app_runtime, "run", return_value=result) as core:
                state = transaction.execute(fd, 1)
                core.assert_called_once_with(RAW, vm._PIN)
        else:
            state = transaction.restore(fd)
        receipt = vm._receipt(state)
        if self.issue == "serial":
            receipt["allowed"] = 1
        return (HEAD + b"PAOS_RECOVERY " + json.dumps(receipt, sort_keys=True).encode()
                + b"\r\nPAOS EXIT recovery 0\r\n")

    def start(self, args, cwd, pass_fds, **kwargs):
        mode = args[args.index("-smbios")+1].split("-")[-1]
        self.started.append(mode)
        (cwd / "qmp").touch()
        read, write = os.pipe()
        with os.fdopen(write, "wb") as out:
            out.write(self.guest(pass_fds[1], mode))
        process = Mock(stdin=io.BytesIO(), stdout=os.fdopen(read, "rb"))
        process.poll.return_value = None

        def kill():
            self.killed.append(mode)
            process.poll.return_value = -9

        process.kill.side_effect = kill
        process.wait.side_effect = lambda timeout: process.poll.return_value
        cut = mode in vm._CUT
        self.machine.events = [] if cut else [dict(event="SHUTDOWN", data=dict(guest=True, reason="guest-shutdown"))]
        drives = [dict(device="usb", inserted=dict(ro=True)), dict(device="local", inserted=dict(ro=False, drv="raw"))]
        stats = [dict(device="usb", stats=dict(rd_bytes=4096, wr_bytes=512 if self.issue == "usb" else 0)),
                 dict(device="local", stats=dict(rd_bytes=4096, wr_bytes=0 if mode == "check"
                                                 and self.issue != "check-write" else 4096))]

        def qmp(action):
            if action == "quit":
                process.poll.return_value = 0
            if cut and action == "query-status":
                if self.issue and self.issue.startswith("event-"):
                    self.machine.events.append(dict(event=self.issue[6:]))
                return dict(status="shutdown" if self.issue == "shutdown" else "running",
                            running=self.issue != "stopped")
            return {"query-status": dict(status="shutdown", running=False),
                    "query-block": drives, "query-blockstats": stats}.get(action)

        self.machine.qmp.side_effect = qmp
        return process

    def simulate(self):
        self.machine = Mock()
        self.machine._read.return_value = {"QMP": {}}
        with ExitStack() as stack:
            stream = stack.enter_context(self.image.open("rb"))
            stack.enter_context(patch.object(vm.usb, "snapshot", return_value=stream.fileno()))
            stack.enter_context(patch.object(vm.usb.disk, "verify_gpt"))
            stack.enter_context(patch.object(vm.usb.boot, "VM", return_value=self.machine))
            stack.enter_context(patch.object(vm.usb.boot, "VARS", Mock(read_bytes=lambda: b"")))
            stack.enter_context(patch.object(vm.subprocess, "Popen", side_effect=self.start))
            stack.enter_context(patch.object(vm.socket, "socket"))
            return vm.run(self.image, "a"*64, self.evidence)

    def test_eight_boots_two_kills_and_no_reuse(self):
        report = self.simulate()
        self.assertEqual(json.loads((self.evidence / "recovery_vm.json").read_bytes()), report)
        self.assertEqual(self.started, ["seed", "prepare", "check", "commit", "check", "seed", "execute", "check"])
        self.assertEqual(self.killed, ["prepare", "commit"])
        receipts = [b["receipt"] for b in report["boots"]]
        self.assertEqual([r["generation"] for r in receipts], [1, 1, 1, 2, 2, 1, 3, 3])
        self.assertEqual(receipts[0], receipts[2])
        self.assertEqual(receipts[3], receipts[4])
        self.assertEqual(receipts[4]["task"], "cancelled")
        self.assertNotEqual(receipts[0]["identity_hash"], receipts[5]["identity_hash"])
        self.assertEqual(receipts[6], receipts[7])
        self.assertEqual(receipts[7]["result"], 456)
        with self.assertRaises(vm.Failure):
            self.simulate()

    def test_reject_old_whole_image_before_next_boot(self):
        read = vm._read

        def rollback(fd, path):
            if len(self.started) == 4 and not self.issue:
                self.issue = "rollback"
                current = read(fd, path)
                os.pwrite(fd, self.seed, 0)
                return current
            return read(fd, path)

        with patch.object(vm, "_read", side_effect=rollback), self.assertRaises(vm.Failure):
            self.simulate()
        self.assertEqual(self.started[-1], "commit")

    def test_reject_damaged_prepare_serial_and_unexpected_writes(self):
        for self.issue in ("lost-prepare", "serial", "usb", "check-write"):
            self.evidence = self.root / self.issue
            with self.subTest(self.issue), self.assertRaises(vm.Failure):
                self.simulate()
            self.assertEqual((self.evidence / "recovery_vm.json").read_bytes(), b"")

    def test_reject_inconsistent_cut_status_and_late_events(self):
        for self.issue in ("shutdown", "stopped", "event-SHUTDOWN", "event-RESET",
                           "event-STOP", "event-SUSPEND", "event-GUEST_PANICKED", "event-BLOCK_IO_ERROR"):
            self.evidence = self.root / self.issue
            with self.subTest(self.issue), self.assertRaisesRegex(vm.Failure, "guest not at cut"):
                self.simulate()
            self.assertEqual(self.started[-1], "prepare")
            self.assertEqual((self.evidence / "recovery_vm.json").read_bytes(), b"")

    def test_reject_reused_identity(self):
        with patch.object(transaction.os, "urandom", return_value=b"a"*32), self.assertRaises(vm.Failure):
            self.simulate()
        self.assertEqual(len(self.started), 6)


if __name__ == "__main__":
    unittest.main()
