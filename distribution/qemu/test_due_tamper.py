"""Reject altered two-boot scheduling evidence / 拒绝被篡改的两次启动调度证据。"""

import unittest
from copy import deepcopy

from due_evidence import check_due
from test_due_evidence import due_pair


class DueTamperTests(unittest.TestCase):
    def setUp(self):
        self.first, self.resumed = due_pair()
        check_due(deepcopy(self.first), deepcopy(self.resumed))

    def reject(self, first, resumed):
        with self.assertRaises(RuntimeError):
            check_due(first, resumed)

    def replace(self, path, value):
        with self.subTest(path=path, value=value):
            frames = dict(first=deepcopy(self.first), resumed=deepcopy(self.resumed))
            *parents, key = path.split(".")
            target = frames
            for part in parents:
                target = target[int(part) if part.isdigit() else part]
            self.assertIn(key, target)
            target[key] = deepcopy(value)
            self.reject(frames["first"], frames["resumed"])

    def test_json_types(self):
        self.replace("first.due.confirmed_steps", False)
        self.replace("resumed.after.due.canceled", 0)
        self.replace("resumed.after.totals.runs", True)
        self.replace("resumed.denied.failed.step", True)
        self.replace("resumed.run.plans.0.completed.0.replayed", 0)
        self.replace("resumed.run.plans.0.completed.0.result.simulated", 1)

    def test_clock_bounds_and_types(self):
        for frame in ("run", "retry"):
            for invalid in (0, 4102444800, True, 1.0, "1", None):
                self.replace(f"resumed.{frame}.evaluated_at_utc", invalid)

    def test_matching_snapshots_with_wrong_definition(self):
        for plan in ("due", "future"):
            for field, value in (("not_before_utc", 2), ("definition_sha256", "0" * 64)):
                with self.subTest(plan=plan, field=field):
                    first, resumed = deepcopy(self.first), deepcopy(self.resumed)
                    for snapshot in (first, resumed["before"], resumed["after"]):
                        snapshot[plan][field] = value
                    self.reject(first, resumed)

    def test_dispatch_and_retry(self):
        plans = self.resumed["run"]["plans"]
        self.replace("resumed.run.plans", [])
        self.replace("resumed.run.plans", plans * 2)
        self.replace("resumed.retry.plans", plans)
        self.replace("resumed.retry.next_cursor", "plan:future")
        self.replace("resumed.run.plans.0.completed.0.replayed", True)
        self.replace("resumed.run.plans.0.completed.0.run_id", "run:inv:future")
        self.replace("resumed.after.due.next_step", 1)

    def test_future_admission_and_denial(self):
        future = deepcopy(self.resumed["run"]["plans"][0])
        future["plan_id"] = "plan:future"
        future["completed"][0].update(invocation_id="inv:future", run_id="run:inv:future")
        self.replace("resumed.run.plans", [future])
        self.replace("resumed.denied", future)
        self.replace("resumed.denied.failed.code", "PERMISSION_DENIED")
        self.replace("resumed.denied.failed.grant_id", "grant:due")
        self.replace("resumed.after.future.confirmed_steps", 1)
        self.replace("resumed.before.future.steps.0.invocation_id", "inv:due")

    def test_accounting(self):
        self.replace("first.totals.consumed_calls", 1)
        self.replace("resumed.before.totals.audit_records", 5)
        for key, value in dict(grants=1, revoked_grants=1, consumed_calls=2,
                               runs=0, completed_invocations=2, audit_records=7).items():
            self.replace(f"resumed.after.totals.{key}", value)

    def test_shapes_and_keys(self):
        self.replace("first.due.steps", {})
        self.replace("resumed.run.plans", None)
        self.replace("resumed.denied.failed", [])
        self.replace("resumed.retry.plans", {})
        resumed = deepcopy(self.resumed)
        del resumed["retry"]
        self.reject(deepcopy(self.first), resumed)
        self.replace("resumed.denied.failed", dict(self.resumed["denied"]["failed"], extra=0))
        self.reject(dict(deepcopy(self.first), extra=None), deepcopy(self.resumed))

    def test_swapped_records(self):
        resumed = deepcopy(self.resumed)
        after = resumed["after"]
        after["due"], after["future"] = after["future"], after["due"]
        self.reject(deepcopy(self.first), resumed)
        resumed = deepcopy(self.resumed)
        resumed["run"], resumed["retry"] = resumed["retry"], resumed["run"]
        self.reject(deepcopy(self.first), resumed)


if __name__ == "__main__":
    unittest.main()
