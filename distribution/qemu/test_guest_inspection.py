"""Offline guest inspection and raw frame rejection / 离线验证访客查询与非法帧拒绝。"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


BASH = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt" else "bash"
MODE = "LOCAL_SIMULATION_ONLY"
SERVICE = dict(mode=MODE, capabilities=[
    dict(domain_id="domain:demo", capability_id="cap:mock-temperature",
         provider_id="principal:mock-sensor", version="1.0.0")
])
MEMORY = "MemTotal: 524288 kB\nMemAvailable: 131072 kB\n"
CPU = "processor\t: 0\nmodel name : processor\nprocessor\t: 1\n"
HARNESS = r"""
busybox() {
    if test "$BLOCKS" = real; then
        case "$1" in stat|awk) command busybox "$@"; return ;; esac
    fi
    case "$*" in
        'id -u') echo 65534 ;;
        'uname -m') echo "$ARCH" ;;
        'stat -f -c %b %a %S ./state') echo "$BLOCKS" ;;
        'hexdump '*) /usr/bin/od -An -tx1 | /usr/bin/tr -d ' \n' ;;
        'dd '*|'tr '*|'awk '*) "$@" ;;
        *) exit 90 ;;
    esac
}
paos() {
    printf '%s\n' "$*" >> calls
    test "$1" = ./state/paos/pilot.db || exit 91
    shift
    case "$*" in
        status|discover|'run-status run:boot') /bin/cat "$1" ;;
        *) exit 92 ;;
    esac
}
paos-locald() { echo locald >> calls; exit 93; }
. ./guest
"""


class GuestInspection(unittest.TestCase):
    def boot(self, frames, resume=False, arch="x86_64", cpu=CPU, memory=MEMORY,
             blocks="4096 123 4096"):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "state").mkdir()
            script = Path(__file__).with_name("console.sh").read_text(encoding="utf-8")
            script = script.replace("/state", "./state").replace("/proc/", "./")
            (root / "guest").write_bytes(script.encode())
            (root / "cpuinfo").write_bytes(cpu.encode())
            (root / "meminfo").write_bytes(memory.encode())
            (root / "calls").write_bytes(b"")
            for name, data in self.fixtures.items():
                (root / name).write_bytes(json.dumps(data, indent=2).encode())
            delim = b"\r" if resume else b"\n"
            result = subprocess.run(
                [BASH, "-c", HARNESS, "fixture", "cr" if resume else "lf",
                 "console-resume" if resume else "console-first"],
                cwd=root, env=dict(os.environ, ARCH=arch, BLOCKS=blocks),
                input=delim.join([*frames, b"quit", b""]), capture_output=True, timeout=60)
            self.assertEqual(result.stderr, b"")
            calls = (root / "calls").read_text().splitlines()
            return result.returncode, result.stdout.splitlines()[1:], calls

    def setUp(self):
        self.fixtures = {"discover": SERVICE}

    @unittest.skipUnless(os.name == "posix" and shutil.which("busybox"), "needs POSIX BusyBox")
    def test_busybox_resource_applets(self):
        rc, lines, calls = self.boot([b"system"], blocks="real")
        self.assertEqual((rc, calls), (0, []))
        self.assertTrue(lines[1].startswith(b"PAOS_REPLY system "))
        data = json.loads(lines[1].split(b" ", 2)[2])
        self.assertEqual(data["cpu_count"], 2)
        self.assertEqual(data["mem_available_kib"], 131072)
        self.assertGreater(data["state_total_kib"], 0)
        self.assertGreaterEqual(data["state_available_kib"], 0)
        self.assertLessEqual(data["state_available_kib"], data["state_total_kib"])

    def test_read_only_dialogue(self):
        malformed = [b"systemX", b"sys\0tem", b"service\0", b"xxxxxxxxrevoke"]
        frames = [b"status", b"system extra", b"system", b"serviceX", b"service",
                  b"status", *malformed, b"task"]
        for resume, arch in [(False, "x86_64"), (True, "aarch64")]:
            with self.subTest(arch=arch):
                n = int(resume)
                status = dict(mode=MODE, grants=1, revoked_grants=0, consumed_calls=n,
                              completed_invocations=n, runs=1, audit_records=1 + 2*n)
                task = dict(run_id="run:boot", invocation_id=None, run_status="queued")
                if resume:
                    task.update(invocation_id="inv:boot", run_status="succeeded",
                                invocation_status="succeeded")
                self.fixtures.update({"status": status, "run-status": task})
                system = dict(arch=arch, uid=65534, cpu_count=2, mem_total_kib=524288,
                              mem_available_kib=131072, state_total_kib=16384,
                              state_available_kib=492)
                rc, lines, calls = self.boot(frames, resume, arch)
                self.assertEqual(rc, 0)
                self.assertEqual(calls, ["./state/paos/pilot.db " + verb for verb in
                                         ("status", "discover", "status", "run-status run:boot")])
                reject = ("rejected", None)
                expected = [("status", status), reject, ("system", system), reject,
                            ("service", SERVICE), ("status", status),
                            *[reject]*len(malformed), ("task", task), ("quit", None)]
                self.assertEqual(lines[::2], [b"PAOS_READY 65534"] * len(expected))
                self.assertEqual(len(lines), 2 * len(expected))
                for line, (verb, payload) in zip(lines[1::2], expected):
                    prefix, name, raw = line.split(b" ", 2)
                    self.assertEqual((prefix, name), (b"PAOS_REPLY", verb.encode()))
                    actual = json.loads(raw)
                    self.assertEqual(actual, payload)
                    if verb == "system":
                        for key in system.keys() - {"arch"}:
                            self.assertIs(type(actual[key]), int)

    def test_bad_resources_stop_before_dispatch(self):
        for invalid in (dict(arch="unknown"), dict(cpu=""), dict(memory=MEMORY * 2),
                        dict(memory="MemTotal: 1 kB\nMemAvailable: 2 kB\n"),
                        dict(blocks="1 2 4096"), dict(blocks="4 1 1025")):
            with self.subTest(invalid=invalid):
                rc, lines, calls = self.boot([b"system", b"service"], **invalid)
                self.assertNotEqual(rc, 0)
                self.assertEqual(lines, [b"PAOS_READY 65534"])
                self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
