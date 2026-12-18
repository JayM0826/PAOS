"""Two-boot local cancellation evidence / 本地计划跨重启取消证据。"""

from plan_evidence import _expect
from verify import require


def check_cancel(first, resumed):
    """Require cancellation to survive reboot and the missing grant."""
    mode = "LOCAL_SIMULATION_ONLY"
    identity = dict(mode=mode, format="paos-local-plan-1", plan_id="plan:cancel")
    steps = [
        dict(invocation_id="inv:one", grant_id="grant:one"),
        dict(invocation_id="inv:two", grant_id="grant:two"),
    ]
    partial = dict(
        identity, source="active", steps=steps, step_count=2, not_before_utc=1,
        definition_sha256="7f6fec09c38149097ea3ae372344fd275c86633d3b3f58328f93c78d83289fae",
        confirmed_steps=1, next_step=2, canceled=False,
    )
    frozen = dict(partial, canceled=True, next_step=None)
    receipt = dict(invocation_id="inv:one", run_id="run:inv:one", replayed=False,
                   result=dict(temperature=25.3, unit="celsius", simulated=True))
    canceled = dict(mode=mode, plan_id="plan:cancel", status="canceled")
    totals = dict(mode=mode, grants=1, revoked_grants=0, runs=1,
                  completed_invocations=1, consumed_calls=1, audit_records=6)
    _expect(first, dict(
        stop=dict(identity, status="stopped", completed=[receipt],
                  failed=dict(steps[1], step=2, code="PERMISSION_DENIED")),
        partial=partial, cancel=canceled, twice=canceled, frozen=frozen, totals=totals,
    ), "first.cancel")

    require(type(resumed) is dict, "resumed.cancel: expected object")
    run = resumed.get("run")
    require(type(run) is dict, "resumed.cancel.run: expected object")
    timestamp = run.get("evaluated_at_utc")
    require(type(timestamp) is int and 1 <= timestamp < 4102444800,
            "resumed.cancel.run: invalid evaluation time")

    # Manual resume conflicts before replay. The saved confirmation still stands.
    _expect(resumed, dict(
        before=frozen, initial=totals,
        run=dict(mode=mode, status="succeeded", evaluated_at_utc=timestamp,
                 next_cursor=None, plans=[]),
        denied=dict(identity, status="stopped", completed=[],
                    failed=dict(steps[0], step=1, code="CONFLICT")),
        after=frozen, totals=dict(totals, grants=2, audit_records=7),
    ), "resumed.cancel")
