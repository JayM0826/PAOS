"""Offline cancellation console tests / 离线验证取消计划跨启动保持停止。"""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


BASH = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt" else "bash"
PLAN = "plan:cancel"
MODE = "LOCAL_SIMULATION_ONLY"
FORMAT = "paos-local-plan-1"
READ = ["plan-status plan:cancel", "status"]
FIRST = ["init", "grant grant:one 600 1", "stage-plan ./cancel.json",
         "resume-plan plan:cancel", READ[0], "cancel-plan plan:cancel",
         "cancel-plan plan:cancel", *READ]
RESUME = [*READ, "grant grant:two 600 1", "run-due 2", "resume-plan plan:cancel", *READ]

HARNESS = r"""
busybox() {
    case "$1" in
        id) echo 65534 ;;
        hexdump) /usr/bin/od -An -tx1 | /usr/bin/tr -d ' \n' ;;
        dd|tr|grep|rm|stat) "$@" ;;
        *) exit 90 ;;
    esac
}
paos() {
    test "$1" = ./cancel.db || exit 91
    shift
    echo "$*" >> calls
    read -r n < index
    echo "$((n + 1))" > index
    case "$1" in
        init) echo initialized > cancel.db ;;
        stage-plan) /bin/cat "$2" > saved ;;
    esac
    if test -f "$n.err"; then /bin/cat "$n.err" >&2; fi
    /bin/cat "$n.json"
    return "$(/bin/cat "$n.rc")"
}
"""


class GuestCancel(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "cancel.db"
        script = Path(__file__).with_name("console.sh").read_text(encoding="utf-8")
        (self.root / "guest").write_bytes(script.replace("/state/paos/", "./").encode())
        steps = [dict(grant_id="grant:" + i, invocation_id="inv:" + i) for i in ("one", "two")]
        definition = dict(not_before_utc=1, steps=steps)
        raw = json.dumps(definition, sort_keys=True, separators=(",", ":")).encode()
        self.manifest = dict(definition, format=FORMAT, plan_id=PLAN)
        partial = dict(self.manifest, mode=MODE, source="active", step_count=2,
                       definition_sha256=hashlib.sha256(raw).hexdigest(),
                       canceled=False, confirmed_steps=1, next_step=2)
        frozen = dict(partial, canceled=True, next_step=None)
        receipt = dict(invocation_id="inv:one", run_id="run:inv:one", replayed=False,
                       result=dict(simulated=True, temperature=25.3, unit="celsius"))
        stop = dict(mode=MODE, format=FORMAT, plan_id=PLAN, status="stopped",
                    completed=[receipt], failed=dict(steps[1], step=2, code="PERMISSION_DENIED"))
        cancel = dict(mode=MODE, plan_id=PLAN, status="canceled")
        totals = dict(mode=MODE, grants=1, revoked_grants=0, consumed_calls=1,
                      runs=1, completed_invocations=1, audit_records=6)
        self.first = dict(stop=stop, partial=partial, cancel=cancel, twice=cancel,
                          frozen=frozen, totals=totals)
        run = dict(mode=MODE, status="succeeded", evaluated_at_utc=1777777777,
                   plans=[], next_cursor=None)
        denied = dict(stop, completed=[], failed=dict(steps[0], step=1, code="CONFLICT"))
        self.resume = dict(before=frozen, initial=totals, run=run, denied=denied,
                           after=frozen, totals=dict(totals, grants=2, audit_records=7))

    def boot(self, resume=True, probes=False, outputs=None, exits=None):
        sequence = (["before", "initial", "grant", "run", "denied", "after", "totals"]
                    if resume else ["init", "grant", "stage", *self.first])
        expected = self.resume if resume else self.first
        for index, key in enumerate(sequence):
            value = (outputs or {}).get(key, expected.get(key, {}))
            code = (exits or {}).get(key, int(key in ("stop", "denied")))
            data = json.dumps(value, sort_keys=True, indent=2).encode()
            (self.root / f"{index}.json").write_bytes(data)
            (self.root / f"{index}.rc").write_bytes(str(code).encode())
        (self.root / "index").write_bytes(b"0\n")
        calls = self.root / "calls"
        calls.write_bytes(b"")
        frames = b"cancel extra\ncan\0cel\ncancel\ncancel\nquit\n" if probes else b"cancel\nquit\n"
        result = subprocess.run(
            [BASH, "-c", HARNESS + "\n. ./guest", "fixture", "cr" if resume else "lf",
             "console-resume" if resume else "console-first"],
            input=frames.replace(b"\n", b"\r") if resume else frames,
            cwd=self.root, capture_output=True, timeout=45)
        self.assertEqual(result.stderr, b"")
        replies = [line for line in result.stdout.splitlines() if line.startswith(b"PAOS_REPLY")]
        self.assertTrue(all(len(line) < 65536 for line in replies))
        return result.returncode, replies, calls.read_text().splitlines()

    def test_two_boots(self):
        for resume in (False, True):
            if resume:
                for suffix in ("-wal", "-shm"):
                    (self.root / ("cancel.db" + suffix)).touch()
            rc, replies, calls = self.boot(resume, probes=True)
            self.assertEqual(rc, 0, calls)
            self.assertEqual(calls, RESUME if resume else FIRST)
            self.assertEqual(replies[:2] + replies[3:],
                             [b"PAOS_REPLY rejected null"] * 3 + [b"PAOS_REPLY quit null"])
            self.assertTrue(replies[2].startswith(b"PAOS_REPLY cancel "))
            self.assertEqual(json.loads(replies[2].split(b" ", 2)[2]),
                             self.resume if resume else self.first)
            self.assertFalse((self.root / "cancel.json").exists())
            self.assertEqual(json.loads((self.root / "saved").read_bytes()), self.manifest)

    def test_paths(self):
        self.assertEqual(self.boot(), (1, [], []))
        for name in ("cancel.db", "cancel.json", "cancel.db-journal", "cancel.db-wal", "cancel.db-shm"):
            path = self.root / name
            path.write_bytes(b"occupied")
            self.assertEqual(self.boot(False), (1, [], []))
            self.assertEqual(path.read_bytes(), b"occupied")
            path.unlink()

    def test_links(self):
        target = self.root / "target"
        target.write_bytes(b"existing")
        for name in ("cancel.db", "cancel.json", "cancel.db-wal"):
            path = self.root / name
            try:
                path.symlink_to(target)
            except OSError as exc:
                if os.name == "nt" and exc.winerror == 1314:
                    self.skipTest("Windows symlink privilege unavailable")
                raise
            for resume in (False, True):
                self.assertEqual(self.boot(resume), (1, [], []))
            self.assertEqual(target.read_bytes(), b"existing")
            path.unlink()

    def test_resume_refuses_hard_links_before_cli(self):
        target = self.root / "target"
        target.write_bytes(b"untouched")
        for suffix in ("", "-wal", "-shm"):
            with self.subTest(suffix=suffix):
                if suffix:
                    self.db.write_bytes(b"existing")
                path = self.root / ("cancel.db" + suffix)
                path.hardlink_to(target)
                self.assertEqual(self.boot(), (1, [], []))
                self.assertTrue(path.samefile(target))
                self.assertEqual(target.read_bytes(), b"untouched")
                path.unlink()

    def test_refuse_before_grant(self):
        self.db.write_bytes(b"existing")
        steps = self.manifest["steps"]
        for key, value in [
            ("confirmed_steps", 2), ("canceled", False), ("next_step", 2),
            ("plan_id", "plan:other"), ("definition_sha256", "0"*64),
            ("steps", [steps[0], dict(steps[1], grant_id="grant:one")]),
            ("steps", steps[::-1]), ("not_before_utc", 2), ("source", "snapshot"),
            ("audit_records", 7), ("consumed_calls", 2), ("revoked_grants", 1),
            ("grants", 2), ("runs", 0), ("completed_invocations", True),
        ]:
            with self.subTest(key=key):
                name = "before" if key in self.resume["before"] else "initial"
                bad = dict(self.resume[name], **{key: value})
                self.assertEqual(self.boot(outputs={name: bad}), (1, [], READ))

    def test_exits_and_noise(self):
        for key, code, count in (("stop", 0, 4), ("twice", 1, 7)):
            self.assertEqual(self.boot(False, exits={key: code}), (1, [], FIRST[:count]))
            self.db.unlink()
        self.db.write_bytes(b"existing")
        for key, code, count in (("before", 1, 1), ("grant", 1, 3), ("run", 1, 4),
                                 ("denied", 0, 5), ("denied", 2, 5)):
            self.assertEqual(self.boot(exits={key: code}), (1, [], RESUME[:count]))
        (self.root / "0.err").write_bytes(b"\0\n")
        self.assertEqual(self.boot(), (1, [], READ[:1]))

    def test_replay_restart_and_extra_charge(self):
        self.first["stop"]["completed"][0]["replayed"] = True
        self.assertEqual(self.boot(False), (1, [], FIRST[:4]))
        for name, change, count in (
            ("run", dict(plans=[self.first["stop"]]), 4),
            ("denied", dict(completed=self.first["stop"]["completed"]), 5),
            ("after", dict(canceled=False), 7), ("totals", dict(consumed_calls=2), 7),
        ):
            bad = dict(self.resume[name], **change)
            self.assertEqual(self.boot(outputs={name: bad}), (1, [], RESUME[:count]))


if __name__ == "__main__":
    unittest.main()
