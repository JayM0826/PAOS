use super::*;
use std::path::PathBuf;

struct CapacityTestDir(PathBuf);

impl CapacityTestDir {
    fn new() -> Self {
        let timestamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
        let path = std::env::temp_dir().join(format!(
            "paos-capacity-{}-{}",
            std::process::id(),
            timestamp.as_nanos()
        ));
        std::fs::create_dir(&path).unwrap();
        Self(path)
    }
}

impl Drop for CapacityTestDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn sqlite_capacity_failure_preserves_committed_receipts_and_allows_retry() {
    let dir = CapacityTestDir::new();
    let path = dir.0.join("pilot.db");
    let mut core = Core::open(&path).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant("grant:capacity", 100, 30, 2).unwrap();
    core.prepare_local_run("run:first").unwrap();
    core.prepare_local_run("run:capacity").unwrap();
    let first = Request::demo("req:first", "grant:capacity");
    let original = core
        .invoke_local(&first, "run:first", DEMO_INSTANCE, "key:first", 101)
        .unwrap();
    let baseline = core.status().unwrap();
    let original_audit = Core::read_audit_page(&path, 0, 10).unwrap();

    // SQLite's connection-local page cap injects a real SQLITE_FULL
    // without consuming the host filesystem's free space.
    core.conn
        .execute_batch(
            "CREATE TABLE test_growth(payload BLOB);
             CREATE TRIGGER test_full_audit BEFORE INSERT ON audit
             WHEN NEW.request_id='req:capacity' AND NEW.action='invocation.complete'
             BEGIN INSERT INTO test_growth VALUES (zeroblob(1048576)); END;",
        )
        .unwrap();
    let pages: u32 = core
        .conn
        .pragma_query_value(None, "page_count", |row| row.get(0))
        .unwrap();
    let cap: u32 = core
        .conn
        .pragma_update_and_check(None, "max_page_count", pages, |row| row.get(0))
        .unwrap();
    assert_eq!(cap, pages);
    assert!(matches!(
        core.conn
            .execute("INSERT INTO test_growth VALUES (zeroblob(1048576))", []),
        Err(rusqlite::Error::SqliteFailure(err, _)) if err.code == ErrorCode::DiskFull
    ));

    let interrupted = Request::demo("req:capacity", "grant:capacity");
    assert_eq!(
        core.invoke_local(
            &interrupted,
            "run:capacity",
            DEMO_INSTANCE,
            "key:capacity",
            102
        ),
        Err(Code::Internal)
    );
    drop(core);

    assert_eq!(Core::read_status(&path).unwrap(), baseline);
    assert_eq!(Core::read_audit_page(&path, 0, 10).unwrap(), original_audit);
    let mut core = Core::open(&path).unwrap();
    let run: (String, bool) = core
        .conn
        .query_row(
            "SELECT status, EXISTS(SELECT 1 FROM local_invocation_bindings
             WHERE idempotency_key='key:capacity') FROM runs WHERE id='run:capacity'",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .unwrap();
    assert_eq!(run, ("queued".into(), false));
    core.conn
        .execute_batch("DROP TRIGGER test_full_audit; DROP TABLE test_growth;")
        .unwrap();
    let mut expected_replay = original;
    expected_replay.replayed = true;
    assert_eq!(
        core.invoke_local(&first, "run:first", DEMO_INSTANCE, "key:first", 103)
            .unwrap(),
        expected_replay
    );
    let retry = core
        .invoke_local(
            &interrupted,
            "run:capacity",
            DEMO_INSTANCE,
            "key:capacity",
            104,
        )
        .unwrap();
    assert!(!retry.replayed);
    assert_eq!(core.status().unwrap()["completed_invocations"], 2);
    assert_eq!(core.status().unwrap()["consumed_calls"], 2);
}
