"""Two-boot local dispatch evidence / 本地到期计划的两次启动证据。"""

from plan_evidence import _expect
from verify import require


_MODE = "LOCAL_SIMULATION_ONLY"
_FUTURE = 4102444800


def _batch(frame, plans, path):
    # Each scan samples its own clock. Only the eligibility window matters.
    require(type(frame) is dict, f"{path}: expected object")
    timestamp = frame.get("evaluated_at_utc")
    require(type(timestamp) is int and 1 <= timestamp < _FUTURE,
            f"{path}: invalid evaluation time")
    return dict(mode=_MODE, status="succeeded", evaluated_at_utc=timestamp,
                next_cursor=None, plans=plans)


def _totals(calls, audit):
    return dict(mode=_MODE, grants=2, revoked_grants=0, runs=calls,
                consumed_calls=calls, completed_invocations=calls, audit_records=audit)


def check_due(first, resumed):
    """Require one fresh due receipt, an empty retry and a blocked future step."""
    identity = dict(mode=_MODE, format="paos-local-plan-1")
    due = dict(identity, plan_id="plan:due")
    future = dict(identity, plan_id="plan:future")
    pending = dict(source="active", step_count=1, confirmed_steps=0,
                   next_step=1, canceled=False)
    future_step = dict(invocation_id="inv:future", grant_id="grant:future")
    due_status = dict(
        due, **pending, not_before_utc=1,
        steps=[dict(invocation_id="inv:due", grant_id="grant:due")],
        definition_sha256="a484cf315212054cc3554b3d4e53aa686835aec0c3de2fa9705e03bed0dc0e91",
    )
    future_status = dict(
        future, **pending, not_before_utc=_FUTURE, steps=[future_step],
        definition_sha256="3be8b277b428e6f40fe72d98f8c02ed9d9edb8168e2a97170ad036abc2583dd6",
    )
    staged = dict(due=due_status, future=future_status, totals=_totals(0, 4))
    _expect(first, staged, "first.due")

    receipt = dict(invocation_id="inv:due", run_id="run:inv:due", replayed=False,
                   result=dict(temperature=25.3, unit="celsius", simulated=True))
    success = dict(due, status="succeeded", completed=[receipt], failed=None)
    failure = dict(future_step, step=1, code="UNAVAILABLE")
    require(type(resumed) is dict, "resumed.due: expected object")
    _expect(resumed, dict(
        before=staged,
        run=_batch(resumed.get("run"), [success], "resumed.due.run"),
        retry=_batch(resumed.get("retry"), [], "resumed.due.retry"),
        denied=dict(future, status="stopped", completed=[], failed=failure),
        after=dict(staged, due=dict(due_status, confirmed_steps=1, next_step=None),
                   totals=_totals(1, 6)),
    ), "resumed.due")
