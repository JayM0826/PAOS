"""Host fixtures only / 仅验证判据，不计作虚拟机启动。"""

import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, call, patch

if __package__:
    from . import disk, protection as p
else:
    import disk
    import protection as p


def volume(*records):
    """Minimal authenticated OVMF variable store in a firmware volume."""
    blob = bytearray(b"\xff" * 4096)
    blob[16:32] = p.NV_VOLUME
    struct.pack_into("<Q4sIHH", blob, 32, len(blob), b"_FVH", 0, 72, 0)
    struct.pack_into("<H", blob, 50, -sum(struct.unpack_from("<36H", blob)) & 65535)
    struct.pack_into("<16sIBB", blob, 72, p.AUTH_STORE, len(blob)-72, 0x5a, 0xfe)
    pos = 100
    for name, data, status, vendor in records:
        key = (name + "\0").encode("utf-16-le")
        struct.pack_into("<HBBI28xII16s", blob, pos, 0x55aa, status, 0, 7,
                         len(key), len(data), vendor)
        pos += 60
        blob[pos:pos + len(key + data)] = key + data
        pos = (pos + len(key + data) + 3) & ~3
    return bytes(blob)


def record(name, data):
    return name, data, 0x3f, p.GLOBAL


ORDER = record("BootOrder", b"\1\0\2\0")
FIRST = record("Boot0001", b"\1\0\0\0\4\0\0\0\x7f\xff\4\0")
SECOND = record("Boot0002", FIRST[1] + b"private device path")
ACTIVE = volume(ORDER, FIRST, SECOND)
A = "PC DEVICE id=1 ms=2000 total=128 available=90"
B = "PC DEVICE id=2 ms=2530 total=128 available=87"
LINES = ["PC EFI RAM 65536 uid=1101", p.BEGIN, "PC READY", "PC GUI", "PC HOME",
         "PC READ count=1 source=/proc/meminfo", "PC GUI", A,
         "PC READ count=2 source=/proc/meminfo", "PC GUI", B,
         "PC TEXT", B, "PC STOP", p.END]
GUI = [line for line in LINES if not line.startswith("PC READ ")]
TEXT = ["PC TEXT" if line == "PC GUI" else line for line in GUI]
SATA = "PAOS_SATA_VISIBLE=1"


def stats(reads=2):
    return [dict(device="internal", stats=dict(
        rd_operations=reads, wr_operations=0, wr_bytes=0, unmap_operations=0,
        unmap_bytes=0, invalid_wr_operations=0, failed_wr_operations=0)),
        dict(device="usb", stats=dict(rd_operations=reads, wr_operations=0))]


class Controls(unittest.TestCase):
    @unittest.skipUnless(Path("/usr/share/OVMF/OVMF_VARS_4M.fd").is_file(),
                         "requires pinned Linux builder firmware")
    def test_real_template_is_readable_before_firmware_initialization(self):
        blob = Path("/usr/share/OVMF/OVMF_VARS_4M.fd").read_bytes()
        order, digest = p.boot_variables(blob, initial=True)
        self.assertIsInstance(order, list)
        self.assertEqual(len(digest), 64)

    def test_deleted_foreign_and_embedded_copies_are_not_boot_evidence(self):
        self.assertEqual(p.boot_variables(volume(), initial=True)[0], [])
        self.assertEqual(p.boot_variables(ACTIVE)[0], [1, 2])
        for decoy in ((*ORDER[:2], 0x3c, p.GLOBAL), (*ORDER[:3], bytes(16)),
                      record("Other", b"BootOrder\0\1\0\2\0")):
            with self.subTest(decoy=decoy), self.assertRaises(ValueError):
                p.boot_variables(volume(decoy, FIRST, SECOND))

    def test_malformed_stores_and_ambiguous_order(self):
        for blob in (b"", ACTIVE[:-1], b"X" + ACTIVE[1:], volume(ORDER, FIRST),
                     volume(ORDER, FIRST, SECOND, ORDER), volume(ORDER, FIRST, SECOND, FIRST),
                     volume(record("BootOrder", b"\1"), FIRST),
                     volume(record("BootOrder", b"\1\0\1\0"), FIRST),
                     volume((*ORDER[:2], 0x3e, p.GLOBAL), FIRST, SECOND)):
            with self.subTest(length=len(blob)), self.assertRaises(ValueError):
                p.boot_variables(blob)

    def test_no_missing_or_coerced_counters(self):
        for key in stats()[0]["stats"]:
            for value in (None, False, -1, "0", 1.0):
                rows = stats()
                if value is None:
                    del rows[0]["stats"][key]
                else:
                    rows[0]["stats"][key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    p.counters(rows)
        for rows in (stats() * 2, stats()[1:], []):
            with self.assertRaises(ValueError):
                p.counters(rows)
        for key in ("wr_operations", "wr_bytes", "unmap_operations", "unmap_bytes",
                    "failed_wr_operations", "invalid_wr_operations"):
            rows = stats()
            rows[0]["stats"][key] = 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.counters(rows)
        for key in ("failed_unmap_operations", "invalid_unmap_operations"):
            rows = stats()
            rows[0]["stats"][key] = 0
            self.assertEqual(p.counters(rows), 2)
            for bad in (True, False, 0.0, "0", -1, 1, None):
                rows[0]["stats"][key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    p.counters(rows)

    @patch.object(p, "profile", return_value=("PC GUI", True))
    def test_inherited_stale_unmounted_or_incomplete_session(self, profile):
        self.assertEqual(p.session(LINES)["first_sample_id"], 1)
        for index, bad in ((1, p.BEGIN.replace("mounts=0", "mounts=1")),
                           (14, p.END.replace("swap=0", "swap=1")), (7, B),
                           (10, B.replace("2530", "2000")), (11, "PC GUI"),
                           (12, A), (6, "PC STALE"), (13, "PC GUEST RETRY")):
            lines = LINES.copy()
            lines[index] = bad
            with self.subTest(index=index), self.assertRaises(ValueError):
                p.session(lines)
        with self.assertRaises(ValueError):
            p.session(LINES[:-1])

    def test_damaged_medium_preserves_only_the_partition_table(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "damaged.img"
            p.damaged_image(path)
            with path.open("rb") as stream:
                disk.verify_gpt(stream)
                stream.seek(disk.START * disk.SECTOR)
                self.assertEqual(stream.read(512), bytes(512))
            with self.assertRaises(FileExistsError):
                p.damaged_image(path)


class Machine:
    def __init__(self, image, evidence, label, internal):
        self.image, self.internal = image, internal
        self.initial_vars = volume()
        self.vars = Mock()
        self.vars.read_bytes.return_value = ACTIVE
        self.process = Mock()
        self.process.poll.return_value = None
        self.final_stats = stats()
        self.rows = stats()
        self.raw_serial = Mock(return_value=b"BdsDxe: failed to load Boot0001")
        self.mode = "PC GUI"
        self.lines = Mock(return_value=[SATA, *LINES])
        self.shot = Mock(side_effect=lambda label: Mock(tobytes=lambda: label.encode() * 2048))
        self.ready, self.key, self.wait = Mock(), Mock(), Mock()

    def qmp(self, cmd):
        if cmd == "query-status":
            return {"running": True}
        if cmd == "query-blockstats":
            return self.rows
        if cmd != "query-block":
            raise ValueError("unexpected command")
        return [dict(device=name, inserted=dict(drv="raw", ro=name == "usb", file=str(path)))
                for name, path in (("internal", self.internal), ("usb", self.image)) if path]

    def shutdown(self):
        self.process.poll.return_value = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class Lab(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(p, "HERE", self.out))
        (self.out / "ui.c").touch()
        (self.out / "query.c").touch()
        self.image = self.out / "fixture.img"
        self.image.write_bytes(b"fixture")
        self.report = self.out / "protection.json"
        sample = dict(id=1, ms=1400, total=128, available=83)
        prior = dict(image_sha256=p.digest(self.image), shutdown="guest-shutdown", display="PC GUI",
                     initial_vars_sha256=hashlib.sha256(volume()).hexdigest(),
                     samples=[sample, sample, dict(sample, id=2, ms=1800)])
        (self.out / "boot.json").write_text(json.dumps(prior))
        clock = self.enterContext(patch.object(p, "time"))
        clock.monotonic.side_effect = range(0, 2000, 2)

    def machine(self):
        return Machine(self.image, self.out, "fixture", self.out / "sata.raw")

    def test_criteria_follow_build_sources_not_guest_claims(self):
        for sources, mode, lines in (((), "PC TEXT", TEXT), (("ui.c",), "PC GUI", GUI),
                                     (("ui.c", "query.c"), "PC GUI", LINES)):
            with self.subTest(sources=sources), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(p, "HERE", Path(tmp)):
                for name in sources:
                    (p.HERE / name).touch()
                vm = self.machine()
                vm.mode = mode
                vm.lines.return_value = [SATA, *lines]
                if mode == "PC TEXT":
                    vm.shot.side_effect = lambda label: Mock(
                        tobytes=lambda: (b"H" if label == "protected-home" else b"D") * 2048)
                _, guest = p.cold_boot(vm)
                self.assertEqual(vm.key.call_args_list, [call("1"), call("r"), call("t")])
                self.assertEqual(guest["first_sample_id"], 1)
                self.assertEqual(guest["refreshed_sample_id"], 2)
                self.assertIs(guest["text_recovery"], True)
                for invalid in (TEXT, GUI, LINES):
                    if invalid != lines:
                        with self.assertRaises(ValueError):
                            p.session(invalid)
                for before, after in ((A, B), (B, B.replace("2530", "2000")),
                                      (B, A), (B, B.replace("128", "129"))):
                    wrong = lines.copy()
                    wrong[wrong.index(before)] = after
                    with self.assertRaises(ValueError):
                        p.session(wrong)
                with self.assertRaises(ValueError):
                    p.session([*lines[:-3], A, *lines[-2:]])
                vm.mode = "PC GUI" if mode == "PC TEXT" else "PC TEXT"
                with self.assertRaisesRegex(ValueError, "display mode"):
                    p.cold_boot(vm)
        (self.out / "ui.c").unlink()
        with self.assertRaisesRegex(ValueError, "query build"):
            p.session(LINES)

    def test_guest_must_observe_exactly_one_sata_disk_marker(self):
        for markers in (LINES, [SATA, SATA, *LINES], ["PAOS_SATA_VISIBLE=0", *LINES],
                        [SATA, "PAOS_SATA_VISIBLE=2", *LINES], [*LINES, SATA]):
            vm = self.machine()
            vm.lines.return_value = markers
            with self.subTest(markers=markers), self.assertRaisesRegex(ValueError, "guest SATA"):
                p.cold_boot(vm)

    def test_first_boot_display_must_match_build(self):
        first = self.out / "boot.json"
        prior = json.loads(first.read_bytes())
        first.write_text(json.dumps(dict(prior, display="PC TEXT")))
        with self.assertRaisesRegex(ValueError, "first boot"):
            p.run(self.image, self.out, Machine)
        self.assertFalse(self.report.exists())

    def test_first_boot_requires_fresh_and_repeatable_samples(self):
        first = self.out / "boot.json"
        original = first.read_bytes()
        for index, change in ((0, {"id": 2}), (1, {"id": True}), (1, {"available": 80}),
                              (2, {"total": 129}), (2, {"ms": 1400}), (2, {"available": 129})):
            prior = json.loads(original)
            prior["samples"][index].update(change)
            first.write_text(json.dumps(prior))
            with self.subTest(index=index, change=change), self.assertRaises(ValueError):
                p.run(self.image, self.out, Machine)
            self.assertFalse(self.report.exists())

    def test_shutdown_write_visible_only_in_final_counters_aborts_report(self):
        class ShutdownWrite(Machine):
            def shutdown(self):
                super().shutdown()
                self.final_stats = stats()
                self.final_stats[0]["stats"]["wr_operations"] = 1

        with self.assertRaisesRegex(ValueError, "internal disk write"):
            p.run(self.image, self.out, ShutdownWrite)
        self.assertFalse(self.report.exists())

    def test_unchanged_order_with_replaced_entry_is_rejected(self):
        for edited in (volume(ORDER, FIRST, record("Boot0002", FIRST[1])),
                       volume(record("BootOrder", b"\2\0\1\0"), FIRST, SECOND)):
            vm = self.machine()
            vm.vars.read_bytes.side_effect = [ACTIVE, edited]
            with self.assertRaisesRegex(ValueError, "boot configuration changed"):
                p.cold_boot(vm)

    def test_private_pflash_can_change_outside_the_boot_configuration(self):
        vm = self.machine()
        vm.vars = self.out / "vars.fd"
        vm.vars.write_bytes(vm.initial_vars)
        vm.ready.side_effect = lambda: vm.vars.write_bytes(ACTIVE)

        def poweroff():
            vm.vars.write_bytes(volume(ORDER, FIRST, SECOND, record("Other", b"firmware")))
            vm.process.poll.return_value = 0

        vm.shutdown = poweroff
        firmware, _ = p.cold_boot(vm)
        self.assertNotEqual(vm.vars.read_bytes(), ACTIVE)
        self.assertEqual(firmware["initial_order"], [])
        self.assertEqual(firmware["ready_order"], [1, 2])
        self.assertEqual(firmware["ready_entries_sha256"], firmware["shutdown_entries_sha256"])

    def test_no_truncated_flash_write_request_or_unchanged_screen(self):
        for fault in ("truncated", "write", "no_text"):
            vm = self.machine()
            if fault == "truncated":
                vm.vars.read_bytes.side_effect = [ACTIVE, ACTIVE[:-1]]
            elif fault == "write":
                vm.final_stats[0]["stats"]["wr_operations"] = 1
            else:
                vm.shot = Mock(return_value=Mock(tobytes=lambda: b"same"))
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                p.cold_boot(vm)

    def test_reject_unobserved_media_or_guest_start(self):
        for fault in ("timeout", "paos", "exit", "write", "blind"):
            vm = self.machine()
            if fault == "timeout":
                vm.rows = stats(reads=0)
            elif fault == "paos":
                vm.raw_serial.return_value = b"PC EFI RAM 65536 uid=1101"
            elif fault == "exit":
                vm.process.poll.return_value = 1
            elif fault == "write":
                vm.rows[0]["stats"]["wr_bytes"] = 1
            else:
                vm.rows[1]["stats"]["rd_operations"] = 0
            with self.subTest(fault=fault), self.assertRaises((ValueError, TimeoutError)):
                p.no_boot(vm, "damaged")

    def test_wrong_or_read_only_internal_disk_is_rejected(self):
        for change in (dict(ro=True), dict(ro=0), dict(file="other.raw"), dict(drv="qcow2")):
            vm = self.machine()
            devices = vm.qmp("query-block")
            devices[0]["inserted"].update(change)
            vm.qmp = Mock(return_value=devices)
            with self.subTest(change=change), self.assertRaises(ValueError):
                p.topology(vm, True)

    def test_no_report_after_last_moment_write(self):
        class LateWrite(Machine):
            def shutdown(self):
                super().shutdown()
                with self.internal.open("r+b") as stream:
                    stream.write(b"changed")

        with self.assertRaisesRegex(ValueError, "internal disk changed"):
            p.run(self.image, self.out, LateWrite)
        self.assertFalse(self.report.exists())

    def test_redacted_evidence_only_after_all_controls(self):
        p.run(self.image, self.out, Machine)
        raw = self.report.read_text()
        report = json.loads(raw)
        self.assertNotIn(str(self.out), raw)
        self.assertNotIn("private device", raw)
        self.assertEqual(report["physical_hardware"], "not_run")
        self.assertEqual(report["media"], {"damaged": "firmware_only", "missing": "firmware_only"})
        self.assertEqual(report["internal"]["before_sha256"], hashlib.sha256(b"Z"*16777216).hexdigest())
        with self.assertRaises(ValueError):
            p.run(self.image, self.out, Machine)
