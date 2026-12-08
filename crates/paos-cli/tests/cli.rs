use serde_json::Value;
use std::path::Path;
use std::process::Command;

#[test]
fn cli_separate_process_smoke() {
    let dir = std::env::temp_dir().join(format!("paos-cli-smoke-{}", std::process::id()));
    std::fs::create_dir(&dir).unwrap();
    struct Cleanup(std::path::PathBuf);
    impl Drop for Cleanup {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }
    let _cleanup = Cleanup(dir.clone());
    let db = dir.join("pilot.db");
    let run_on = |path: &Path, args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(path)
            .args(args)
            .output()
            .unwrap()
    };
    let run = |args: &[&str]| run_on(&db, args);
    assert!(!run(&["status"]).status.success());
    let missing_audit_db = run(&["audit", "0", "1"]);
    assert!(!missing_audit_db.status.success());
    let error: Value = serde_json::from_slice(&missing_audit_db.stderr).unwrap();
    assert_eq!(error["error"], "NOT_FOUND");
    let missing_discover_db = run(&["discover"]);
    assert!(!missing_discover_db.status.success());
    let error: Value = serde_json::from_slice(&missing_discover_db.stderr).unwrap();
    assert_eq!(error["error"], "NOT_FOUND");
    assert!(!db.exists());
    let empty_db = dir.join("empty.db");
    std::fs::File::create(&empty_db).unwrap();
    let invalid = run_on(&empty_db, &["audit", "bad-cursor", "1"]);
    assert!(!invalid.status.success());
    let error: Value = serde_json::from_slice(&invalid.stderr).unwrap();
    assert_eq!(error["error"], "INVALID_ARGUMENT");
    let uninitialized = run_on(&empty_db, &["audit", "0", "1"]);
    assert!(!uninitialized.status.success());
    let error: Value = serde_json::from_slice(&uninitialized.stderr).unwrap();
    assert_eq!(error["error"], "VERSION_MISMATCH");
    let empty_discover_db = run_on(&empty_db, &["discover"]);
    assert!(!empty_discover_db.status.success());
    let error: Value = serde_json::from_slice(&empty_discover_db.stderr).unwrap();
    assert_eq!(error["error"], "VERSION_MISMATCH");
    let empty_status_db = run_on(&empty_db, &["status"]);
    assert!(!empty_status_db.status.success());
    let error: Value = serde_json::from_slice(&empty_status_db.stderr).unwrap();
    assert_eq!(error["error"], "VERSION_MISMATCH");
    assert_eq!(std::fs::metadata(&empty_db).unwrap().len(), 0);
    assert!(run(&["init"]).status.success());
    let discover = run(&["discover"]);
    assert!(discover.status.success());
    let discovered: Value = serde_json::from_slice(&discover.stdout).unwrap();
    assert_eq!(
        discovered,
        serde_json::json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "capabilities": [{
                "domain_id": "domain:demo",
                "capability_id": "cap:mock-temperature",
                "provider_id": "principal:mock-sensor",
                "version": "1.0.0"
            }]
        })
    );
    let status_after_discover = run(&["status"]);
    assert!(status_after_discover.status.success());
    let status: Value = serde_json::from_slice(&status_after_discover.stdout).unwrap();
    assert_eq!(status["grants"], 0);
    assert_eq!(status["audit_records"], 0);
    let no_grant = run(&["invoke", "grant:missing", "req:without-grant"]);
    assert!(!no_grant.status.success());
    let error: Value = serde_json::from_slice(&no_grant.stderr).unwrap();
    assert_eq!(error["error"], "PERMISSION_DENIED");
    assert!(run(&["grant", "grant:cli", "120", "1"]).status.success());
    let first = run(&["invoke", "grant:cli", "req:cli"]);
    assert!(
        first.status.success(),
        "{}",
        String::from_utf8_lossy(&first.stderr)
    );
    let val: Value = serde_json::from_slice(&first.stdout).unwrap();
    assert_eq!(val["replayed"].as_bool(), Some(false));
    let second = run(&["invoke", "grant:cli", "req:cli"]);
    assert!(second.status.success());
    let val: Value = serde_json::from_slice(&second.stdout).unwrap();
    assert_eq!(val["replayed"].as_bool(), Some(true));
    assert!(run(&["revoke", "grant:cli"]).status.success());
    let denied = run(&["invoke", "grant:cli", "req:cli"]);
    assert!(!denied.status.success());
    let val: Value = serde_json::from_slice(&denied.stderr).unwrap();
    assert_eq!(val["error"].as_str(), Some("REVOKED"));
    let stat = run(&["status"]);
    let val: Value = serde_json::from_slice(&stat.stdout).unwrap();
    assert_eq!(val["completed_invocations"].as_i64(), Some(1));

    let audit_page = |after_seq: &str, limit: &str| {
        let page = run(&["audit", after_seq, limit]);
        assert!(
            page.status.success(),
            "{}",
            String::from_utf8_lossy(&page.stderr)
        );
        let val: Value = serde_json::from_slice(&page.stdout).unwrap();
        assert_eq!(val["mode"], "LOCAL_SIMULATION_ONLY");
        val["events"].as_array().unwrap().clone()
    };
    let first_page = audit_page("0", "3");
    assert_eq!(first_page.len(), 3);
    assert_eq!(first_page[0]["action"], "invocation.deny");
    assert_eq!(first_page[0]["outcome"], "PERMISSION_DENIED");
    assert_eq!(first_page[1]["action"], "grant.issue");
    assert_eq!(first_page[1]["actor_id"], "principal:demo-operator");
    assert_eq!(first_page[1]["domain_id"], "domain:demo");
    assert_eq!(first_page[1]["request_id"], "grant:cli");
    assert_eq!(first_page[1]["outcome"], "ALLOW");
    assert!(first_page[1]["timestamp"].as_i64().unwrap() >= 0);
    assert_eq!(first_page[2]["action"], "invocation.authorize");
    let cursor = first_page[2]["seq"].as_i64().unwrap();
    assert!(first_page[1]["seq"].as_i64().unwrap() < cursor);

    let next_page = audit_page(&cursor.to_string(), "100");
    assert_eq!(next_page.len(), 4);
    assert!(next_page[0]["seq"].as_i64().unwrap() > cursor);
    assert_eq!(next_page[0]["action"], "invocation.complete");
    assert_eq!(next_page[1]["action"], "invocation.replay");
    assert_eq!(next_page[2]["action"], "grant.revoke");
    assert_eq!(next_page[3]["action"], "invocation.deny");
    assert_eq!(next_page[3]["outcome"], "REVOKED");
    let end = next_page[3]["seq"].as_i64().unwrap();
    assert!(audit_page(&end.to_string(), "2").is_empty());

    let assert_invalid_audit = |args: &[&str]| {
        let page = run(args);
        assert!(!page.status.success());
        let error: Value = serde_json::from_slice(&page.stderr).unwrap();
        assert_eq!(error["error"], "INVALID_ARGUMENT");
    };
    assert_invalid_audit(&["audit", "0"]);
    assert_invalid_audit(&["audit", "unknown", "1"]);
    assert_invalid_audit(&["audit", "-1", "1"]);
    assert_invalid_audit(&["audit", "0", "-1"]);
    assert_invalid_audit(&["audit", "0", "0"]);
    assert_invalid_audit(&["audit", "0", "101"]);
}
