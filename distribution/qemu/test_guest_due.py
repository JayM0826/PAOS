"""Offline due console wiring / 离线验证到期任务控制台。"""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).parent
BASH = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt" else "bash"
MODE = "LOCAL_SIMULATION_ONLY"
FORMAT = "paos-local-plan-1"
READ = ["plan-status plan:due", "plan-status plan:future", "status"]
RUN = ["run-due 2", "run-due 2", "resume-plan plan:future"]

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
    test "$1" = ./due.db || exit 91
    shift
    echo "$*" >> calls
    if test -f due.db && test "$(/bin/cat due.db)" = corrupt; then
        echo 'malformed store' >&2
        return 1
    fi
    if test -f "$1.stderr"; then /bin/cat "$1.stderr" >&2; fi
    case "$1" in
        init) echo initialized > due.db ;;
        grant) echo granted ;;
        stage-plan) /bin/cat "$2" > "$2.saved" ;;
        plan-status|status)
            if test "$1" = status; then set -- status totals; fi
            phase=before
            if test -f ran; then phase=after; fi
            /bin/cat "$phase-${2#plan:}" ;;
        run-due)
            if test -f ran; then item=retry; else item=run; fi
            echo yes > ran
            /bin/cat "$item"
            return "$(/bin/cat "$item.rc")" ;;
        resume-plan) /bin/cat denied; return "$(/bin/cat denied.rc)" ;;
        *) exit 92 ;;
    esac
}
"""

def manifest(name):
    return dict(format=FORMAT, plan_id="plan:" + name,
                not_before_utc=1 if name == "due" else 4102444800,
                steps=[dict(grant_id="grant:" + name, invocation_id="inv:" + name)])


def progress(name, calls):
    plan = manifest(name)
    definition = {k: plan[k] for k in ("steps", "not_before_utc")}
    raw = json.dumps(definition, sort_keys=True, separators=(",", ":")).encode()
    return dict(plan, mode=MODE, source="active", canceled=False, step_count=1,
                definition_sha256=hashlib.sha256(raw).hexdigest(),
                confirmed_steps=calls, next_step=None if calls else 1)


def triple(n):
    return dict(due=progress("due", n), future=progress("future", 0),
                totals=dict(mode=MODE, grants=2, revoked_grants=0, consumed_calls=n,
                            runs=n, completed_invocations=n, audit_records=4 + 2*n))


class GuestDue(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "due.db"
        script = (ROOT / "console.sh").read_text().replace("/state/paos/", "./")
        (self.root / "guest").write_bytes(script.encode())
        receipt = dict(invocation_id="inv:due", run_id="run:inv:due", replayed=False,
                       result=dict(simulated=True, temperature=25.3, unit="celsius"))
        report = dict(mode=MODE, format=FORMAT, plan_id="plan:due", status="succeeded",
                      completed=[receipt], failed=None)
        run = dict(mode=MODE, status="succeeded", evaluated_at_utc=1777777777,
                   plans=[report], next_cursor=None)
        denied = dict(mode=MODE, format=FORMAT, plan_id="plan:future", status="stopped",
                      completed=[], failed=dict(step=1, code="UNAVAILABLE",
                                                invocation_id="inv:future", grant_id="grant:future"))
        self.expected = dict(before=triple(0), run=run, retry=dict(run, plans=[]),
                             denied=denied, after=triple(1))
        for name in ("run", "retry", "denied"):
            self.write(name, self.expected[name])
            self.write(name + ".rc", int(name == "denied"))
        for phase in ("before", "after"):
            for key, value in self.expected[phase].items():
                self.write(phase + "-" + key, value)

    def write(self, name, value):
        (self.root / name).write_bytes(json.dumps(value, indent=2, sort_keys=True).encode())

    def boot(self, resume=True, frames=b"due\nquit\n", delimiter="lf"):
        (self.root / "ran").unlink(missing_ok=True)
        calls = self.root / "calls"
        calls.write_bytes(b"")
        result = subprocess.run(
            [BASH, "-c", HARNESS + "\n. ./guest", "fixture", delimiter,
             "console-resume" if resume else "console-first"],
            input=frames, cwd=self.root, capture_output=True, timeout=45)
        self.assertEqual(result.stderr, b"")
        replies = [line for line in result.stdout.splitlines() if line.startswith(b"PAOS_REPLY")]
        self.assertTrue(all(len(line) < 65536 for line in replies))
        return result.returncode, replies, calls.read_text().splitlines()

    def test_two_boots(self):
        for resume, delimiter in ((False, "lf"), (True, "cr")):
            frames = b"due x\ndu\0e\ndue\ndue\nquit\n"
            if resume:
                frames = frames.replace(b"\n", b"\r")
            rc, replies, calls = self.boot(resume, frames, delimiter)
            self.assertEqual(rc, 0)
            self.assertEqual(replies[:2] + replies[3:],
                             [b"PAOS_REPLY rejected null"] * 3 + [b"PAOS_REPLY quit null"])
            self.assertTrue(replies[2].startswith(b"PAOS_REPLY due "))
            self.assertEqual(json.loads(replies[2].split(b" ", 2)[2]),
                             self.expected if resume else self.expected["before"])
            setup = ["init", "grant grant:due 600 1", "stage-plan ./due.json",
                     "grant grant:future 600 1", "stage-plan ./future.json"]
            self.assertEqual(calls, READ + RUN + READ if resume else setup + READ)
            for name in ("due", "future"):
                self.assertFalse((self.root / (name + ".json")).exists())
                saved = self.root / (name + ".json.saved")
                self.assertEqual(json.loads(saved.read_text()), manifest(name))

    def test_paths(self):
        self.assertEqual(self.boot(), (1, [], []))
        for name in ("due.db", "due.json", "future.json"):
            path = self.root / name
            path.write_bytes(b"occupied")
            self.assertEqual(self.boot(False), (1, [], []))
            self.assertEqual(path.read_bytes(), b"occupied")
            path.unlink()

    def test_link(self):
        target = self.root / "target"
        target.write_bytes(b"existing")
        try:
            self.db.symlink_to(target)
        except OSError as exc:
            if os.name == "nt" and exc.winerror == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        for resume in (True, False):
            self.assertEqual(self.boot(resume), (1, [], []))
        self.assertEqual(target.read_bytes(), b"existing")

    def test_before_dispatch(self):
        self.db.write_bytes(b"existing")
        for name, key, value in [
            ("due", "confirmed_steps", 1), ("future", "next_step", None),
            ("future", "definition_sha256", "0"*64), ("due", "plan_id", "plan:future"),
            ("due", "steps", manifest("future")["steps"]), ("future", "not_before_utc", 1),
            ("totals", "consumed_calls", 1), ("totals", "audit_records", 5),
            ("totals", "revoked_grants", 1),
        ]:
            with self.subTest(key=key):
                original = self.expected["before"][name]
                self.write("before-" + name, {**original, key: value})
                self.assertEqual(self.boot(), (1, [], READ))
                self.write("before-" + name, original)

    def test_malformed_store(self):
        self.db.write_bytes(b"corrupt")
        self.assertEqual(self.boot(), (1, [], READ[:1]))
        self.assertEqual(self.db.read_bytes(), b"corrupt")

    def test_noisy_cli(self):
        for command, noise, calls in (
            ("init", b"warning", ["init"]),
            ("plan-status", b"\n", READ[:1]),
            ("run-due", b"\x00", READ + RUN[:1]),
            ("resume-plan", b"warning", READ + RUN),
        ):
            with self.subTest(command=command):
                resume = command != "init"
                if resume:
                    self.db.write_bytes(b"existing")
                diagnostic = self.root / (command + ".stderr")
                diagnostic.write_bytes(noise)
                self.assertEqual(self.boot(resume), (1, [], calls))
                diagnostic.unlink()

    def test_exits_and_charges(self):
        self.db.write_bytes(b"existing")
        self.write("after-totals", dict(triple(1)["totals"], consumed_calls=2))
        self.assertEqual(self.boot(), (1, [], READ + RUN + READ))
        self.write("after-totals", triple(1)["totals"])
        for name, code, count in (("denied", 0, 3), ("denied", 2, 3),
                                  ("retry", 1, 2), ("run", 1, 1)):
            self.write(name + ".rc", code)
            self.assertEqual(self.boot(), (1, [], READ + RUN[:count]))
            self.write(name + ".rc", int(name == "denied"))
        run = self.expected["run"]
        self.write("retry", run)
        self.assertEqual(self.boot(), (1, [], READ + RUN[:2]))
        run["plans"][0]["completed"][0]["replayed"] = True
        self.write("run", run)
        self.assertEqual(self.boot(), (1, [], READ + RUN[:1]))


if __name__ == "__main__":
    unittest.main()
