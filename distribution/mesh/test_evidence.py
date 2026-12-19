"""Synthetic mesh records, no guest execution. / 合成协同记录，不启动来宾。"""
from itertools import permutations
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distribution.constellation import four, machines
from distribution.forge.test_record import firmware, initrd, kernel
from distribution.mesh import evidence


def exchange(*, selected="server-b", a=32768, b=49152, total=100, available=20, pressure="NORMAL"):
    sample = f"SAMPLE 1 {total} {available}"
    ack = "ACK 1 " + pressure
    rows = [
        ["micro", "rx", "READY MICRO"], ["edge", "rx", "READY EDGE"],
        ["server-b", "rx", "READY SERVER"], ["server-a", "rx", "READY SERVER"],
        ["server-a", "tx", "OFFER 1"], ["server-a", "rx", f"CAPACITY 1 65536 {a}"],
        ["server-b", "tx", "OFFER 1"], ["server-b", "rx", f"CAPACITY 1 65536 {b}"],
        ["edge", "tx", "READ 1"], ["edge", "rx", sample],
        [selected, "tx", sample], [selected, "rx", f"RESULT 1 {total} {available} {pressure}"],
        ["micro", "tx", "SHOW 1 " + pressure], ["micro", "rx", ack],
        ["edge", "tx", "STOP"], ["edge", "rx", "BYE EDGE"],
        ["server-a", "tx", "STOP"], ["server-a", "rx", "BYE SERVER"],
        ["server-b", "tx", "STOP"], ["server-b", "rx", "BYE SERVER"],
        ["micro", "tx", "STOP"], ["micro", "rx", "BYE MICRO"],
        ["edge", "shutdown", "guest-shutdown"], ["server-a", "shutdown", "guest-shutdown"],
        ["server-b", "shutdown", "guest-shutdown"], ["micro", "shutdown", "host-terminated"],
    ]
    outcome = dict(selected=selected, total_kib=total, available_kib=available, pressure=pressure, ack=ack)
    return rows, outcome


class Evidence(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.images, self.elf, self.folder = self.paths = root / "images", root / "indicator.elf", root / "mesh"
        self.images.mkdir()
        (self.images / "vmlinuz").write_bytes(kernel())
        for role in ("edge", "desktop", "server"):
            (self.images / (role + ".gz")).write_bytes(initrd(role))
        self.elf.write_bytes(firmware())
        self.folder.mkdir()
        self.file = self.folder / "mesh.json"

    def test_both_routes_threshold_and_read_only_replay(self):
        for case in ({}, dict(selected="server-a", b=32768, available=19, pressure="LOW"),
                     dict(selected="server-a", b=0, total=1, available=0, pressure="LOW"),
                     dict(a=0, b=8192, total=786432, available=786432)):
            with self.subTest(case=case):
                rows, outcome = exchange(**case)
                data = evidence.save(*self.paths, rows, outcome)
                self.assertEqual(data["outcome"], outcome)
                self.assertEqual(data["transcript"], rows)
                self.assertEqual(data["images_sha256"], machines.inputs(self.images))
                self.assertEqual(data["elf_sha256"], machines.sha(firmware()))
                self.assertEqual(data["scope"], "offline-consistency-only")
                before = self.file.stat().st_mtime_ns
                with patch("subprocess.Popen", side_effect=AssertionError), \
                        patch("socket.socket", side_effect=AssertionError):
                    self.assertEqual(evidence.check(*self.paths), data)
                self.assertEqual(json.loads(self.file.read_bytes()), data)
                self.assertEqual(self.file.stat().st_mtime_ns, before)
                self.file.unlink()

    def test_recomputed_reason_is_bound_to_eligible_offers(self):
        for amount, reason in ((49152, "AVAILABLE_KIB"), (32768, "PEER_ID"), (0, "ONLY_ELIGIBLE")):
            peer = "server-b" if amount > 32768 else "server-a"
            result = evidence.save(*self.paths, *exchange(selected=peer, b=amount))
            self.assertEqual(result["recomputed"], dict(
                selected=peer, reason=reason, policy="mesh-memory-v1"))
            for key in ("selected", "reason", "policy"):
                changed = result["recomputed"] | {key: "invented"}
                self.file.write_bytes(four.encode(result | {"recomputed": changed}))
                with self.assertRaises(ValueError):
                    evidence.check(*self.paths)
            self.file.unlink()

    def test_replaced_inputs_cannot_publish_a_different_identity(self):
        linux, elf = four.inputs(self.images, self.elf)
        for changed in ((linux, "f" * 64), (linux | {"vmlinuz": "e" * 64}, elf)):
            with self.assertRaisesRegex(ValueError, "changed recording inputs"):
                evidence.save(*self.paths, *exchange(), expected_inputs=changed)
            self.assertFalse(self.file.exists())

    def test_greetings_can_arrive_in_any_order(self):
        rows, outcome = exchange()
        for greetings in permutations(rows[:4]):
            self.assertEqual(evidence._replay([*greetings, *rows[4:]]), outcome)

    def test_invalid_live_evidence_never_written(self):
        rows, outcome = exchange(available=1, pressure="LOW")
        for bad in (tuple(rows), [tuple(rows[0]), *rows[1:]], [[], *rows[1:]], rows[:-1],
                    [rows[0], *rows], [["micro", "rx", True], *rows[1:]], [*rows, *rows]):
            with self.assertRaises(ValueError):
                evidence.save(*self.paths, bad, outcome)
        for update in (dict(available_kib=True), dict(total_kib=100.0), dict(selected="server-a"),
                       dict(ack="ACK 1 NORMAL"), dict(extra=False)):
            with self.assertRaises(ValueError):
                evidence.save(*self.paths, rows, outcome | update)
        self.assertFalse(any(self.folder.iterdir()))

    def reject_rehashed(self, data, rows, outcome):
        # The transcript digest alone must never suffice. / 重算摘要也要逐帧核验。
        changed = dict(data, transcript=rows, transcript_sha256=machines.sha(four.encode(rows)), outcome=outcome)
        self.file.write_bytes(four.encode(changed))
        with self.assertRaises(ValueError):
            evidence.check(*self.paths)

    def test_reject_missing_extra_misrouted_duplicate_and_reordered_events(self):
        rows, outcome = exchange()
        data = evidence.save(*self.paths, rows, outcome)
        for i, row in enumerate(rows):
            with self.subTest(event=i):
                self.reject_rehashed(data, rows[:i] + rows[i+1:], outcome)
                self.reject_rehashed(data, rows[:i] + [row] + rows[i:], outcome)
                self.reject_rehashed(data, rows[:i] + [rows[i-1]] + rows[i+1:], outcome)
                if 4 <= i < len(rows)-1:
                    swapped = rows[:i] + [rows[i+1], row] + rows[i+2:]
                    self.reject_rehashed(data, swapped, outcome)
        for i, value in ((0, "READY SERVER"), (4, "OFFER 2"), (5, "CAPACITY 1 100 101"),
                         (5, "CAPACITY 1 0100 1"), (7, "CAPACITY 1 786433 0"),
                         (9, "SAMPLE 1 100 020"), (9, "SAMPLE 1 100 2０"), (9, "SAMPLE 1 100 20\n"),
                         (10, "SAMPLE 1 100 21"), (11, "RESULT 1 100 21 NORMAL"),
                         (12, "SHOW 1 100 20 NORMAL"), (13, "ACK 2 NORMAL"), (13, "x" * 128),
                         (22, "host-terminated"), (25, "guest-shutdown")):
            with self.subTest(i=i, value=value):
                changed = rows[:i] + [[*rows[i][:2], value]] + rows[i+1:]
                self.reject_rehashed(data, changed, outcome)

    def test_reject_coordinated_edits_to_result_route_and_outcome(self):
        data = evidence.save(*self.paths, *exchange())
        for case in (dict(selected="server-a"), dict(a=49152), dict(a=4096, b=8191),
                     dict(pressure="LOW"), dict(available=19), dict(total=0, available=0),
                     dict(total=786433, available=786433), dict(available=101)):
            with self.subTest(case=case):
                self.reject_rehashed(data, *exchange(**case))

    def test_reject_changed_fields_numeric_substitution_and_malformed_json(self):
        rows, outcome = exchange(available=1, pressure="LOW")
        data = evidence.save(*self.paths, rows, outcome)
        for change in (dict(physical="passed"), dict(scope="authenticated"), dict(extra=True),
                       dict(transcript=exchange(a=32767, available=1, pressure="LOW")[0]),
                       dict(outcome=outcome | dict(available_kib=True)),
                       dict(outcome=outcome | dict(total_kib=100.0)), dict(outcome=None)):
            self.file.write_bytes(four.encode(data | change))
            with self.assertRaises(ValueError):
                evidence.check(*self.paths)
        original = four.encode(data)
        for bad in (original.replace(b'"available_kib": 1', b'"available_kib": 1, "available_kib": 1'),
                    original[:-4], original + b"\xff", b"[]", original.ljust(32769), b"[" * 2000):
            self.file.write_bytes(bad)
            with self.assertRaises(ValueError):
                evidence.check(*self.paths)

    def test_bounded_read_rejects_replacement_and_growth_during_open(self):
        evidence.save(*self.paths, *exchange())
        original = self.file.read_bytes()

        def replace(*args, **kwargs):
            self.file.rename(self.folder.parent / "old")
            self.file.write_bytes(original)
            return open(*args, **kwargs)

        def append(*args, **kwargs):
            self.file.write_bytes(original.ljust(32769))
            return open(*args, **kwargs)

        for change, reason in ((replace, "replaced"), (append, "size changed")):
            with patch.object(evidence, "open", side_effect=change, create=True), \
                    self.assertRaisesRegex(ValueError, reason):
                evidence.check(*self.paths)

    def test_check_actual_images_and_minimal_elf(self):
        data = evidence.save(*self.paths, *exchange())
        path = self.images / "vmlinuz"
        path.write_bytes(kernel() + b"x")
        with self.assertRaises(ValueError):
            evidence.check(*self.paths)
        path.write_bytes(kernel())
        self.elf.write_bytes(firmware() + b"x")
        with self.assertRaises(ValueError):
            evidence.check(*self.paths)
        diagnostic = firmware(diagnostics=True)
        self.elf.write_bytes(diagnostic)
        self.file.write_bytes(four.encode(data | dict(elf_sha256=machines.sha(diagnostic))))
        with self.assertRaises(machines.Failure):
            evidence.check(*self.paths)

    def test_preserve_occupied_output_and_refuse_overlaps_extra_files_and_links(self):
        for folder in (self.images, self.images.parent):
            with self.assertRaisesRegex(ValueError, "separate"):
                evidence.prepare(self.images, self.elf, folder)
        evidence.save(*self.paths, *exchange())
        original = self.file.read_bytes()
        with self.assertRaises(ValueError):
            evidence.save(*self.paths, *exchange(available=21))
        self.assertEqual(self.file.read_bytes(), original)
        (self.folder / "extra").write_bytes(b"x")
        with self.assertRaises(ValueError):
            evidence.check(*self.paths)
        (self.folder / "extra").unlink()
        (self.folder.parent / "link").hardlink_to(self.file)
        with self.assertRaises(machines.Failure):
            evidence.check(*self.paths)


if __name__ == "__main__":
    unittest.main()
