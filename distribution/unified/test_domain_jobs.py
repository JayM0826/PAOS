"""Offline worker overlap, pressure and failure checks. / 离线验证并发重叠、背压与故障处理。"""
from threading import Barrier, Event, Thread, get_ident
import time
import unittest
from unittest.mock import Mock

from .domain_jobs import Jobs


def success(n):
    return dict(ok=True, data=dict(id=n, cap="memory.read", name="", status="done", result=42))


class LocalJobs(unittest.TestCase):
    def pool(self, callback):
        jobs = Jobs(callback)
        self.addCleanup(jobs.close)
        return jobs

    def wait_until(self, predicate):
        end = time.monotonic() + 5
        while not predicate():
            if time.monotonic() >= end:
                self.fail("worker did not reach expected state")
            time.sleep(.001)

    def blocked(self):
        gate = Barrier(3, timeout=5)
        release = Event()
        intervals = {}
        calls = []

        def run(actor, request):
            n = request["id"]
            calls.append((actor, request.copy()))
            if n in (1, 2):
                start = time.perf_counter_ns()
                gate.wait()
                if not release.wait(5):
                    raise TimeoutError
                intervals[n] = (get_ident(), start, time.perf_counter_ns())
            return success(n)

        jobs = self.pool(run)
        self.addCleanup(release.set)
        self.assertEqual(jobs.submit("alpha", 1), 1)
        self.assertEqual(jobs.submit("beta", 2, 32), 2)
        gate.wait()
        return jobs, release, intervals, calls

    def test_overlap_backpressure_cancel_and_redaction(self):
        jobs, release, intervals, calls = self.blocked()
        for n in range(3, 9):
            self.assertEqual(jobs.submit("alpha", n), n)
        snapshot = jobs.list()
        self.assertEqual([r["status"] for r in snapshot], ["running"]*2 + ["queued"]*6)
        self.assertFalse(jobs.cancel(1))
        self.assertRaises(ValueError, jobs.submit, "beta", 1)
        self.assertRaises(ValueError, jobs.submit, "beta", 3, 1)
        self.assertRaises(OverflowError, jobs.submit, "beta", 9)
        self.assertTrue(jobs.cancel(5))
        self.assertFalse(jobs.cancel(5))
        self.assertEqual(jobs.submit("beta", 9), 9)
        self.assertEqual(len(calls), 2)
        release.set()
        self.wait_until(lambda: jobs.list()[-1]["status"] == "done")
        jobs.close()
        a, b = intervals[1], intervals[2]
        self.assertNotEqual(a[0], b[0])
        self.assertGreater(min(a[2], b[2]) - max(a[1], b[1]), 0)
        self.assertIn(("alpha", dict(op="task.run", id=1)), calls)
        self.assertIn(("beta", dict(op="task.run", id=2, grant=32)), calls)
        self.assertEqual(sorted(req["id"] for _, req in calls), [1, 2, 3, 4, 6, 7, 8, 9])
        self.assertEqual(jobs.list()[4]["status"], "cancelled")
        self.assertEqual(jobs.list()[1], dict(id=2, actor="beta", task=2, status="done"))
        self.assertTrue(all(row.keys() == {"id", "actor", "task", "status"} for row in jobs.list()))
        snapshot[0]["actor"] = "beta"
        self.assertEqual(jobs.list()[0]["actor"], "alpha")

    def test_close_cancels_waiters_and_waits_for_running(self):
        jobs, release, _, calls = self.blocked()
        jobs.submit("beta", 3)
        closing = Thread(target=jobs.close)
        closing.start()
        self.wait_until(lambda: jobs.list()[2]["status"] == "cancelled")
        self.assertTrue(closing.is_alive())
        self.assertRaises(ValueError, jobs.submit, "alpha", 4)
        release.set()
        closing.join(5)
        self.assertFalse(closing.is_alive())
        self.assertEqual(len(calls), 2)
        self.assertEqual([r["status"] for r in jobs.list()], ["done", "done", "cancelled"])

    def test_history_never_overwritten(self):
        jobs, release, _, calls = self.blocked()
        for n in range(3, 129):
            self.assertEqual(jobs.submit("alpha", 3, 1), n)
            self.assertTrue(jobs.cancel(n))
        self.assertRaises(OverflowError, jobs.submit, "beta", 128)
        release.set()
        jobs.close()
        self.assertEqual(len(jobs.list()), 128)
        self.assertEqual(len(calls), 2)

    def test_failure_does_not_replay_or_stop_workers(self):
        def run(actor, req):
            if req["id"] == 1:
                raise RuntimeError("private")
            return {2: dict(ok=False, error="denied"), 3: dict(ok=False, error="timeout"),
                    4: dict(ok=1, data=True), 5: None, 6: success(6)}[req["id"]]

        callback = Mock(side_effect=run)
        jobs = self.pool(callback)
        for n in range(1, 7):
            jobs.submit("alpha", n)
        self.wait_until(lambda: all(r["status"] not in ("running", "queued") for r in jobs.list()))
        self.assertEqual([r["status"] for r in jobs.list()],
                         ["uncertain", "denied", "uncertain", "uncertain", "uncertain", "done"])
        self.assertEqual(callback.call_count, 6)

    def test_only_matching_valid_receipts_count(self):
        base = success(1)["data"]
        file = dict(base, cap="file.inspect", name="demo")
        lock = dict(file, cap="file.protect", result=1)
        invalid = [None, {}, 42, dict(base, id=True), dict(base, id=2), dict(base, result=False),
                   dict(base, name="demo"), dict(base, status="approved"), dict(base, cap="fake"),
                   dict(base, extra=True), dict(base, result=-1), dict(file, name="a!"),
                   dict(file, result=81), dict(lock, result=2), dict(lock, result=True)]
        valid = [base, file, lock]
        callback = Mock(side_effect=[dict(ok=True, data=item) for item in invalid + valid])
        jobs = self.pool(callback)
        for _ in invalid + valid:
            jobs.submit("alpha", 1)
            self.wait_until(lambda: jobs.list()[-1]["status"] not in ("queued", "running"))
        self.assertEqual([r["status"] for r in jobs.list()],
                         ["uncertain"]*len(invalid) + ["done"]*len(valid))

    def test_invalid_inputs(self):
        self.assertRaises(ValueError, Jobs, None)
        jobs = self.pool(self.fail)
        for actor in ("gamma", None, [], True, 1):
            self.assertRaises(ValueError, jobs.submit, actor, 1)
        for invalid in (True, 1.0, "1", 0, -1, 129, []):
            self.assertRaises(ValueError, jobs.submit, "alpha", invalid)
            self.assertRaises(ValueError, jobs.cancel, invalid)
            self.assertRaises(ValueError, jobs.submit, "alpha", 1, invalid)
        self.assertRaises(ValueError, jobs.cancel, 1)
        self.assertRaises(ValueError, jobs.submit, "beta", 1, 33)
        self.assertEqual(jobs.list(), [])
