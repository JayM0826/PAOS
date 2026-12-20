"""Small synthetic fixtures only. / 仅使用小型合成样本。"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from . import evidence


USB = 'BdsDxe: starting Boot0011 "QEMU" from PciRoot(0x0)/Pci(0x3,0x0)/USB(0x1,0x0)'


def write(path, data):
    path.write_bytes((json.dumps(data, sort_keys=True) + "\n").encode("ascii"))


def fixture(folder, mode, base):
    folder.mkdir()
    ids = dict(desktop=f"{base+1:016x}", edge=f"{base+2:016x}")
    boots = []
    for n in range(11 if mode == "reboot" else 1):
        path = folder / f"boot-{n:02d}"
        path.mkdir()
        if mode == "reboot":
            tasks = [f"DONE {n+1} desktop"]
            offsets = [0]
        elif mode == "soak":
            tasks = [f"DONE {i} equal" for i in range(1, 101)]
            offsets = [i*1_800_000//99 for i in range(100)]
        elif mode == "reconnect":
            tasks = ["DONE 1 edge", "ERROR", "DONE 2 edge"]
            offsets = [0, 15000]
        else:
            tasks = ["DONE 1 desktop", "WORKER", "PANEL", "DONE 2 edge",
                     *(f"PAGE {j}" for j in range(1, 9)), "REVOKED", "DENIED", "ROTATED 2"]
            offsets = [0, 5000]
        if not n:
            tasks = ["CONFIRM", "ALLOWED", *tasks]
        if mode == "smoke":
            tasks.insert(0, "DENIED")
        frames = {
            "desktop": ["PAOS INIT desktop 10.77.0.11",
                        f"RESIDENT READY {n+1} {ids['desktop']} 1 {n}",
                        *("RESIDENT " + event for event in tasks)],
            "edge": ["PAOS INIT edge 10.77.0.13", f"RESIDENT EDGE {n+1} {ids['edge']} 1 {n}",
                     "FABRIC UART ready", "RESIDENT PEER READY", f"RESIDENT PEER DONE {len(offsets)}"],
        }
        for role, events in frames.items():
            text = "\r\n".join(["firmware", USB, *events, "RESIDENT STOP", f"PAOS EXIT {role} 0",
                                "[  12.00] reboot: Power down", ""])
            (path / f"{role}.log").write_bytes(text.encode())
        boots.append(dict(boot=n+1, completed=n+len(offsets), denied=tasks.count("DENIED"),
                          generation=2 if mode == "smoke" else 1, offline_errors=tasks.count("ERROR"),
                          completion_offsets_ms=offsets, span_ms=offsets[-1]))
    write(folder / "report.json", dict(mode=mode, devices=ids, enrollment=f"{base:016x}",
                                       boots=boots, reboots=len(boots)-1, soak_passed=mode == "soak",
                                       elapsed_ms=boots[0]["span_ms"] + 90000))


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.root = Path(tmp).resolve()

    def one(self, mode, base=16):
        folder = self.root / mode
        fixture(folder, mode, base)
        return folder

    def test_complete_and_ordered(self):
        trials = [self.one(mode, base*3) for base, mode in
                  enumerate(("smoke", "reconnect", "reboot", "soak"), 11)]
        result = evidence.check(*trials)
        self.assertEqual((result["boots"], result["tasks"]), (14, 115))
        self.assertEqual(result["modes"][-1]["span_ms"], 1800000)
        for private in ("devices", "enrollment", "000000000000", "10.77", "RESIDENT"):
            self.assertNotIn(private, json.dumps(result))
        for wrong in (trials[:3], trials[::-1], trials[:1] * 4):
            with self.assertRaises(ValueError):
                evidence.check(*wrong)
        path = trials[1] / "report.json"
        report = json.loads(path.read_bytes())
        report["enrollment"] = json.loads((trials[0] / "report.json").read_bytes())["enrollment"]
        write(path, report)
        with self.assertRaises(ValueError):
            evidence.check(*trials)

    def test_counter_drift(self):
        folder = self.one("reboot")
        path = folder / "report.json"
        data = json.loads(path.read_bytes())
        for key, value in (("completed", 10), ("boot", 11.0), ("denied", False),
                           ("generation", 2), ("private", "raw"), ("completion_offsets_ms", [1])):
            row = dict(data["boots"][-1], **{key: value})
            write(path, dict(data, boots=data["boots"][:-1] + [row]))
            with self.subTest(key=key), self.assertRaises(ValueError):
                evidence.check(folder, mode="reboot")
        write(path, data)
        path = folder / "boot-10" / "edge.log"
        original = path.read_bytes()
        for old, new in [(b"11 ", b"10 "), (b"1 10", b"1 9"),
                         (b"0000000000000012", b"0000000000000011"),
                         (b"DONE 1", b"DONE 11"), (b"UART ready", b"UART ready\nFABRIC UART ready")]:
            path.write_bytes(original.replace(old, new))
            with self.subTest(key=old), self.assertRaises(ValueError):
                evidence.check(folder, mode="reboot")

    def test_timing_and_types(self):
        folder = self.one("soak")
        path = folder / "report.json"
        data = json.loads(path.read_bytes())
        row = data["boots"][0]
        times = row["completion_offsets_ms"]
        for offsets in ([0]*99 + [1800000], times[:-1], times[:-1]+[1799999],
                        [False]+times[1:], [0, 1]+times[2:], [0, times[2]] + times[2:]):
            write(path, dict(data, boots=[dict(row, span_ms=offsets[-1], completion_offsets_ms=offsets)]))
            with self.assertRaises(ValueError):
                evidence.check(folder, mode="soak")
        for overrides in (dict(mode="burst"), dict(soak_passed=1), dict(elapsed_ms=10),
                          dict(reboots=False), dict(extra=1), dict(devices={})):
            write(path, dict(data, **overrides))
            with self.assertRaises(ValueError):
                evidence.check(folder, mode="soak")

    def test_link_error_and_tail(self):
        folder = self.one("reconnect")
        path = folder / "boot-00" / "desktop.log"
        record = path.read_bytes()
        for bad in (record[:-1], record + b"RESIDENT FAIL\n", record.replace(b"ERROR", b"DENIED"),
                    record.replace(b"DONE 2", b"DONE 3"), record.replace(b"USB(", b"SATA("),
                    record.replace(b"firmware", b"\x1bRESIDENT FAIL"), record + b"\n",
                    record.replace(b"EXIT desktop 0", b"EXIT desktop 1")):
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                evidence.check(folder, mode="reconnect")

    def test_cli_and_duplicate(self):
        folder = self.one("smoke")
        cmd = [sys.executable, "-B", "-m", "distribution.resident.evidence", "--mode", "smoke", str(folder)]
        valid = subprocess.run(cmd, capture_output=True, timeout=20, check=True)
        self.assertEqual(json.loads(valid.stdout)["tasks"], 2)
        path = folder / "report.json"
        path.write_bytes(b'{"mode": "do-not-echo", ' + path.read_bytes()[1:])
        bad = subprocess.run(cmd, capture_output=True, timeout=20)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(bad.stdout, b"")
        self.assertNotIn(b"do-not-echo", bad.stderr)
        self.assertNotIn(str(self.root).encode(), bad.stderr)

    def test_mixed_files(self):
        folder = self.one("smoke")
        extra = folder / "boot-00" / "000-ready.ppm"
        extra.write_bytes(b"x")
        with self.assertRaises(ValueError):
            evidence.check(folder, mode="smoke")
        extra.unlink()
        record = folder / "boot-00" / "desktop.log"
        (self.root / "other").hardlink_to(record)
        with self.assertRaises(ValueError):
            evidence.check(folder, mode="smoke")
