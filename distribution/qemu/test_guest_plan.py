"""Offline guest wiring only / 仅验证离线访客控制台接线。"""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).parent
BASH = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt" else "bash"
STEPS = [{"grant_id": "grant:" + name, "invocation_id": "inv:" + name}
         for name in ("first", "second")]

HARNESS = r"""
busybox() {
    case "$1" in
        id) echo 65534 ;;
        hexdump) /usr/bin/od -An -tx1 | /usr/bin/tr -d ' \n' ;;
        dd|tr|grep|rm) "$@" ;;
        *) exit 90 ;;
    esac
}
paos() {
    test "$1" = ./plan.db || exit 91
    shift
    if test -f committed; then count=$((count + 1)); fi
    echo "$*" >> calls
    echo diagnostic >&2
    case "$1" in
        init) echo initialized > plan.db ;;
        grant) echo granted ;;
        stage-plan) /bin/cat "$2" > staged ;;
        plan-status) /bin/cat "progress$count" ;;
        status) /bin/cat "totals$count" ;;
        resume-plan) echo yes > committed; /bin/cat report; return "$code" ;;
        *) exit 92 ;;
    esac
}
count=$3
code=$4
"""


class GuestPlan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        script = (ROOT / "console.sh").read_text().replace("/state/paos/", "./")
        (self.root / "guest").write_bytes(script.encode())
        for n in range(3):
            self.fixture(f"progress{n}", dict(source="active", plan_id="plan:console",
                         canceled=False, not_before_utc=None, step_count=2,
                         steps=STEPS, confirmed_steps=n))
            self.fixture(f"totals{n}", dict(grants=max(1, n), revoked_grants=0,
                         consumed_calls=n, completed_invocations=n,
                         runs=n, audit_records=(2, 5, 9)[n]))

    def fixture(self, name, data):
        (self.root / name).write_bytes(json.dumps(data, indent=2).encode())

    def boot(self, n, code, frames=b"plan\nquit\n"):
        self.fixture("report", dict(status="succeeded" if n else "stopped",
                     failed=None if n else dict(step=2, code="PERMISSION_DENIED"),
                     completed=[dict(replayed=True)] * n + [dict(replayed=False)]))
        run = subprocess.run([BASH, "-c", HARNESS + "\n. ./guest", "fixture", "lf",
                              "console-resume" if n else "console-first", str(n), str(code)],
                             cwd=self.root, input=frames, capture_output=True, timeout=45)
        self.assertEqual(run.stderr, b"")
        self.assertNotIn(b"diagnostic", run.stdout)
        return run.returncode, [line for line in run.stdout.splitlines()
                                if line.startswith(b"PAOS_REPLY")]

    def test_two_sessions(self):
        for mode in ("cr", "lf"):
            self.assertIn(f'as_user /bin/sh /console.sh {mode} "$phase"',
                          (ROOT / "init.sh").read_text())
        for n in range(2):
            rc, lines = self.boot(n, 1 - n, b"plan x\npl\0an\nplan\nplan\nquit\n")
            self.assertEqual(rc, 0)
            rejected = b"PAOS_REPLY rejected null"
            self.assertEqual(lines[:2] + lines[3:], [rejected] * 3 + [b"PAOS_REPLY quit null"])
            self.assertTrue(lines[2].startswith(b"PAOS_REPLY plan "))
            data = json.loads(lines[2].split(b" ", 2)[2])
            self.assertEqual(set(data), {"before", "result", "after", "totals"})
            self.assertEqual(data["before"]["confirmed_steps"], n)
            self.assertEqual(data["after"]["confirmed_steps"], n + 1)
            self.assertEqual(data["totals"]["consumed_calls"], n + 1)
            (self.root / "committed").unlink()
        self.assertEqual(json.loads((self.root / "staged").read_text()),
                         dict(format="paos-local-plan-1", plan_id="plan:console", steps=STEPS))
        read = ["plan-status plan:console", "status"]
        resume = ["resume-plan plan:console"] + read
        self.assertEqual((self.root / "calls").read_text().splitlines(),
                         ["init", "grant grant:first 600 1", "stage-plan ./console-plan.json"]
                         + read + resume + read + ["grant grant:second 600 1"] + resume)

    def test_unexpected_success(self):
        self.assertEqual(self.boot(0, 0), (1, []))

    def test_unexpected_totals_before_grant(self):
        (self.root / "plan.db").write_bytes(b"existing")
        valid = json.loads((self.root / "totals1").read_text())
        for key, value in [("audit_records", 6), ("runs", 2),
                           ("consumed_calls", 2), ("revoked_grants", 1)]:
            with self.subTest(key=key):
                self.fixture("totals1", {**valid, key: value})
                calls = self.root / "calls"
                calls.write_bytes(b"")
                result = self.boot(1, 0)
                self.assertEqual(calls.read_text().splitlines(),
                                 ["plan-status plan:console", "status"])
                self.assertEqual(result, (1, []))
