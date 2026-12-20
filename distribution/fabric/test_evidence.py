"""Independent log fixtures. / 独立合成的来宾日志用例。"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from . import evidence
else:
    import evidence


BOOT = b'BdsDxe: starting Boot0001 "UEFI USB" from PciRoot(0x0)/Pci(0x3,0x0)/USB(0x1,0x0)\n'
LOGS = {
    "desktop": BOOT + b"""PAOS INIT desktop 10.77.0.11
FABRIC BOOT desktop 14fedcba01112223
FABRIC READY desktop
PANEL READY
FABRIC AUTH edge
FABRIC SAMPLE 1 500000 100000
FABRIC AUTH server
FABRIC RESULT 1 NORMAL
FABRIC ACK 1 NORMAL
FABRIC DENIED server
PANEL NORMAL
FABRIC DONE desktop
PAOS EXIT desktop 0
""",
    "server": BOOT + b"""PAOS INIT server 10.77.0.12
FABRIC BOOT server 14fedcba01112223
FABRIC AUTH desktop
FABRIC SAMPLE 1 500000 100000
FABRIC RESULT 1 NORMAL
FABRIC DENIED desktop
FABRIC DONE server
PAOS EXIT server 0
""",
    "edge": BOOT + b"""PAOS INIT edge 10.77.0.13
FABRIC BOOT edge 14fedcba01112223
FABRIC AUTH desktop
FABRIC SAMPLE 1 500000 100000
FABRIC UART ready
FABRIC ACK 1 NORMAL
FABRIC DONE edge
PAOS EXIT edge 0
""",
}


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name).resolve()
        self.write()

    def write(self, *edits):
        for role, log in LOGS.items():
            for old, new in edits:
                log = log.replace(old, new)
            self.path(role).write_bytes(log)

    def path(self, role):
        return self.folder / (role + ".log")

    def reject(self, **kwargs):
        with self.assertRaises((ValueError, OSError)):
            evidence.check(self.folder, **kwargs)

    def test_both_threshold_sides_and_serial_noise(self):
        self.write((b"\n", b"\r\n"), (b"FABRIC BOOT", b"\xff\x1b[HUEFI\nFABRIC BOOT"))
        result = evidence.check(self.folder)
        self.assertEqual((result["status"], result["events"]), ("NORMAL", 23))
        self.write((b"100000", b"99999"), (b"NORMAL", b"LOW"))
        self.assertEqual(evidence.check(self.folder)["status"], "LOW")

    def test_normal_and_disrupted_are_distinct(self):
        self.reject(disrupt=True)
        self.reject(disrupt=0)
        self.write((b"PANEL READY\n", b"PANEL READY\nFABRIC LOST server\nFABRIC REJOIN server\n"))
        self.reject()
        self.assertEqual(evidence.check(self.folder, disrupt=True)["events"], 25)
        self.write((b"PANEL READY\n", b"PANEL READY\nFABRIC REJOIN server\nFABRIC LOST server\n"))
        self.reject(disrupt=True)

    def test_usb_start_device_path_and_exit(self):
        self.write((b"Boot0001", b"Boot00F3"), (b"UEFI USB", b"PAOS lab"),
                   (b"/Pci(0x3,0x0)", b"/Pci(0x1,0x0)/Pci(0x5,0x2)"))
        self.assertEqual(evidence.check(self.folder)["events"], 23)
        for old, new in ((b"starting Boot", b"loading Boot"), (b"/USB(", b"/Sata("),
                         (b"/USB(0x1,0x0)", b"/USB(x)"), (b"UEFI USB", b"UEFI\0USB"),
                         (b"10.77.0.12", b"10.77.0.11"), (b"EXIT edge 0", b"EXIT edge 1")):
            with self.subTest(old=old):
                self.write((old, new))
                self.reject()

    def test_every_marker_once_in_order(self):
        for role, log in LOGS.items():
            lines = log.splitlines(keepends=True)
            path = self.path(role)
            for i, line in enumerate(lines):
                with self.subTest(role=role, marker=i):
                    path.write_bytes(log.replace(line, b""))
                    self.reject()
                    path.write_bytes(log.replace(line, line * 2))
                    self.reject()
                    if i:
                        pair = lines[i-1] + line
                        path.write_bytes(log.replace(pair, line + lines[i-1]))
                        self.reject()
            path.write_bytes(log)

    def test_unexpected_bytes_and_events(self):
        for event in (b"FABRIC ERROR\n", b"FABRIC ACK", b"\x1bPANEL LOW\n",
                      b"\x00FABRIC DENIED server\n", b"FABRIC \xff\n"):
            self.path("desktop").write_bytes(LOGS["desktop"] + event)
            self.reject()
        self.path("desktop").write_bytes(LOGS["desktop"][:-1])
        self.reject()

    def test_mixed_experiments_wrong_roles_or_different_samples(self):
        for old, new in ((b"14fedcba", b"14fedcbb"), (b"server", b"edge"),
                         (b"100000", b"100001"), (b"1 NORMAL", b"2 NORMAL")):
            self.path("server").write_bytes(LOGS["server"].replace(old, new))
            self.reject()

    def test_consistent_but_impossible_and_noncanonical_readings(self):
        for data in (b"0 0", b"8191 8191", b"786433 786433", b"8192 8193", b"8192 08192",
                     b"8192 -1", b"8192 +8192", b"8192  8192", b"0500000 100000"):
            self.write((b"500000 100000", data))
            self.reject()

    def test_wrong_consensus_does_not_override_threshold(self):
        self.write((b"NORMAL", b"LOW"))
        self.reject()
        self.write((b"100000", b"99999"))
        self.reject()

    def test_files_are_bounded(self):
        path = self.path("edge")
        path.write_bytes(LOGS["edge"] + b"\n" * (1 << 20))
        self.reject()
        path.unlink()
        self.reject()

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX files")
    def test_links_and_pipes(self):
        path = self.path("edge")
        copy = self.folder / "copy"
        path.rename(copy)
        path.symlink_to(copy)
        self.reject()
        path.unlink()
        os.link(copy, path)
        self.reject()
        path.unlink()
        os.mkfifo(path)
        self.reject()

    def test_cli_does_not_echo_untrusted_logs(self):
        def run():
            return subprocess.run(
                [sys.executable, "-B", evidence.__file__, self.folder],
                capture_output=True, timeout=10,
            )

        first = run()
        self.assertEqual(first.returncode, 0)
        self.assertEqual(json.loads(first.stdout)["scope"], "offline-consistency-only")
        self.path("server").write_bytes(b"FABRIC DO_NOT_ECHO\n")
        failed = run()
        self.assertEqual(failed.returncode, 1)
        self.assertNotIn(b"DO_NOT_ECHO", failed.stdout + failed.stderr)


if __name__ == "__main__":
    unittest.main()
