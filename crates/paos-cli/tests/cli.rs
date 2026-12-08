use serde_json::Value;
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
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(&db)
            .args(args)
            .output()
            .unwrap()
    };
    assert!(!run(&["status"]).status.success());
    assert!(run(&["init"]).status.success());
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
}
