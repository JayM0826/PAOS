"""Reject altered cancellation evidence across boots / 拒绝被篡改的跨启动取消证据。"""

import unittest
from copy import deepcopy

from cancel_evidence import check_cancel
from test_cancel_evidence import cancel_pair


class CancelTamperTests(unittest.TestCase):
    def setUp(self):
        self.first, self.resumed = cancel_pair()
        check_cancel(deepcopy(self.first), deepcopy(self.resumed))

    def frames(self):
        # Isolate records even if the fixture shares equal snapshots.
        return tuple({key: deepcopy(value) for key, value in frame.items()}
                     for frame in (self.first, self.resumed))

    def reject(self, first, resumed):
        with self.assertRaises(RuntimeError):
            check_cancel(first, resumed)

    def replace(self, path, value):
        with self.subTest(path=path, value=value):
            first, resumed = self.frames()
            target = {"first": first, "resumed": resumed}
            *parents, key = path.split(".")
            for part in parents:
                target = target[int(part) if part.isdigit() else part]
            self.assertIn(key, target)
            target[key] = deepcopy(value)
            self.reject(first, resumed)

    def test_exact_json_types(self):
        self.replace("first.partial.canceled", 0)
        self.replace("first.frozen.canceled", 1)
        self.replace("first.stop.completed.0.replayed", 0)
        self.replace("first.stop.completed.0.result.simulated", 1)
        self.replace("resumed.before.confirmed_steps", True)
        self.replace("resumed.denied.failed.step", True)
        self.replace("resumed.totals.consumed_calls", True)

    def test_clock(self):
        for invalid in (0, 4102444800, True, 1.0, "1", None):
            self.replace("resumed.run.evaluated_at_utc", invalid)

    def test_consistently_altered_definition(self):
        for field, value in (("not_before_utc", 2), ("definition_sha256", "0" * 64)):
            with self.subTest(field=field):
                first, resumed = self.frames()
                for snapshot in (first["partial"], first["frozen"],
                                 resumed["before"], resumed["after"]):
                    snapshot[field] = value
                self.reject(first, resumed)

    def test_partial_and_repeated_cancellation(self):
        self.replace("first.stop.failed.code", "CONFLICT")
        self.replace("first.stop.failed.step", 1)
        self.replace("first.stop.failed.grant_id", "grant:one")
        self.replace("first.stop.completed.0.replayed", True)
        self.replace("first.partial.next_step", None)
        self.replace("first.partial.steps.1.invocation_id", "inv:one")
        self.replace("first.cancel.plan_id", "plan:other")
        self.replace("first.twice.status", "succeeded")
        self.replace("first.frozen.canceled", False)
        self.replace("resumed.before.confirmed_steps", 0)
        self.replace("resumed.after.confirmed_steps", 2)
        self.replace("resumed.after.next_step", 2)
        self.replace("resumed.after.canceled", False)

    def test_unwanted_dispatch_or_manual_resume(self):
        completed = deepcopy(self.first["stop"]["completed"])
        completed[0]["replayed"] = True
        self.replace("resumed.denied.completed", completed)
        completed.append(dict(completed[0], invocation_id="inv:two",
                              run_id="run:inv:two", replayed=False))
        success = dict(self.resumed["denied"], status="succeeded",
                       failed=None, completed=completed)
        self.replace("resumed.run.plans", [success])
        self.replace("resumed.run.next_cursor", "plan:cancel")
        self.replace("resumed.denied", success)
        self.replace("resumed.denied.failed.code", "PERMISSION_DENIED")
        self.replace("resumed.denied.failed.step", 2)
        self.replace("resumed.denied.failed.invocation_id", "inv:two")
        self.replace("resumed.denied.failed.grant_id", "grant:two")

    def test_accounting(self):
        self.replace("first.totals.audit_records", 5)
        self.replace("resumed.initial.grants", 2)
        for key, value in dict(grants=1, revoked_grants=1, audit_records=6,
                               consumed_calls=2, runs=2, completed_invocations=2).items():
            self.replace(f"resumed.totals.{key}", value)
        first, resumed = self.frames()
        for totals in (first["totals"], resumed["initial"], resumed["totals"]):
            totals.update(consumed_calls=2, runs=2, completed_invocations=2)
        self.reject(first, resumed)

    def test_shapes_and_keys(self):
        self.replace("first.stop.completed", {})
        self.replace("first.frozen.steps", None)
        self.replace("resumed.run.plans", {})
        self.replace("resumed.denied.failed", [])
        self.replace("first.twice", dict(self.first["twice"], extra=False))
        run = deepcopy(self.resumed["run"])
        del run["next_cursor"]
        self.replace("resumed.run", run)
        for boot in (0, 1):
            with self.subTest(boot=boot):
                pair = self.frames()
                del pair[boot]["totals"]
                self.reject(*pair)
                pair = self.frames()
                pair[boot]["extra"] = None
                self.reject(*pair)

    def test_swapped_records(self):
        first, resumed = self.frames()
        first["stop"], resumed["denied"] = resumed["denied"], first["stop"]
        self.reject(first, resumed)
        first, resumed = self.frames()
        resumed["initial"], resumed["totals"] = resumed["totals"], resumed["initial"]
        self.reject(first, resumed)


if __name__ == "__main__":
    unittest.main()
