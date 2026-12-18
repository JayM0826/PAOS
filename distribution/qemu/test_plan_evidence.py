"""Synthetic CLI records only / 仅使用合成的命令行记录。"""

import unittest

from plan_evidence import check_plan


def plan_pair():
    """Return independent JSON-shaped replies for both console sessions."""
    mode = "LOCAL_SIMULATION_ONLY"

    def header():
        return dict(format="paos-local-plan-1", mode=mode, plan_id="plan:console")

    def step(name):
        return dict(invocation_id="inv:" + name, grant_id="grant:" + name)

    def state(count):
        return dict(header(), source="active", step_count=2, confirmed_steps=count,
                    next_step=(1, 2, None)[count], canceled=False, not_before_utc=None,
                    steps=[step("first"), step("second")],
                    definition_sha256="8ecabd7c94e20abd53c9f9d27adcb870819b0839ba1377bbd7a5ad8acb486587")

    def receipt(name, replayed):
        return dict(invocation_id="inv:" + name, run_id="run:inv:" + name,
                    result=dict(simulated=True, temperature=25.3, unit="celsius"),
                    replayed=replayed)

    first = dict(
        before=state(0), after=state(1),
        result=dict(header(), completed=[receipt("first", False)], status="stopped",
                    failed=dict(step("second"), step=2, code="PERMISSION_DENIED")),
        totals=dict(mode=mode, grants=1, revoked_grants=0, consumed_calls=1,
                    completed_invocations=1, runs=1, audit_records=5),
    )
    resumed = dict(
        before=state(1), after=state(2),
        result=dict(header(), status="succeeded", failed=None,
                    completed=[receipt("first", True), receipt("second", False)]),
        totals=dict(mode=mode, grants=2, revoked_grants=0, consumed_calls=2,
                    completed_invocations=2, runs=2, audit_records=9),
    )
    return first, resumed


class PlanEvidenceTest(unittest.TestCase):
    def test_pair(self):
        check_plan(*plan_pair())
        with self.assertRaises(RuntimeError):
            check_plan(*reversed(plan_pair()))

    def test_mutations(self):
        for path, replacement in [
            ((0, "before", "confirmed_steps"), False),
            ((0, "after", "canceled"), 0),
            ((1, "before", "confirmed_steps"), 0),
            ((1, "after", "next_step"), 3),
            ((1, "before", "source"), "snapshot"),
            ((0, "result", "failed", "code"), "REVOKED"),
            ((0, "result", "failed", "grant_id"), "grant:first"),
            ((0, "result", "completed", 0, "replayed"), True),
            ((1, "result", "completed", 0, "replayed"), 1),
            ((1, "result", "completed", 0, "result", "temperature"), 25.4),
            ((1, "result", "completed", 1, "run_id"), "run:inv:first"),
            ((1, "result", "completed", 1, "replayed"), True),
            ((0, "totals", "consumed_calls"), True),
            ((1, "totals", "completed_invocations"), 2.0),
            ((1, "totals", "consumed_calls"), 3),
            ((1, "totals", "grants"), 3),
            ((1, "totals", "audit_records"), 10),
        ]:
            with self.subTest(path=path):
                pair = plan_pair()
                parent = pair
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = replacement
                with self.assertRaises(RuntimeError):
                    check_plan(*pair)

    def test_missing_extra_or_reordered(self):
        for mutate in (
            lambda a, b: a.pop("before"),
            lambda a, b: b["result"].pop("failed"),
            lambda a, b: b["after"].pop("not_before_utc"),
            lambda a, b: a["result"]["completed"].clear(),
            lambda a, b: b["result"]["completed"].reverse(),
            lambda a, b: b["before"]["steps"].reverse(),
            lambda a, b: a["totals"].update(extra=1),
        ):
            pair = plan_pair()
            mutate(*pair)
            with self.assertRaises(RuntimeError):
                check_plan(*pair)

    def test_consistent_forgery(self):
        for key, value in (("plan_id", "plan:other"), ("definition_sha256", "0" * 64)):
            pair = plan_pair()
            for reply in pair:
                for record in reply.values():
                    if key in record:
                        record[key] = value
            with self.assertRaises(RuntimeError):
                check_plan(*pair)


if __name__ == "__main__":
    unittest.main()
