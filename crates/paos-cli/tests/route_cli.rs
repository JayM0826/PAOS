//! Host CLI regression only. 本地主机回归测试，不授予权限或认证评级。
use serde_json::{json, Value};
use std::io::Write;
use std::process::{Command, Output, Stdio};

fn run(command: &str, frame: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_paos"))
        .arg(command)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    child
        .stdin
        .take()
        .unwrap()
        .write_all(frame.as_bytes())
        .unwrap();
    child.wait_with_output().unwrap()
}

fn hex(text: &str) -> String {
    use std::fmt::Write;
    let mut frame = String::new();
    for byte in text.bytes() {
        write!(frame, "{byte:02x}").unwrap();
    }
    frame
}

fn reply(command: &str, prompt: &str) -> Value {
    let output = run(command, &hex(prompt));
    assert!(output.status.success(), "{command}");
    assert!(output.stderr.is_empty());
    let value: Value = serde_json::from_slice(&output.stdout).unwrap();
    // Reject extra output, including duplicate JSON keys hiding prompt data.
    assert_eq!(output.stdout, format!("{value}\n").as_bytes());
    value
}

#[test]
fn manifest_declares_local_requirements_and_ranking() {
    assert_eq!(
        reply("intent-manifest", ""),
        json!({
            "service":"paos.local.intent", "version":"1.0.0",
            "capability":"intent.classify", "standard":"status-v1",
            "local_only":true, "charge":0,
            "operations":[
                {"name":"standard","min_score":50,"requires_context":false},
                {"name":"precise","min_score":66,"requires_context":true}
            ],
            "tiers":[
                {"profile":"compact","estimated_kib":4096,"context_features":false,"priority":1},
                {"profile":"context","estimated_kib":8192,"context_features":true,"priority":2}
            ],
            "order":["priority_asc","profile_asc"]
        })
    );
}

fn no_match(operation: &str, budget: u64) -> Value {
    json!({
        "mode":"LOCAL_ROUTE", "operation":operation, "budget_kib":budget,
        "reason":"NO_MATCH", "dispatches":0, "charge":0
    })
}

#[test]
fn measured_scores_determine_selection_independently_of_prompt() {
    let mut ratings = None;
    // A valid 96-byte prompt without model features still requires dispatch.
    // 无模型特征的合法 96 字节输入仍需派发。
    for (prompt, label) in [
        ("show memory usage", "system"),
        ("查看任务进度", "task"),
        (&"。".repeat(32), "unknown"),
    ] {
        let standard = reply("route-standard", prompt);
        let compact = standard["compact_score"].as_u64().unwrap();
        let context = standard["context_score"].as_u64().unwrap();
        assert!(compact <= 100 && context <= 100);
        // status-v1 reports whole percentages from six probes.
        for score in [compact, context] {
            assert!((0_u64..=6).any(|hits| hits * 100 / 6 == score));
        }
        assert_eq!(
            *ratings.get_or_insert((compact, context)),
            (compact, context)
        );

        let preferred = if compact >= 50 {
            ("compact", 4096)
        } else {
            assert!(context >= 50, "standard probe needs an eligible tier");
            ("context", 8192)
        };
        let precise = reply("route-precise", prompt);
        for (operation, actual, (profile, estimate)) in [
            ("standard", standard, preferred),
            ("precise", precise, ("context", 8192)),
        ] {
            if operation == "precise" && context < 66 {
                assert_eq!(actual, no_match(operation, 8192));
                continue;
            }
            let elapsed = actual["result"]["elapsed_us"].as_u64().unwrap();
            assert!(elapsed < 2_000_000);
            assert_eq!(
                actual,
                json!({
                    "mode":"LOCAL_ROUTE", "operation":operation, "standard":"status-v1",
                    "compact_score":compact, "context_score":context, "budget_kib":8192,
                    "selected":profile, "reason":"ELIGIBLE", "dispatches":1, "charge":0,
                    "result":{
                        "mode":"LOCAL_INTENT", "profile":profile, "label":label,
                        "elapsed_us":elapsed, "budget_kib":8192, "estimated_kib":estimate
                    }
                })
            );
        }
    }
}

#[test]
fn insufficient_budget_reports_zero_dispatches_without_diagnostic_result() {
    for prompt in ["show memory usage", &"测".repeat(32), &"。".repeat(32)] {
        assert_eq!(reply("route-limited", prompt), no_match("standard", 1024));
    }
}

#[test]
fn invalid_frames_fail_before_routing_without_echo() {
    let prefix = hex("probe-data");
    for frame in [
        String::new(),
        hex("   "),
        format!("{prefix}6"),
        format!("{prefix}zz"),
        format!("{prefix}6A"),
        format!("{prefix}ff"),
        format!("{prefix}\n"),
        format!("{prefix}00"),
        format!("{prefix}c285"),
        hex(&format!("{}x", "测".repeat(32))),
    ] {
        for command in ["route-standard", "route-precise", "route-limited"] {
            let output = run(command, &frame);
            assert_eq!(output.status.code(), Some(1));
            assert!(output.stdout.is_empty());
            let error = json!({"error":"INVALID_ARGUMENT","mode":"LOCAL_SIMULATION_ONLY"});
            assert_eq!(output.stderr, format!("{error}\n").as_bytes());
        }
    }
}
