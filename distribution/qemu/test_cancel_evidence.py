"""Synthetic cancellation replies across boots / 跨重启取消计划的模拟回执。"""

import hashlib
import json
import unittest


def cancel_pair():
    """Return two fresh replies with independently mutable reports and snapshots."""
    mode = "LOCAL_SIMULATION_ONLY"
    plan_id = "plan:cancel"
    header = dict(mode=mode, format="paos-local-plan-1", plan_id=plan_id)

    def step(name):
        return dict(invocation_id="inv:" + name, grant_id="grant:" + name)

    def snapshot(canceled):
        return dict(
            header, source="active", step_count=2, steps=[step("one"), step("two")],
            not_before_utc=1, confirmed_steps=1, canceled=canceled,
            next_step=None if canceled else 2,
            definition_sha256="7f6fec09c38149097ea3ae372344fd275c86633d3b3f58328f93c78d83289fae",
        )

    def acknowledgment():
        return dict(mode=mode, plan_id=plan_id, status="canceled")

    def totals(grants, audit):
        return dict(mode=mode, grants=grants, revoked_grants=0, consumed_calls=1,
                    completed_invocations=1, runs=1, audit_records=audit)

    receipt = dict(invocation_id="inv:one", run_id="run:inv:one", replayed=False,
                   result=dict(simulated=True, temperature=25.3, unit="celsius"))
    first = dict(
        stop=dict(header, status="stopped", completed=[receipt],
                  failed=dict(step("two"), step=2, code="PERMISSION_DENIED")),
        partial=snapshot(False), cancel=acknowledgment(), twice=acknowledgment(),
        frozen=snapshot(True), totals=totals(1, 6),
    )
    resumed = dict(
        before=snapshot(True), initial=totals(1, 6),
        run=dict(mode=mode, status="succeeded", evaluated_at_utc=1800000000,
                 next_cursor=None, plans=[]),
        denied=dict(header, status="stopped", completed=[],
                    failed=dict(step("one"), step=1, code="CONFLICT")),
        after=snapshot(True), totals=totals(2, 7),
    )
    return first, resumed


class CancelEvidenceTest(unittest.TestCase):
    def test_independent_containers(self):
        seen = set()

        def visit(value):
            if isinstance(value, (dict, list)):
                self.assertNotIn(id(value), seen)
                seen.add(id(value))
                for child in value.values() if isinstance(value, dict) else value:
                    visit(child)

        pairs = [cancel_pair(), cancel_pair()]
        self.assertEqual(*pairs)
        for first, resumed in pairs:
            visit(first)
            visit(resumed)

    def test_retained_progress_and_definition(self):
        first, resumed = cancel_pair()
        self.assertEqual(first["cancel"], first["twice"])
        self.assertEqual(first["totals"], resumed["initial"])
        self.assertEqual(resumed["totals"], dict(first["totals"], grants=2, audit_records=7))
        partial = first["partial"]
        definition = {key: partial[key] for key in ("not_before_utc", "steps")}
        data = json.dumps(definition, sort_keys=True, separators=(",", ":"))
        self.assertEqual(hashlib.sha256(data.encode()).hexdigest(), partial["definition_sha256"])
        for frozen in (first["frozen"], resumed["before"], resumed["after"]):
            self.assertEqual(frozen, dict(partial, canceled=True, next_step=None))

    def test_accept_cancel_pair(self):
        from cancel_evidence import check_cancel

        check_cancel(*cancel_pair())
        for timestamp in (1, 4102444799):
            with self.subTest(timestamp=timestamp):
                first, resumed = cancel_pair()
                resumed["run"]["evaluated_at_utc"] = timestamp
                check_cancel(first, resumed)

    def test_reject_second_call(self):
        from cancel_evidence import check_cancel

        first, resumed = cancel_pair()
        resumed["totals"]["consumed_calls"] = 2
        with self.assertRaises(RuntimeError):
            check_cancel(first, resumed)
