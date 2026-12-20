"""Synthetic recordings only. / 仅用合成记录检验核查器。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import assets, evidence, panel_check


BOOT = 'BdsDxe: starting Boot00F1 "UEFI USB" from PciRoot(0x0)/Pci(0x3,0x0)/USB(0x1,0x0)\n'


def logs(*, cut=False, query="compare", d=200000, e=100000, s=150000,
         status="NORMAL", winner="desktop", budget="350 650"):
    desktop = f"""PAOS INIT desktop 10.77.0.11
FABRIC BOOT desktop 0123456789abcdef
ASSIST QUERY
ASSIST CONFIRM {query}
ASSIST APPROVED {query}
ASSIST SYSTEM {budget}
ASSIST DESKTOP 600000 {d}
ASSIST SERVER 650000 {s}
FABRIC AUTH edge
FABRIC SAMPLE 1 500000 {e}
FABRIC AUTH server
FABRIC RESULT 1 {status}
FABRIC ACK 1 {status}
FABRIC DENIED server
ASSIST COMMIT {winner}
"""
    if not cut:
        desktop += f"ASSIST RESULT {winner}\nFABRIC DONE desktop\nPAOS EXIT desktop 0\n"
    server = f"""PAOS INIT server 10.77.0.12
FABRIC BOOT server 0123456789abcdef
ASSIST SERVER 650000 {s}
FABRIC AUTH desktop
FABRIC SAMPLE 1 500000 {e}
FABRIC RESULT 1 {status}
FABRIC DENIED desktop
FABRIC DONE server
PAOS EXIT server 0
"""
    edge = f"""PAOS INIT edge 10.77.0.13
FABRIC BOOT edge 0123456789abcdef
FABRIC AUTH desktop
FABRIC SAMPLE 1 500000 {e}
FABRIC UART ready
FABRIC ACK 1 {status}
FABRIC DONE edge
PAOS EXIT edge 0
"""
    resume = f"""PAOS INIT resume offline
FABRIC BOOT resume 0123456789abcdef
ASSIST RECEIPT {query} {d} {e} {s} {status} {winner} {budget}
ASSIST DENIED replay
ASSIST RESUME {winner}
FABRIC DONE resume
PAOS EXIT resume 0
"""
    return {role: (BOOT + text).encode("ascii") for role, text in
            (("desktop", desktop), ("server", server), ("edge", edge), ("resume", resume))}


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.output = Path(folder.name).resolve() / "run"
        self.output.mkdir()
        self.write()

    def write(self, *, cut=False, **settings):
        for role, data in logs(cut=cut, **settings).items():
            (self.output / (role + ".log")).write_bytes(data)
        for name in ("query", "confirm", "result", "resume"):
            path = self.output / (name + ".ppm")
            if cut and name == "result":
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(b"test")

    def check_logs(self, cut=False):
        # Isolate log rejection from pixel failures. / 单独验证日志，避免因图像错误而误判。
        with patch.object(panel_check, "check_bytes"):
            return evidence.check(self.output, cut=cut)

    def reject(self, cut=False):
        with self.assertRaises(evidence.RecordingError):
            self.check_logs(cut)

    def test_every_event_required_once_in_order(self):
        for role, data in logs().items():
            path = self.output / (role + ".log")
            lines = data.splitlines(keepends=True)
            for index, line in enumerate(lines):
                with self.subTest(role=role, index=index):
                    path.write_bytes(data.replace(line, b""))
                    self.reject()
                    path.write_bytes(data.replace(line, line * 2))
                    self.reject()
                    if index:
                        pair = lines[index - 1] + line
                        path.write_bytes(data.replace(pair, line + lines[index - 1]))
                        self.reject()
            path.write_bytes(data)

    def test_mode_and_cut_boundary(self):
        self.reject(cut=0)
        self.reject(cut=True)
        self.write(cut=True)
        self.reject()
        self.assertEqual(self.check_logs(cut=True)["events"], 32)
        path = self.output / "desktop.log"
        data = path.read_bytes()
        for changed in (data[:-1], data + b"\n", data + b"partial",
                        data + b"ASSIST RESULT desktop\n", logs()["desktop"]):
            path.write_bytes(changed)
            self.reject(cut=True)
        path.write_bytes(data)
        (self.output / "result.ppm").write_bytes(b"test")
        self.reject(cut=True)

    def test_consensus_errors(self):
        for change in (dict(query="other"), dict(s=650001), dict(d=-1), dict(e="0100000"),
                       dict(winner="edge"), dict(status="LOW"), dict(d=100000, s=100000, winner="server"),
                       dict(e=99999), dict(budget="350 649"), dict(budget="0 1000")):
            with self.subTest(change=change):
                self.write(**change)
                self.reject()

    def test_local_mismatches(self):
        for role, old, new in (
            ("server", b"/USB(", b"/Sata("), ("edge", b"starting Boot", b"loading Boot"),
            ("server", b".12", b".13"), ("resume", b"offline", b"10.77.0.11"),
            ("resume", b"abcdef", b"abcdee"), ("edge", b"abcdef", b"ABCDEF"),
            ("edge", b"ACK 1", b"ACK 2"), ("server", b"500000", b"500001"),
            ("desktop", b"650000", b"649999"), ("desktop", b"600000", b"8191"),
            ("desktop", b"600000", b"786433"), ("desktop", b"APPROVED compare", b"APPROVED show"),
            ("desktop", b"ASSIST QUERY", b"ASSIST QUERY\x00"), ("desktop", b"COMMIT", b"FAIL"),
            ("resume", b"200000 100000", b"100000 200000"), ("resume", b"350 650", b"700 300"),
            ("resume", b"compare", b"show"), ("resume", b"resume 0\n", b"resume 1\n"),
            ("resume", b"resume 0\n", b"resume 0"), ("resume", b"DENIED replay", b"SYSTEM 350 650"),
            ("resume", b"DENIED replay", b"DENIED replay\nFABRIC AUTH edge"),
            ("server", b"DONE server", b"DONE server\nPANEL READY"),
        ):
            with self.subTest(role=role, old=old):
                path = self.output / (role + ".log")
                data = path.read_bytes()
                self.assertIn(old, data)
                path.write_bytes(data.replace(old, new))
                self.reject()
                path.write_bytes(data)

    def test_ties_threshold_and_serial_noise(self):
        for d, e, s, winner in ((0, 0, 0, "desktop"), (1, 99999, 99999, "edge"),
                                (100000, 100000, 100000, "desktop"), (1, 100000, 100001, "server")):
            status = "LOW" if e < 100000 else "NORMAL"
            self.write(d=d, e=e, s=s, winner=winner, status=status)
            path = self.output / "desktop.log"
            path.write_bytes(b"\xff\x1b[HUEFI\n" + path.read_bytes().replace(b"\n", b"\r\n"))
            report = self.check_logs()
            self.assertEqual((report["events"], report["winner"], report["status"]), (34, winner, status))

    def test_unexpected_guest_lines(self):
        for role, data in logs().items():
            path = self.output / (role + ".log")
            for failure in (b"PAOS FAIL", b"Traceback (most recent call last):", b"unexpected"):
                with self.subTest(role=role, failure=failure):
                    path.write_bytes(data.replace(b"FABRIC BOOT", failure + b"\nFABRIC BOOT"))
                    self.reject()
                    path.write_bytes(data)

    def test_exact_files_and_bounds(self):
        other = self.output / "extra.txt"
        other.touch()
        self.reject()
        other.unlink()
        for path in self.output.iterdir():
            data = path.read_bytes()
            path.unlink()
            self.reject()
            path.write_bytes(b"")
            self.reject()
            with path.open("wb") as target:
                target.truncate(1 + (panel_check.MAX_BYTES if path.suffix == ".ppm" else 1 << 20))
            self.reject()
            path.write_bytes(data)
        path = self.output / "resume.log"
        outside = self.output.parent / "outside.log"
        path.rename(outside)
        path.symlink_to(outside)
        self.reject()
        path.unlink()
        os.link(outside, path)
        self.reject()
        path.unlink()
        os.mkfifo(path)
        self.reject()

    def render(self, phase, text=""):
        frame = assets.compose(phase, text, width=800).convert("RGB")
        frame.save(self.output / (phase.lower() + ".ppm"), format="PPM")

    def test_frames_and_cli(self):
        self.render("QUERY")
        self.render("CONFIRM", "compare device memory")
        self.render("RESULT", "desktop")
        self.render("RESUME", "desktop")
        cmd = [sys.executable, "-B", "-m", "distribution.assistant.evidence", str(self.output)]
        success = subprocess.run(cmd, capture_output=True, check=True, timeout=15)
        self.assertEqual(json.loads(success.stdout), {
            "scope": "offline-consistency-only", "enrollment": "0123456789abcdef",
            "query": "compare", "winner": "desktop", "status": "NORMAL", "desktop": 200000,
            "edge": 100000, "server": 150000, "cost": 350, "remaining": 650,
            "cut": False, "events": 34,
        })
        for phase, wrong, right in (("CONFIRM", "show memory usage", "compare device memory"),
                                    ("RESULT", "edge", "desktop"), ("RESUME", "server", "desktop")):
            self.render(phase, wrong)
            with self.assertRaisesRegex(evidence.RecordingError, phase):
                evidence.check(self.output, cut=False)
            self.render(phase, right)
        with (self.output / "resume.log").open("ab") as stream:
            stream.write(b"ASSIST FAIL never-echo-this\n")
        failure = subprocess.run(cmd, capture_output=True, timeout=15)
        self.assertEqual((failure.returncode, failure.stdout), (1, b""))
        self.assertNotIn(b"never-echo-this", failure.stderr)

    def test_show_cut_with_real_frames(self):
        self.write(cut=True, query="show", e=99999, s=500000, status="LOW", winner="server")
        self.render("QUERY")
        self.render("CONFIRM", "show memory usage")
        self.render("RESUME", "server")
        report = evidence.check(self.output, cut=True)
        self.assertEqual((report["query"], report["winner"], report["events"]), ("show", "server", 32))


if __name__ == "__main__":
    unittest.main()
