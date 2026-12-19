//! Local pilot only. Ratings and predictions confer no authority.
//! 仅用于本地试验，评分和预测均不授予权限。
use serde_json::{json, Value};

pub(crate) fn dispatch(
    text: &str,
    operation: &str,
    budget_kib: u64,
    allowed: bool,
    stop: &dyn Fn() -> bool,
) -> Result<Value, &'static str> {
    route(
        text,
        operation,
        budget_kib,
        allowed,
        stop,
        |profile| crate::rating::score(profile, stop),
        |profile| crate::intent::infer(text, profile, budget_kib, stop),
    )
}

fn route(
    text: &str,
    operation: &str,
    budget_kib: u64,
    allowed: bool,
    stop: &dyn Fn() -> bool,
    score: impl Fn(&str) -> Result<u8, &'static str>,
    infer: impl FnOnce(&str) -> Result<Value, &'static str>,
) -> Result<Value, &'static str> {
    if !allowed {
        return Err("DENIED");
    }
    if !matches!(operation, "standard" | "precise")
        || text.len() > 96
        || text.trim().is_empty()
        || text.chars().any(char::is_control)
    {
        return Err("INVALID");
    }
    if stop() {
        return Err("CANCELED");
    }
    let no_match = || {
        Ok(json!({
            "mode": "LOCAL_ROUTE", "operation": operation, "budget_kib": budget_kib,
            "reason": "NO_MATCH", "dispatches": 0, "charge": 0
        }))
    };
    if budget_kib < 4096 {
        return no_match();
    }

    let compact = score("compact")?;
    if stop() {
        return Err("CANCELED");
    }
    let context = score("context")?;
    // Policy inputs are immutable for this call. Poll live cancellation at both checks.
    // 本次调用的策略输入固定，两次检查均读取实时取消状态。
    let choose =
        || crate::placement::choose(operation, budget_kib, compact, context, allowed, stop());
    let selected = match choose() {
        Ok(profile) => profile,
        Err("NO_MATCH") => return no_match(),
        Err(error) => return Err(error),
    };
    if choose()? != selected {
        return Err("UNAVAILABLE");
    }
    let result = infer(selected)?;
    Ok(json!({
        "mode": "LOCAL_ROUTE", "operation": operation, "standard": "status-v1",
        "compact_score": compact, "context_score": context, "budget_kib": budget_kib,
        "selected": selected, "reason": "ELIGIBLE", "dispatches": 1, "charge": 0,
        "result": result
    }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::Cell;

    fn unexpected(_: &str) -> Result<Value, &'static str> {
        panic!("unexpected user inference")
    }

    #[test]
    fn reject_before_rating() {
        let check = |text: &str, op: &str, budget, allowed, canceled| {
            route(
                text,
                op,
                budget,
                allowed,
                &|| canceled,
                |_| panic!("unexpected rating"),
                unexpected,
            )
        };
        assert_eq!(
            check("query", "standard", 8192, false, false),
            Err("DENIED")
        );
        assert_eq!(
            check("query", "standard", 8192, true, true),
            Err("CANCELED")
        );
        assert_eq!(check("query", "other", 8192, true, false), Err("INVALID"));
        for text in [" ", "a\0", &"中".repeat(33)] {
            assert_eq!(check(text, "standard", 8192, true, false), Err("INVALID"));
        }
        assert_eq!(
            check("query", "standard", 1024, true, false),
            Ok(json!({
                "mode":"LOCAL_ROUTE", "operation":"standard", "budget_kib":1024,
                "reason":"NO_MATCH", "dispatches":0, "charge":0
            }))
        );
    }

    #[test]
    fn refusal_and_late_cancellation_never_infer() {
        let polls = Cell::new(0);
        let run = |score, cancel_at| {
            polls.set(0);
            route(
                "query",
                "precise",
                8192,
                true,
                &|| {
                    polls.set(polls.get() + 1);
                    polls.get() >= cancel_at
                },
                |_| score,
                unexpected,
            )
        };
        assert_eq!(
            run(Ok(65), 5),
            Ok(json!({
                "mode":"LOCAL_ROUTE", "operation":"precise", "budget_kib":8192,
                "reason":"NO_MATCH", "dispatches":0, "charge":0
            }))
        );
        assert_eq!(run(Err("UNAVAILABLE"), 5), Err("UNAVAILABLE"));
        for poll in 2..=4 {
            assert_eq!(run(Ok(100), poll), Err("CANCELED"));
        }
    }

    #[test]
    fn fresh_scores_and_budget_control_each_call() {
        let run = |budget, compact, expected| {
            route(
                "query",
                "standard",
                budget,
                true,
                &|| false,
                |profile| match profile {
                    "compact" => Ok(compact),
                    "context" => Ok(80),
                    _ => panic!("unknown profile"),
                },
                |profile| {
                    assert_eq!(Some(profile), expected);
                    Ok(json!({"profile": profile}))
                },
            )
        };
        assert_eq!(
            run(8192, 50, Some("compact")).unwrap()["selected"],
            "compact"
        );
        assert_eq!(
            run(8192, 49, Some("context")).unwrap()["selected"],
            "context"
        );
        assert_eq!(run(4096, 49, None).unwrap()["dispatches"], 0);
    }
}
