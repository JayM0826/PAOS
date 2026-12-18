"""Fixed local two-boot plan evidence / 本地固定计划的两次启动证据。"""

import hashlib
import json

from verify import require


def _expect(actual, expected, path):
    # JSON booleans must never stand in for counters (or vice versa).
    require(type(actual) is type(expected), f"{path}: wrong type")
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), f"{path}: unexpected fields")
        for key, value in expected.items():
            _expect(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        require(len(actual) == len(expected), f"{path}: wrong length")
        for index, value in enumerate(expected):
            _expect(actual[index], value, f"{path}[{index}]")
    else:
        require(actual == expected, f"{path}: unexpected value")


def check_plan(first, resumed):
    """Require denial at step two and exactly one new charge on resume."""
    mode = "LOCAL_SIMULATION_ONLY"
    identity = dict(mode=mode, format="paos-local-plan-1", plan_id="plan:console")
    steps = [
        dict(invocation_id="inv:first", grant_id="grant:first"),
        dict(invocation_id="inv:second", grant_id="grant:second"),
    ]
    # plans.rs hashes compact LocalPlanStep structs in declaration order.
    definition = json.dumps(steps, separators=(",", ":")).encode()
    active = dict(**identity, source="active", steps=steps, step_count=2,
                  definition_sha256=hashlib.sha256(definition).hexdigest(),
                  canceled=False, not_before_utc=None)
    partial = dict(active, confirmed_steps=1, next_step=2)
    reading = dict(temperature=25.3, unit="celsius", simulated=True)
    saved = dict(invocation_id="inv:first", run_id="run:inv:first",
                 result=reading, replayed=False)
    new = dict(invocation_id="inv:second", run_id="run:inv:second",
               result=reading, replayed=False)
    denied = dict(steps[1], step=2, code="PERMISSION_DENIED")

    def totals(calls, audit):
        return dict(mode=mode, grants=calls, revoked_grants=0, runs=calls,
                    completed_invocations=calls, consumed_calls=calls, audit_records=audit)

    # Grant, bind, authorize, complete, deny. Then grant, replay, authorize, complete.
    _expect(first, dict(
        before=dict(active, confirmed_steps=0, next_step=1),
        result=dict(identity, status="stopped", completed=[saved], failed=denied),
        after=partial,
        totals=totals(1, 5),
    ), "first.plan")
    _expect(resumed, dict(
        before=partial,
        result=dict(identity, status="succeeded", failed=None,
                    completed=[dict(saved, replayed=True), new]),
        after=dict(active, confirmed_steps=2, next_step=None),
        totals=totals(2, 9),
    ), "resumed.plan")
