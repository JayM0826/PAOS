//! Local regression evidence only. 本地回归测试不构成模型评级或授权。
use crate::{corpus::TRAIN, intent::infer, model::predict};

const PROFILES: [(&str, u64); 2] = [("compact", 4096), ("context", 8192)];
const EN: [(&str, &str); 3] = [
    ("show memory usage", "system"),
    ("list registered services", "service"),
    ("show running tasks", "task"),
];
const ZH: [(&str, &str); 3] = [
    ("查看任务进度", "task"),
    ("显示内存用量", "system"),
    ("查看服务列表", "service"),
];

#[test]
fn bilingual_holdout() {
    for (text, _) in EN.into_iter().chain(ZH) {
        assert!(!TRAIN
            .iter()
            .any(|(sample, _)| sample.trim().eq_ignore_ascii_case(text)));
    }
    for (profile, budget) in PROFILES {
        for (language, cases) in [("en", EN), ("zh", ZH)] {
            let mut matches = 0;
            let mut total_us = 0;
            for (text, expected) in cases {
                let label = predict(text, profile, TRAIN, &|| false).unwrap();
                assert_eq!(predict(text, profile, TRAIN, &|| false), Ok(label));
                let result = infer(text, profile, budget, &|| false).unwrap();
                assert_eq!(result["label"], label);
                assert_eq!(result["estimated_kib"], budget);
                total_us += result["elapsed_us"].as_u64().unwrap();
                matches += usize::from(label == expected);
            }
            println!(
                "{profile} {language} train={} matches={matches}/{} total_inference_us={total_us} estimated_kib={budget}",
                TRAIN.len(), cases.len()
            );
            assert_eq!(matches, cases.len(), "{profile} {language}");
        }
    }
}

#[test]
fn context_serial_probes() {
    for (text, expected) in [EN[0], ZH[0]] {
        let result = infer(text, "context", 8192, &|| false).unwrap();
        assert_eq!(result["label"], expected);
        assert_eq!(result["mode"], "LOCAL_INTENT");
    }
}

#[test]
fn refusal_and_abstention() {
    for (profile, budget) in PROFILES {
        let text = EN[0].0;
        assert_eq!(predict(text, profile, &[], &|| false), Err("UNAVAILABLE"));
        assert_eq!(infer(text, profile, budget, &|| true), Err("CANCELED"));
        assert_eq!(
            infer(text, profile, budget - 1, &|| panic!(
                "unexpected stop poll"
            )),
            Err("RESOURCE_LIMIT")
        );
        assert_eq!(predict("987654", profile, TRAIN, &|| false), Ok("unknown"));
        assert_eq!(
            infer("987654", profile, budget, &|| false).unwrap()["label"],
            "unknown"
        );
    }
}
