"""Synthetic snapshot reports / 合成快照报告。"""

import unittest
from copy import deepcopy

from snapshot_evidence import check_snapshots
from test_plan_evidence import plan_pair


def snapshot_pair(first_plan, resumed_plan):
    """Build independent snap replies without sharing nested plan records."""
    def frame(plan):
        return dict(before=deepcopy(plan["totals"]), after=deepcopy(plan["totals"]),
                    partial=dict(deepcopy(first_plan["after"]), source="snapshot"))

    first = frame(first_plan)
    resumed = frame(resumed_plan)
    resumed["complete"] = dict(deepcopy(resumed_plan["after"]), source="snapshot")
    checks = dict(audit_prefix=True, domain_epochs_and_terms=True,
                  grant_quota_and_revocation=True, task_ownership=True,
                  run_lifecycle=True, completed_receipts=True, replay_bindings=True,
                  local_plans=True, event_stream_heads=True, lifecycle_events=True,
                  lifecycle_history_coverage=True)
    resumed["forward"] = dict(
        format="pilot-snapshot-2", continuous=True, checks=checks,
        baseline_audit_watermark=5, candidate_audit_watermark=9,
    )
    resumed["reverse"] = dict(
        format="pilot-snapshot-2", continuous=False,
        baseline_audit_watermark=9, candidate_audit_watermark=5,
        checks=dict(checks, audit_prefix=False, grant_quota_and_revocation=False,
                    run_lifecycle=False, completed_receipts=False,
                    event_stream_heads=False, lifecycle_events=False),
    )
    return first, resumed


class SnapshotEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.plans = plan_pair()
        self.frames = snapshot_pair(*self.plans)

    def test_pair_and_order(self):
        check_snapshots(*self.frames, *self.plans)
        with self.assertRaises(RuntimeError):
            check_snapshots(*reversed(self.frames), *self.plans)
        for left, right in (("partial", "complete"), ("forward", "reverse")):
            first, resumed = deepcopy(self.frames)
            resumed[left], resumed[right] = resumed[right], resumed[left]
            with self.assertRaises(RuntimeError):
                check_snapshots(first, resumed, *self.plans)

    def test_missing_extra_and_changed_values(self):
        def mutations(record):
            if isinstance(record, dict):
                yield dict(record, unexpected=None)
                for key in record:
                    missing = record.copy()
                    del missing[key]
                    yield missing
                    for changed in mutations(record[key]):
                        yield {**record, key: changed}
            elif isinstance(record, list):
                yield record[::-1]
            elif isinstance(record, bool):
                yield int(record)
                yield not record
            elif isinstance(record, int):
                yield float(record)
                yield record + 1
            else:
                yield "changed"

        for boot, frame in enumerate(self.frames):
            for changed in mutations(frame):
                frames = list(self.frames)
                frames[boot] = changed
                with self.subTest(boot=boot, changed=changed):
                    with self.assertRaises(RuntimeError):
                        check_snapshots(*frames, *self.plans)

    def test_consistent_forgery(self):
        self.plans[0]["totals"]["audit_records"] = 6
        first, resumed = snapshot_pair(*self.plans)
        resumed["forward"]["baseline_audit_watermark"] = 6
        resumed["reverse"]["candidate_audit_watermark"] = 6
        with self.assertRaises(RuntimeError):
            check_snapshots(first, resumed, *self.plans)

    def test_independent_partial(self):
        first, resumed = self.frames
        resumed["partial"]["steps"][0]["grant_id"] = "grant:other"
        self.assertEqual(first["partial"]["steps"], self.plans[0]["after"]["steps"])
        self.assertEqual(first["partial"]["steps"][0]["grant_id"], "grant:first")
        with self.assertRaises(RuntimeError):
            check_snapshots(*self.frames, *self.plans)


if __name__ == "__main__":
    unittest.main()
