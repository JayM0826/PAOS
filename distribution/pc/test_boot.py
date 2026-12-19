"""Offline negative controls. These fixtures cannot demonstrate a USB boot."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image
import boot_test as boot


FIRST = "PC DEVICE id=1 ms=9020 total=1200000 available=1000000"
NEXT = "PC DEVICE id=2 ms=9200 total=1200000 available=990000"


class BootChecks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.image = self.root / boot.IMAGE
        self.vm = boot.VM(self.image, self.root)
        self.vm.tmp = self.root

    def test_only_usb_and_fresh_uefi_without_boot_shortcuts(self):
        with patch.object(boot, "regular", return_value=192 * boot.LIMIT):
            args = boot.command(self.image, None, self.root)
        for forbidden in ("-kernel", "-initrd", "-cdrom", "-boot", "-append", "-bios", "-hda"):
            self.assertNotIn(forbidden, args)
        self.assertNotIn("bootindex", " ".join(args))
        self.assertNotIn("-no-shutdown", args)
        self.assertEqual([args[i+1] for i, a in enumerate(args) if a == "-drive"], [
            f"if=pflash,unit=0,format=raw,readonly=on,file={boot.CODE}",
            f"if=pflash,unit=1,format=raw,file={self.root}/vars.fd",
            f"if=none,id=usb,format=raw,readonly=on,file={self.image}"])
        self.assertTrue(any(a.startswith("usb-storage,") for a in args))
        self.assertTrue(any(a.startswith("usb-kbd,") for a in args))
        self.image.write_bytes(b"truncated")
        with self.assertRaises(RuntimeError):
            boot.command(self.image, None, self.root)
        with self.assertRaises(RuntimeError):
            boot.command(self.root, None, self.root)

    def test_only_complete_new_markers_are_consumed(self):
        serial = self.root / "serial"
        serial.write_bytes(b"firmware\r\nPC EFI RAM 65536 uid=1101\r\nPC READY\r\nPC TEXT\nPC HOME\nPC DEV")
        self.vm.ready()
        self.assertEqual(self.vm.mode, "PC TEXT")
        self.assertNotIn("PC DEV", self.vm.lines())
        with serial.open("ab") as stream:
            stream.write(b"ICE id=1 ms=9020 total=1200000 available=1000000\nPC STALE\n")
        self.assertEqual(self.vm.wait("PC DEVICE"), FIRST)
        with self.assertRaisesRegex(RuntimeError, "sampling"):
            self.vm.wait("PC DEVICE")
        serial.write_bytes(b"a" * (boot.LIMIT + 1))
        with self.assertRaisesRegex(RuntimeError, "serial limit"):
            self.vm.raw_serial()

    def test_reject_missing_or_substituted_efi_marker(self):
        for prelude in ("", "PC EFI RAM 65536 uid=0\n", (boot.EFI + "\n") * 2):
            vm = boot.VM(self.image, self.root)
            vm.tmp = self.root
            (self.root / "serial").write_text(prelude + "PC READY\nPC TEXT\nPC HOME\n", encoding="ascii")
            with self.assertRaisesRegex(RuntimeError, "EFI proof"):
                vm.ready()

    def test_samples_reject_surplus_malformed_and_impossible_values(self):
        self.assertEqual(boot.sample(FIRST)["total"], 1200000)
        for bad in (FIRST + " extra", FIRST.replace("id=1", "id=0"),
                    FIRST.replace("ms=9020", "ms=-1"), FIRST.replace("total=1200000", "total=10"),
                    FIRST.replace("1200000", "999999999"), FIRST.replace("PC", "spoof PC")):
            with self.subTest(line=bad), self.assertRaises(RuntimeError):
                boot.sample(bad)

    def test_blank_and_cursor_only_frames_cannot_pass(self):
        frame = Image.new("RGB", (640, 480))
        self.vm.qmp = lambda cmd, filename: frame.save(filename)
        with self.assertRaisesRegex(RuntimeError, "blank"):
            self.vm.shot("empty")
        cursor = frame.copy()
        cursor.paste("white", (10, 10, 18, 26))
        with self.assertRaisesRegex(RuntimeError, "change"):
            boot.changed(frame, cursor)
        cursor.paste("white", (10, 10, 220, 26))
        boot.changed(frame, cursor)

    def test_qmp_rejects_wrong_response_and_missing_poweroff(self):
        self.vm.sock = Mock()
        self.vm.channel = io.BytesIO(b'{"event":"RESET"}\n{"id":"other","return":{}}\n')
        with self.assertRaisesRegex(RuntimeError, "QMP failed"):
            self.vm.qmp("query-block")
        self.vm.wait = Mock(return_value="PC STOP")
        self.vm.key = Mock()
        self.vm.qmp = Mock(return_value=[])
        self.vm.process = Mock()
        self.vm.process.wait.return_value = 0
        self.vm.events = [{"event": "SHUTDOWN", "data": {"guest": False, "reason": "host-signal"}}]
        with self.assertRaisesRegex(RuntimeError, "guest poweroff"):
            self.vm.shutdown()

    def monitored(self, messages, rc=0):
        internal = self.root / "disposable.raw"
        internal.write_bytes(b"fixture")
        self.assertIn("-no-shutdown", boot.command(None, internal, self.root))
        vm = boot.VM(self.image, self.root, internal=internal)
        vm.sock = Mock()
        vm.channel = io.BytesIO(b"".join(json.dumps(item).encode() + b"\n" for item in messages))
        vm.wait = Mock(return_value="PC STOP")
        vm.process = Mock()
        vm.process.wait.return_value = rc
        return vm

    @patch.object(boot.time, "sleep")
    def test_shutdown_only_write_reaches_final_stats(self, _sleep):
        def stats(writes):
            return {"id": "query-blockstats", "return": [
                {"device": "internal", "stats": {"wr_operations": writes, "wr_bytes": writes * 512}}]}

        vm = self.monitored([
            stats(0), {"id": "send-key", "return": {}},
            {"id": "query-status", "return": {"running": True, "status": "running"}},
            {"event": "SHUTDOWN", "data": {"guest": True, "reason": "guest-shutdown"}},
            {"event": "STOP"},
            {"id": "query-status", "return": {"running": False, "status": "shutdown"}},
            stats(1), {"id": "quit", "return": {}}])
        self.assertEqual(vm.qmp("query-blockstats"), stats(0)["return"])
        vm.shutdown()
        self.assertEqual(vm.final_stats, stats(1)["return"])
        commands = [json.loads(call.args[0])["execute"] for call in vm.sock.sendall.call_args_list]
        self.assertEqual(commands, ["query-blockstats", "send-key", "query-status",
                                    "query-status", "query-blockstats", "quit"])
        vm.process.wait.assert_called_once_with(timeout=30)

    @patch.object(boot.time, "sleep")
    def test_monitored_poweroff_requires_guest_and_clean_exit(self, _sleep):
        for guest, reason, rc, error in ((False, "host-signal", 0, "guest poweroff"),
                                         (True, "guest-reset", 0, "guest poweroff"),
                                         (True, "guest-shutdown", 1, "abnormal QEMU exit"),
                                         (True, "guest-shutdown", 0, None)):
            with self.subTest(reason=reason, rc=rc):
                # EOF instead of a quit reply is legal only after the final sample.
                vm = self.monitored([
                    {"event": "SHUTDOWN", "data": {"guest": guest, "reason": reason}},
                    {"id": "send-key", "return": {}},
                    {"id": "query-status", "return": {"running": False, "status": "shutdown"}},
                    {"id": "query-blockstats", "return": []}], rc)
                if error:
                    with self.assertRaisesRegex(RuntimeError, error):
                        vm.shutdown()
                else:
                    vm.shutdown()
                    self.assertEqual(vm.final_stats, [])

    def test_primary_media_must_be_read_only_and_used(self):
        self.vm.initial_vars = b"fresh"
        devices = [{"name": "live", "type": "child<usb-storage>"},
                   {"name": "keyboard", "type": "child<usb-kbd>"}]
        for ro, read, write in ((False, 50, 0), (True, 0, 0), (True, 50, 1)):
            self.vm.qmp = Mock(side_effect=[devices, [{"device": "usb", "inserted": {
                "file": str(self.image), "drv": "raw", "ro": ro}}],
                [{"device": "usb", "stats": {"rd_bytes": read, "wr_bytes": write}}]])
            with self.subTest(ro=ro, rd=read, wr=write), self.assertRaises(RuntimeError):
                boot.source_evidence(self.vm)

    @patch.object(boot, "source_evidence", return_value={})
    def test_retention_then_explicit_refresh(self, source):
        for repeat, updated, valid in ((FIRST, NEXT, True), (NEXT, NEXT, False),
                                       (FIRST, FIRST, False), (FIRST, NEXT.replace("9200", "9020"), False)):
            frame = Image.new("RGB", (640, 480))
            alt = Image.new("RGB", (640, 480), "white")
            vm = Mock(mode="PC TEXT")
            pages = [FIRST, "PC TASKS", "PC SERVICES", repeat, updated, "PC HOME"]
            vm.wait.side_effect = [s for page in pages for s in (vm.mode, page)]
            vm.shot.side_effect = [frame, alt, frame, alt, frame, frame, alt]
            if valid:
                self.assertEqual(boot.exercise(vm)["samples"][-1], boot.sample(NEXT))
                self.assertEqual([call.args[0] for call in vm.key.call_args_list], list("1231r0"))
            else:
                with self.assertRaisesRegex(RuntimeError, "refresh"):
                    boot.exercise(vm)
