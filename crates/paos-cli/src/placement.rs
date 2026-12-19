//! Local planning only. Selection grants no authority.
//! 仅用于本地规划，选择结果不授予权限。

use serde::Serialize;
use serde_json::{json, Value};

#[derive(Serialize)]
struct Operation {
    name: &'static str,
    min_score: u8,
    requires_context: bool,
}

#[derive(Serialize)]
struct Tier {
    profile: &'static str,
    estimated_kib: u64,
    context_features: bool,
    priority: u8,
}

const OPERATIONS: [Operation; 2] = [
    Operation {
        name: "standard",
        min_score: 50,
        requires_context: false,
    },
    Operation {
        name: "precise",
        min_score: 66,
        requires_context: true,
    },
];

const COMPACT: Tier = Tier {
    profile: "compact",
    estimated_kib: 4096,
    context_features: false,
    priority: 1,
};
const CONTEXT: Tier = Tier {
    profile: "context",
    estimated_kib: 8192,
    context_features: true,
    priority: 2,
};

pub(crate) fn manifest() -> Value {
    json!({
        "service": "paos.local.intent",
        "version": "1.0.0",
        "capability": "intent.classify",
        "standard": "status-v1",
        "local_only": true,
        "charge": 0,
        "operations": OPERATIONS,
        "tiers": [COMPACT, CONTEXT],
        "order": ["priority_asc", "profile_asc"],
    })
}

// Both scores must come from the current status-v1 evaluation.
// 两项分数均须来自本次 status-v1 评价。
pub(crate) fn choose(
    operation: &str,
    budget_kib: u64,
    compact: u8,
    context: u8,
    allowed: bool,
    stop: bool,
) -> Result<&'static str, &'static str> {
    if stop {
        return Err("CANCELED");
    }
    if !allowed {
        return Err("DENIED");
    }
    let requirement = OPERATIONS
        .iter()
        .find(|op| op.name == operation)
        .ok_or("INVALID")?;
    if compact > 100 || context > 100 {
        return Err("INVALID");
    }

    [(COMPACT, compact), (CONTEXT, context)]
        .into_iter()
        .filter(|(tier, score)| {
            *score >= requirement.min_score
                && tier.estimated_kib <= budget_kib
                && (!requirement.requires_context || tier.context_features)
        })
        .min_by_key(|(tier, _)| (tier.priority, tier.profile))
        .map(|(tier, _)| tier.profile)
        .ok_or("NO_MATCH")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn manifest_matches_admission_boundaries() {
        let data = manifest();
        assert_eq!(data["standard"], "status-v1");
        assert_eq!(data["local_only"], true);
        assert_eq!(data["charge"], 0);
        for i in 0..2 {
            let op = &data["operations"][i];
            let tier = &data["tiers"][i];
            let name = op["name"].as_str().unwrap();
            let budget = tier["estimated_kib"].as_u64().unwrap();
            let score = u8::try_from(op["min_score"].as_u64().unwrap()).unwrap();
            assert_eq!(
                choose(name, budget, score, score, true, false).unwrap(),
                tier["profile"]
            );
            assert_eq!(
                choose(name, budget - 1, score, score, true, false),
                Err("NO_MATCH")
            );
        }
    }

    #[test]
    fn filter_before_ranking() {
        let standard = |budget, a, b| choose("standard", budget, a, b, true, false);
        assert_eq!(standard(1024, 100, 100), Err("NO_MATCH"));
        assert_eq!(standard(4096, 50, 0), Ok("compact"));
        assert_eq!(standard(8192, 50, 100), Ok("compact"));
        assert_eq!(standard(8192, 50, 50), Ok("compact"));
        assert_eq!(standard(8191, 49, 100), Err("NO_MATCH"));
        assert_eq!(standard(8192, 49, 50), Ok("context"));
        assert_eq!(standard(u64::MAX, 49, 49), Err("NO_MATCH"));
        let precise = |b| choose("precise", 8192, 100, b, true, false);
        assert_eq!(precise(65), Err("NO_MATCH"));
        assert_eq!(precise(66), Ok("context"));
    }

    #[test]
    fn reject_invalid_evidence_and_respect_policy() {
        assert_eq!(choose("other", 8192, 100, 100, true, false), Err("INVALID"));
        assert_eq!(
            choose("precise", 8192, 101, 100, true, false),
            Err("INVALID")
        );
        assert_eq!(
            choose("standard", 4096, 100, 255, true, false),
            Err("INVALID")
        );
        assert_eq!(
            choose("standard", 8192, 100, 100, false, false),
            Err("DENIED")
        );
        assert_eq!(
            choose("standard", 8192, 100, 100, true, true),
            Err("CANCELED")
        );
    }
}
