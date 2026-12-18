"""Offline guest snapshot protocol / 离线访客快照协议。"""

import hashlib
import json
import sqlite3
import unittest
from unittest.mock import patch

import test_guest_plan as plan


HARNESS = plan.HARNESS.replace("dd|", "sha256sum|cmp|dd|").replace("paos() {", "active() {") + r"""
paos() {
    echo "$*" >> trace
    case "$*" in
        "./plan.db snapshot ./partial.sqlite"|"./plan.db snapshot ./complete.sqlite")
            (set -C; echo saved > "$3") ;;
        "./partial.sqlite snapshot-info") /bin/cat info ;;
        "./partial.sqlite plan-status plan:console") /bin/cat partial ;;
        "./complete.sqlite plan-status plan:console") /bin/cat complete ;;
        "./partial.sqlite snapshot-compare ./complete.sqlite") /bin/cat forward ;;
        "./complete.sqlite snapshot-compare ./partial.sqlite")
            /bin/cat reverse
            return 1 ;;
        "./plan.db status")
            if test -f drift && test -f complete.sqlite; then
                /bin/cat totals1
            else
                active "$@"
            fi ;;
        *) active "$@" ;;
    esac
}
"""


class GuestSnap(unittest.TestCase):
    def setUp(self):
        self.guest = plan.GuestPlan()
        self.addCleanup(self.guest.doCleanups)
        self.guest.setUp()
        self.root = self.guest.root
        self.info = dict(format="pilot-snapshot-2", source_format="pilot-3",
                         integrity="ok", audit_watermark=5,
                         status=json.loads((self.root / "totals1").read_text()))
        self.guest.fixture("info", self.info)
        for n, name in enumerate(("partial", "complete"), 1):
            progress = json.loads((self.root / f"progress{n}").read_text())
            self.guest.fixture(name, dict(progress, source="snapshot"))
        for name, a, b in (("forward", 5, 9), ("reverse", 9, 5)):
            self.guest.fixture(name, dict(format="pilot-snapshot-2",
                               baseline_audit_watermark=a, candidate_audit_watermark=b,
                               continuous=a < b, checks=dict(audit_prefix=a < b)))

    def boot(self, n, frames=b"plan\nsnap\nquit\n", harness=HARNESS):
        with patch.object(plan, "HARNESS", harness):
            return self.guest.boot(n, 1 - n, frames)

    def test_two_boots(self):
        denied = b"PAOS_REPLY rejected null"
        for n in range(2):
            rc, lines = self.boot(n, b"snap\nplan\nsn\0ap\nsnap x\nsnap\nsnap\nquit\n")
            self.assertEqual(rc, 0)
            self.assertEqual([lines[i] for i in (0, 2, 3, 5)], [denied] * 4)
            self.assertEqual(lines[6:], [b"PAOS_REPLY quit null"])
            self.assertTrue(lines[4].startswith(b"PAOS_REPLY snap "))
            self.assertLess(len(lines[4]), 65536)
            totals = json.loads(lines[1].split(b" ", 2)[2])["totals"]
            keys = ["partial"] + (["complete", "forward", "reverse"] if n else [])
            expected = {k: json.loads((self.root / k).read_text()) for k in keys}
            self.assertEqual(json.loads(lines[4].split(b" ", 2)[2]),
                             dict(expected, before=totals, after=totals))
            (self.root / "committed").unlink()
        trace = (self.root / "trace").read_text().splitlines()
        self.assertEqual(trace.count("./partial.sqlite plan-status plan:console"), 2)
        self.assertEqual([line for line in trace if " snapshot " in line],
                         ["./plan.db snapshot ./partial.sqlite",
                          "./plan.db snapshot ./complete.sqlite"])

    def assert_closed(self, n, harness=HARNESS):
        rc, lines = self.boot(n, harness=harness)
        self.assertNotEqual(rc, 0)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith(b"PAOS_REPLY plan "))

    def test_existing_partial(self):
        path = self.root / "partial.sqlite"
        path.write_bytes(b"original")
        self.assert_closed(0)
        self.assertNotIn(" snapshot ", (self.root / "trace").read_text())
        self.assertEqual(path.read_bytes(), b"original")

    def test_missing_partial(self):
        (self.root / "plan.db").write_bytes(b"existing")
        self.assert_closed(1)
        self.assertFalse((self.root / "complete.sqlite").exists())

    def seed_resume(self):
        for name in ("plan.db", "partial.sqlite"):
            (self.root / name).write_bytes(b"existing")
        digest = hashlib.sha256(b"existing").hexdigest()
        (self.root / "partial.sqlite.sha256").write_bytes(f"{digest}\n".encode())

    def test_existing_complete(self):
        self.seed_resume()
        complete = self.root / "complete.sqlite"
        with complete.open("xb") as stream:
            stream.write(b"occupied\0snapshot")
        before = {p: p.read_bytes() for p in self.root.glob("*.sqlite*")}

        self.assert_closed(1)

        read = ["./plan.db plan-status plan:console", "./plan.db status"]
        self.assertEqual((self.root / "trace").read_text().splitlines(),
                         read + ["./plan.db grant grant:second 600 1",
                                 "./plan.db resume-plan plan:console"] + read + ["./plan.db status"])
        self.assertFalse(complete.is_symlink())
        self.assertEqual({p: p.read_bytes() for p in self.root.glob("*.sqlite*")}, before)

    def test_same_count_audit_mutation(self):
        with sqlite3.connect(self.root / "seed") as db:
            db.execute("CREATE TABLE audit(outcome TEXT)")
            db.executemany("INSERT INTO audit VALUES (?)", [("ok",)] * 5)
        db.close()
        harness = HARNESS.replace("echo saved", "/bin/cat seed").replace(
            "/bin/cat forward", "return 1")
        self.assertEqual(self.boot(0, harness=harness)[0], 0)
        (self.root / "committed").unlink()
        with sqlite3.connect(self.root / "partial.sqlite") as db:
            db.execute("UPDATE audit SET outcome='no' WHERE rowid=2")
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(db.execute("SELECT count(*), max(rowid) FROM audit").fetchone(),
                             (5, 5))
        db.close()
        self.assert_closed(1, harness)
        self.assertFalse((self.root / "complete.sqlite").exists())
        self.assertNotIn(" snapshot ./complete.sqlite", (self.root / "trace").read_text())

    def test_missing_digest(self):
        self.seed_resume()
        (self.root / "partial.sqlite.sha256").unlink()
        self.assert_closed(1)
        self.assertNotIn(" snapshot ", (self.root / "trace").read_text())

    def corrupt_partial(self):
        self.seed_resume()
        self.guest.fixture("info", self.info)
        self.assert_closed(1, HARNESS.replace("/bin/cat forward", "return 1"))
        self.assertFalse((self.root / "complete.sqlite").exists())
        self.assertNotIn(" snapshot ", (self.root / "trace").read_text())

    def test_missing_last_audit_record(self):
        self.info["audit_watermark"] = 4
        self.info["status"]["audit_records"] = 4
        self.corrupt_partial()

    def test_missing_interior_audit_record(self):
        self.info["status"]["audit_records"] = 4
        self.corrupt_partial()

    def test_wrong_watermark(self):
        self.info["audit_watermark"] = 6
        self.corrupt_partial()

    def resume(self, harness=HARNESS):
        self.seed_resume()
        self.assert_closed(1, harness)
        self.assertTrue((self.root / "complete.sqlite").exists())

    def test_reverse_wrong_exit(self):
        self.resume(HARNESS.replace("return 1", "return 0"))

    def test_reverse_error_without_report(self):
        self.resume(HARNESS.replace("/bin/cat reverse", ":"))

    def test_active_drift(self):
        (self.root / "drift").touch()
        self.resume()
