"""Synthetic two-boot scheduling replies / 两次启动的调度模拟回执。"""

import hashlib
import json
import unittest


def due_pair():
    """Return fresh first-boot and resume replies with no shared containers."""
    mode = "LOCAL_SIMULATION_ONLY"

    def header(name):
        return dict(format="paos-local-plan-1", mode=mode, plan_id="plan:" + name)

    def step(name):
        return dict(invocation_id="inv:" + name, grant_id="grant:" + name)

    def snapshot(done):
        return dict(
            due=dict(
                header("due"), source="active", step_count=1, steps=[step("due")],
                confirmed_steps=done, next_step=None if done else 1, canceled=False,
                not_before_utc=1,
                definition_sha256="a484cf315212054cc3554b3d4e53aa686835aec0c3de2fa9705e03bed0dc0e91",
            ),
            future=dict(
                header("future"), source="active", step_count=1, steps=[step("future")],
                confirmed_steps=0, next_step=1, canceled=False, not_before_utc=4102444800,
                definition_sha256="3be8b277b428e6f40fe72d98f8c02ed9d9edb8168e2a97170ad036abc2583dd6",
            ),
            totals=dict(mode=mode, grants=2, revoked_grants=0, consumed_calls=done,
                        completed_invocations=done, runs=done, audit_records=6 if done else 4),
        )

    def batch(plans):
        return dict(mode=mode, status="succeeded", evaluated_at_utc=1800000000,
                    next_cursor=None, plans=plans)

    receipt = dict(invocation_id="inv:due", run_id="run:inv:due", replayed=False,
                   result=dict(simulated=True, temperature=25.3, unit="celsius"))
    success = dict(header("due"), status="succeeded", completed=[receipt], failed=None)
    resumed = dict(
        before=snapshot(0), run=batch([success]), retry=batch([]),
        denied=dict(header("future"), status="stopped", completed=[],
                    failed=dict(step("future"), step=1, code="UNAVAILABLE")),
        after=snapshot(1),
    )
    return snapshot(0), resumed


class DueEvidenceTest(unittest.TestCase):
    def test_independent_containers(self):
        seen = set()

        def visit(value):
            if isinstance(value, (dict, list)):
                self.assertNotIn(id(value), seen)
                seen.add(id(value))
                for child in value.values() if isinstance(value, dict) else value:
                    visit(child)

        pairs = [due_pair(), due_pair()]
        for first, resumed in pairs:
            self.assertEqual(first, resumed["before"])
            self.assertEqual(first["future"], resumed["after"]["future"])
            visit(first)
            visit(resumed)

    def test_scheduled_definitions(self):
        first, resumed = due_pair()
        for snapshot in (first, resumed["before"], resumed["after"]):
            for name in ("due", "future"):
                plan = snapshot[name]
                definition = {key: plan[key] for key in ("steps", "not_before_utc")}
                data = json.dumps(definition, sort_keys=True, separators=(",", ":"))
                self.assertEqual(hashlib.sha256(data.encode()).hexdigest(), plan["definition_sha256"])

    def test_accept_due_pair(self):
        from due_evidence import check_due

        check_due(*due_pair())
        for start, retry in ((1, 1), (4102444798, 4102444799)):
            with self.subTest(start=start, retry=retry):
                first, resumed = due_pair()
                resumed["run"]["evaluated_at_utc"] = start
                resumed["retry"]["evaluated_at_utc"] = retry
                check_due(first, resumed)

    def test_reject_nonempty_retry(self):
        from due_evidence import check_due

        first, resumed = due_pair()
        resumed["retry"]["plans"] = due_pair()[1]["run"]["plans"]
        with self.assertRaises(RuntimeError):
            check_due(first, resumed)
