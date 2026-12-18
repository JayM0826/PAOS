"""Fixed two-boot snapshot evidence / 固定两次启动的快照证据。"""

from plan_evidence import _expect, check_plan


def _comparison(baseline, candidate, forward):
    # Both boots share one task and plan definition. Plan invocations have
    # no local replay bindings. Only the later snapshot has the second run.
    return dict(
        format="pilot-snapshot-2",
        baseline_audit_watermark=baseline["audit_records"],
        candidate_audit_watermark=candidate["audit_records"],
        continuous=forward,
        checks=dict(
            audit_prefix=forward,
            domain_epochs_and_terms=True,
            grant_quota_and_revocation=forward,
            task_ownership=True,
            run_lifecycle=forward,
            completed_receipts=forward,
            replay_bindings=True,
            local_plans=True,
            event_stream_heads=forward,
            lifecycle_events=forward,
            lifecycle_history_coverage=True,
        ),
    )


def check_snapshots(first, resumed, first_plan, resumed_plan):
    """Validate both comparisons and unchanged active counters on each boot."""
    check_plan(first_plan, resumed_plan)
    early = first_plan["totals"]
    late = resumed_plan["totals"]
    partial = dict(first_plan["after"], source="snapshot")
    _expect(first, dict(before=early, after=early, partial=partial), "first.snap")
    _expect(resumed, dict(
        before=late, after=late, partial=partial,
        complete=dict(resumed_plan["after"], source="snapshot"),
        forward=_comparison(early, late, True),
        reverse=_comparison(late, early, False),
    ), "resumed.snap")
