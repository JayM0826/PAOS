//! Local CPU routing across real modules. No external actions or billing.
//! 使用真实模块验证本地 CPU 路由，不执行外部操作或计费。

use crate::{placement, rating, route::dispatch};
use serde_json::json;
use std::cell::Cell;

const QUERY: &str = "show memory usage";

#[test]
fn measured_routes_match_the_declared_operation_and_intent() {
    let compact = rating::score("compact", &|| false).unwrap();
    let context = rating::score("context", &|| false).unwrap();
    assert_eq!((compact, context), (100, 100));
    let manifest = placement::manifest();
    assert_eq!(manifest["standard"], "status-v1");
    assert_eq!(manifest["local_only"], true);
    assert_eq!(manifest["charge"], 0);

    for (operation, text, selected, estimate, label) in [
        ("standard", QUERY, "compact", 4096, "system"),
        ("precise", "查看任务进度", "context", 8192, "task"),
    ] {
        let decision = dispatch(text, operation, 8192, true, &|| false).unwrap();
        let elapsed = decision["result"]["elapsed_us"].as_u64().unwrap();
        assert_eq!(
            decision,
            json!({
                "mode": "LOCAL_ROUTE", "operation": operation, "standard": "status-v1",
                "compact_score": compact, "context_score": context, "budget_kib": 8192,
                "selected": selected, "reason": "ELIGIBLE", "dispatches": 1, "charge": 0,
                "result": {
                    "mode": "LOCAL_INTENT", "profile": selected, "label": label,
                    "budget_kib": 8192, "estimated_kib": estimate, "elapsed_us": elapsed
                }
            })
        );
    }
}

#[test]
fn eligibility_precedes_preference_at_score_and_budget_limits() {
    for (operation, budget, compact, context, expected) in [
        ("standard", 4096, 50, 100, Ok("compact")),
        ("standard", 8192, 49, 50, Ok("context")),
        ("standard", 8192, 50, 100, Ok("compact")),
        ("standard", 8192, 49, 49, Err("NO_MATCH")),
        ("precise", 8192, 100, 65, Err("NO_MATCH")),
        ("precise", 8192, 0, 66, Ok("context")),
        ("precise", 8191, 100, 100, Err("NO_MATCH")),
    ] {
        assert_eq!(
            placement::choose(operation, budget, compact, context, true, false),
            expected,
            "{operation} budget={budget} scores={compact}/{context}"
        );
    }
}

#[test]
fn smaller_budget_after_success_never_reuses_the_previous_route() {
    for (operation, budget) in [("standard", 1024), ("standard", 4095), ("precise", 8191)] {
        let previous = dispatch(QUERY, operation, 8192, true, &|| false).unwrap();
        assert_eq!(previous["dispatches"], 1);
        assert_eq!(
            dispatch(QUERY, operation, budget, true, &|| false),
            Ok(json!({
                "mode": "LOCAL_ROUTE", "operation": operation, "budget_kib": budget,
                "reason": "NO_MATCH", "dispatches": 0, "charge": 0
            }))
        );
    }
}

#[test]
fn prior_success_cannot_override_denial_invalid_input_or_cancellation() {
    let run = |text: &str, allowed, stop: &dyn Fn() -> bool| {
        dispatch(text, "standard", 8192, allowed, stop)
    };
    let initial = run(QUERY, true, &|| false).unwrap();
    assert_eq!(initial["selected"], "compact");
    assert_eq!(run(QUERY, false, &|| false), Err("DENIED"));
    assert_eq!(run("", true, &|| false), Err("INVALID"));
    assert_eq!(run(QUERY, true, &|| true), Err("CANCELED"));

    // Cancel after admission while the real evaluator is polling.
    // 准入后在实际评价期间取消。
    let admitted = Cell::new(false);
    assert_eq!(
        run(QUERY, true, &|| admitted.replace(true)),
        Err("CANCELED")
    );
    assert_eq!(run(QUERY, false, &|| false), Err("DENIED"));
}
