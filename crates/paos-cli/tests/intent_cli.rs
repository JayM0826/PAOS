use serde_json::{json, Value};
use std::io::Write;
use std::process::{Command, Output, Stdio};

fn run(frame: &str) -> Output {
    let mut child = Command::new(env!("CARGO_BIN_EXE_paos"))
        .arg("intent-hex")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    {
        let mut stdin = child.stdin.take().unwrap();
        stdin.write_all(frame.as_bytes()).unwrap();
    }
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

#[test]
fn held_out_prompts_return_only_local_intent_metadata() {
    for (prompt, label) in [("show memory usage", "system"), ("查看任务进度", "task")] {
        let output = run(&hex(prompt));
        assert!(output.status.success(), "expected {label}");
        assert!(output.stderr.is_empty());
        let reply: Value = serde_json::from_slice(&output.stdout).unwrap();
        let elapsed = reply["elapsed_us"].as_u64().unwrap();
        assert_eq!(
            reply,
            json!({
                "profile": "context",
                "label": label,
                "elapsed_us": elapsed,
                "budget_kib": 8192,
                "estimated_kib": 8192,
                "mode": "LOCAL_INTENT"
            })
        );
    }
}

#[test]
fn invalid_frames_fail_without_echoing_input() {
    let marker = "probe-data";
    let prefix = hex(marker);
    for (case, frame) in [
        ("empty", String::new()),
        ("blank", hex("   ")),
        ("odd length", format!("{prefix}6")),
        ("non-hex", format!("{prefix}zz")),
        ("uppercase", format!("{prefix}6A")),
        ("invalid UTF-8", format!("{prefix}ff")),
        ("trailing newline", format!("{prefix}\n")),
        ("NUL", format!("{prefix}0078")),
        ("control", format!("{prefix}c285")),
        (
            "97 bytes",
            hex(&format!("{marker}{}", "x".repeat(97 - marker.len()))),
        ),
    ] {
        let output = run(&frame);
        assert!(
            matches!(output.status.code(), Some(code) if code != 0),
            "{case}"
        );
        assert!(output.stdout.is_empty(), "{case}");
        let error = String::from_utf8_lossy(&output.stderr);
        assert!(
            !error.contains(marker) && !error.contains(&prefix),
            "{case}"
        );
        assert!(frame.is_empty() || !error.contains(&frame), "{case}");
    }
}
