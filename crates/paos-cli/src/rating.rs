//! status-v1 measures local accuracy only. Results are untrusted, confer no
//! authority and lack WP-033 certification or independent verification.
//! status-v1 仅测量本地准确率。结果未经独立验证或 WP-033 认证，不可信且不授予权限。
use crate::{corpus::TRAIN, model::predict};

// Batch 19 holdouts, one per language and class. Version any changes.
const STATUS_V1: [(&str, &str); 6] = [
    ("show memory usage", "system"),
    ("list registered services", "service"),
    ("show running tasks", "task"),
    ("显示内存用量", "system"),
    ("查看服务列表", "service"),
    ("查看任务进度", "task"),
];

/// Fresh whole percent, rounded down. Abstentions count as misses.
pub(crate) fn score(profile: &str, stop: &dyn Fn() -> bool) -> Result<u8, &'static str> {
    let mut correct = 0usize;
    for (text, expected) in STATUS_V1 {
        let label = predict(text, profile, TRAIN, stop)?;
        correct += usize::from(label == expected);
    }
    Ok((100 * correct / STATUS_V1.len()) as u8)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{cell::Cell, collections::HashSet};

    #[test]
    fn balanced_disjoint_holdouts() {
        let mut seen = HashSet::new();
        for &(text, _) in TRAIN.iter().chain(&STATUS_V1) {
            assert!(seen.insert(text.trim().to_ascii_lowercase()));
        }
        let mut coverage = HashSet::new();
        for (text, label) in STATUS_V1 {
            assert!(matches!(label, "system" | "service" | "task"));
            assert!(text.is_ascii() || text.chars().all(|c| ('一'..='鿿').contains(&c)));
            assert!(coverage.insert((text.is_ascii(), label)));
        }
    }

    #[test]
    fn measured_scores() {
        for profile in ["compact", "context"] {
            let percent = score(profile, &|| false).unwrap();
            println!(
                "status-v1 {profile} n={} accuracy={percent}%",
                STATUS_V1.len()
            );
            assert_eq!(percent, 100);
        }
    }

    #[test]
    fn rejects_unsupported_and_canceled_evaluations() {
        assert_eq!(score("other", &|| false), Err("UNAVAILABLE"));
        assert_eq!(score("compact", &|| true), Err("CANCELED"));
        let polls = Cell::new(0);
        let stop = || {
            polls.set(polls.get() + 1);
            polls.get() == TRAIN.len() + 2
        };
        assert_eq!(score("context", &stop), Err("CANCELED"));
    }
}
