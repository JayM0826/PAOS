"""Synthetic records only. No guest, real vault or clock. / 仅使用合成记录，不访问实际卷。"""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cts import continuity as check


BUILD = "a1" * 32


def encode(data):
    return (json.dumps(data, sort_keys=True) + "\n").encode("ascii")


def record(mode, n, build=BUILD):
    count = 1 if mode == "once" else 49
    offsets = [600_000 * i for i in range(count)]
    return dict(allowed=True, boots=n, build=build, completed=n * count, reports=n * count, tasks=count, mode=mode,
                denials=0, health=0, pairings=1, offsets_ms=offsets, span_ms=offsets[-1])


def fixture(root, mode, build=BUILD):
    root.mkdir(mode=0o700)
    cold = mode == "once"
    bindings = "1234" if cold else "5678"
    state = dict(build=build, boots=21 if cold else 1, allowed=True, completed=21 if cold else 49,
                 devices=dict(desktop=bindings[0] * 16, edge=bindings[1] * 16),
                 pins=dict(desktop=bindings[2] * 64, edge=bindings[3] * 64))
    (root / "checkpoint.json").write_bytes(encode(state))
    for n in range(1, state["boots"] + 1):
        folder = root / f"launch-{n:02d}"
        folder.mkdir(mode=0o700)
        (folder / "evidence.json").write_bytes(encode(record(mode, n, build)))


class Structure(unittest.TestCase):
    def test_typed_counters(self):
        row = record("once", 1)
        for field in check.COUNTERS:
            for value in (bool(row[field]), float(row[field]), str(row[field])):
                with self.subTest(field=field, value=value), self.assertRaises(check.Invalid):
                    check.launch(row | {field: value}, "once", 1)
        for key, value in (("allowed", 1), ("mode", "smoke"), ("pairings", 0), ("pairings", 2),
                           ("denials", 1), ("health", -1), ("health", 33), ("boots", 2),
                           ("reports", 0), ("completed", 2), ("tasks", 2), ("offsets_ms", [False]),
                           ("offsets_ms", [1]), ("span_ms", 1)):
            with self.subTest(key=key, value=value), self.assertRaises(check.Invalid):
                check.launch(row | {key: value}, "once", 1)

    def test_timing_bounds(self):
        row = record("endurance", 1)
        offsets = row["offsets_ms"]
        self.assertEqual(check.launch(row, "endurance", 1), offsets)
        delayed = offsets[:]
        delayed[20] += 120_000
        check.launch(row | {"offsets_ms": delayed, "health": 1, "pairings": 2}, "endurance", 1)
        for delta in (120_001, -1, 600_000, 600_001, 0.0):
            changed = offsets[:]
            changed[20] += delta
            with self.subTest(delta=delta), self.assertRaises(check.Invalid):
                check.launch(row | {"offsets_ms": changed}, "endurance", 1)
        for changed in (offsets[:-1], offsets + [29_400_000], [1] + offsets[1:],
                        offsets[:-1] + [28_799_999], [625_000 * i for i in range(49)]):
            with self.assertRaises(check.Invalid):
                check.launch(row | {"offsets_ms": changed, "span_ms": changed[-1]}, "endurance", 1)
        for delta in ({"tasks": 48}, {"boots": 2}, {"reports": 48}, {"completed": 48},
                      {"span_ms": 28_800_001}, {"pairings": 2}, {"health": 32, "pairings": 33}):
            with self.assertRaises(check.Invalid):
                check.launch(row | delta, "endurance", 1)


class Snapshot(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.cold = root / "pair"
        self.long = root / "endurance"
        fixture(self.cold, "once")
        fixture(self.long, "endurance")
        self.row = self.cold / "launch-03/evidence.json"
        self.args = [str(self.cold), str(self.long), "--build", BUILD]

    def rejected(self):
        self.assertRaises(check.Invalid, check.verify, self.cold, self.long, BUILD)

    def test_summary_is_aggregate_only(self):
        expected = b"".join(encode(record("once", i)) for i in range(1, 22))
        expected += encode(record("endurance", 1))
        with redirect_stdout(StringIO()) as stdout:
            self.assertEqual(check.main(self.args), 0)
        text = stdout.getvalue()
        report = json.loads(text)
        self.assertEqual(report["authenticity"], "unverified")
        self.assertEqual(report["system_cases_run"], 0)
        self.assertEqual(report["evidence_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertEqual(report["cold"], dict(boots=21, restarts=20, reports=21))
        self.assertEqual(report["endurance"], dict(tasks=49, span_ms=28_800_000, max_gap_ms=600_000))
        for private in (str(self.cold), "devices", "pins", "1" * 16, "8" * 64):
            self.assertNotIn(private, text)

    def test_incomplete_and_extra_launches(self):
        extra = self.cold / "launch-22"
        extra.mkdir()
        self.rejected()
        extra.rmdir()
        for marker in (self.cold / "pending", self.long / "next"):
            marker.touch()
            self.rejected()
            marker.unlink()
        self.row.write_bytes(encode(record("once", 2)))
        self.rejected()
        self.row.unlink()
        self.rejected()
        self.row.parent.rmdir()
        self.rejected()

    def test_checkpoint_mismatch(self):
        for pin in (BUILD.upper(), "00" * 32, BUILD[:-1], None):
            self.assertRaises(check.Invalid, check.verify, self.cold, self.long, pin)
        path = self.long / "checkpoint.json"
        data = json.loads(path.read_bytes())
        for delta in ({"build": "a" * 64}, {"completed": 48}, {"boots": True}, {"allowed": False},
                      {"extra": 0}, {"pins": {}}, {"devices": data["devices"] | {"edge": "1" * 16}},
                      {"pins": data["pins"] | {"edge": "7" * 64}}, {"devices": {"desktop": None}}):
            path.write_bytes(encode(data | delta))
            self.rejected()

    def test_each_launch_requires_the_predeclared_build(self):
        # Keep both checkpoints intact, substituting only one launch at a time.
        # 两组检查点均保持原样，每次仅替换一条启动记录。
        for root in (self.cold, self.long):
            for path in root.glob("launch-*/evidence.json"):
                original = path.read_bytes()
                row = json.loads(original)
                del row["build"]
                for delta in ({}, {"build": "f" * 64}):
                    path.write_bytes(encode(row | delta))
                    self.rejected()
                path.write_bytes(original)

    def test_record_replaced_while_checking_other_trial(self):
        read = check.read

        def replace(path, *args):
            if path == self.long / "checkpoint.json":
                replacement = self.cold / "copy"
                replacement.write_bytes(self.row.read_bytes())
                replacement.replace(self.row)
            return read(path, *args)

        with patch.object(check, "read", replace):
            self.rejected()

    def test_overlapping_or_ambiguous_roots(self):
        nested = self.cold / "inner"
        fixture(nested, "endurance")
        for cold, long_run in ((self.cold, nested), (self.cold, self.cold),
                               (str(self.cold) + os.sep, self.long)):
            with self.assertRaises(check.Invalid):
                check.verify(cold, long_run, BUILD)

    def test_bad_record_and_redaction(self):
        valid = self.row.read_bytes()
        for raw in (valid[:-1], valid + valid, valid.replace(b"{", b'{"tasks": 1, '),
                    encode(record("once", 3) | {"extra": 0}), b"{}", b"null", b"\xff",
                    b"[" * 1500, b" " * 2049, b"private-test-marker"):
            self.row.write_bytes(raw)
            self.rejected()
        with redirect_stdout(StringIO()) as stdout, redirect_stderr(StringIO()) as stderr:
            self.assertEqual(check.main(self.args), 1)
        self.assertFalse(stdout.getvalue())
        self.assertNotIn("private-test-marker", stderr.getvalue())
        self.assertNotIn(str(self.cold), stderr.getvalue())

    def test_invalid_path_contract(self):
        for invalid in (None, False, 73, b"private-label", object()):
            for args in ((invalid, "B", "0" * 64), (self.cold, invalid, BUILD)):
                with self.assertRaises(check.Invalid) as error:
                    check.verify(*args)
                self.assertNotIn("private-label", str(error.exception))

    def test_argument_errors_do_not_echo_or_override(self):
        for argv in (self.args + ["private-label"], self.args + ["--label=private-label"],
                     ["--build", "f" * 64, *self.args], self.args + ["--build", BUILD],
                     self.args[:-1], self.args[:-2]):
            with redirect_stdout(StringIO()) as stdout, redirect_stderr(StringIO()) as stderr:
                self.assertEqual(check.main(argv), 1)
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(stderr.getvalue(), "continuity: invalid arguments\n")

    def test_linked_record(self):
        os.link(self.row, self.long / "alias")
        self.rejected()
