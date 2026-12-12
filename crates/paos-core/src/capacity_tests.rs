use super::*;
use std::path::{Path, PathBuf};
use std::process::{Child, Command};
use std::thread;
use std::time::Instant;

struct StorageTestDir(PathBuf);

impl StorageTestDir {
    fn new() -> Self {
        let timestamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
        let path = std::env::temp_dir().join(format!(
            "paos-storage-{}-{}",
            std::process::id(),
            timestamp.as_nanos()
        ));
        std::fs::create_dir(&path).unwrap();
        Self(path)
    }
}

impl Drop for StorageTestDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn sqlite_capacity_failure_preserves_committed_receipts_and_allows_retry() {
    let dir = StorageTestDir::new();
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
        Err(Code::ResourceExhausted)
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

// Reap the test writer even if an observation fails before the planned kill.
struct TestWriter(Child);

impl Drop for TestWriter {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

fn install_spill_fixture(core: &Core) {
    core.conn
        .execute_batch(
            "CREATE TABLE test_spill(payload BLOB);
             CREATE TRIGGER test_spill_audit BEFORE INSERT ON audit
             WHEN NEW.request_id='req:cut' AND NEW.action='invocation.complete'
             BEGIN INSERT INTO test_spill VALUES (zeroblob(1048576)); END;",
        )
        .unwrap();
}

fn verify_and_remove_spill_fixture(core: &Core) {
    let spill_rows: u32 = core
        .conn
        .query_row("SELECT count(*) FROM test_spill", [], |row| row.get(0))
        .unwrap();
    assert_eq!(spill_rows, 0);
    core.conn
        .execute_batch("DROP TRIGGER test_spill_audit; DROP TABLE test_spill;")
        .unwrap();
}

fn wait_at_commit(path: &Path, now: i64) -> ! {
    let mut core = Core::open_existing(path).unwrap();
    core.conn
        .execute_batch(
            "PRAGMA cache_size=8; PRAGMA cache_spill=ON; PRAGMA wal_checkpoint(TRUNCATE);",
        )
        .unwrap();
    let ready = path.with_extension("commit-ready");
    core.conn
        .commit_hook(Some(move || {
            if std::fs::File::create(&ready).is_ok() {
                // The parent kills the process here, before SQLite finishes
                // committing, with no Rust or SQLite cleanup in the child.
                thread::sleep(Duration::from_secs(130));
            }
            true
        }))
        .unwrap();
    let request = Request::demo("req:cut", "grant:cut");
    let result = core.invoke_local(&request, "run:cut", DEMO_INSTANCE, "key:cut", now);
    panic!("writer returned before the parent stopped it: {result:?}");
}

#[test]
#[ignore = "needs the disposable invocation and QEMU power-cut fixture"]
fn qemu_invocation_commit() {
    let path = std::env::var_os("PAOS_QEMU_INVOCATION_DB").expect("missing fixture database");
    let path = Path::new(&path);
    match std::env::var("PAOS_QEMU_INVOCATION_MODE").as_deref() {
        Ok("hold-commit") => {
            install_spill_fixture(&Core::open_existing(path).unwrap());
            let seconds = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs();
            wait_at_commit(path, i64::try_from(seconds).unwrap());
        }
        Ok("verify-rollback") => {
            verify_and_remove_spill_fixture(&Core::open_existing(path).unwrap());
            println!("\nPAOS_INVOCATION_SPILL_ROLLED_BACK");
        }
        _ => panic!("invalid QEMU invocation probe mode"),
    }
}

#[test]
fn killed_writer_discards_uncommitted_wal_frames() {
    const WRITER_DB: &str = "PAOS_STORAGE_TEST_WRITER_DB";
    if let Some(path) = std::env::var_os(WRITER_DB) {
        wait_at_commit(Path::new(&path), 102);
    }

    let dir = StorageTestDir::new();
    let path = dir.0.join("pilot.db");
    let mut core = Core::open(&path).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant("grant:cut", 100, 30, 2).unwrap();
    core.prepare_local_run("run:first").unwrap();
    core.prepare_local_run("run:cut").unwrap();
    let first = Request::demo("req:first", "grant:cut");
    let mut original = core
        .invoke_local(&first, "run:first", DEMO_INSTANCE, "key:first", 101)
        .unwrap();
    let baseline = core.status().unwrap();
    let audit = Core::read_audit_page(&path, 0, 10).unwrap();
    let queued = Core::read_run_status(&path, "run:cut").unwrap();
    assert_eq!(queued["run_status"], "queued");

    // Force the transaction to spill frames to the WAL while it adds the
    // completion record, so this exercises recovery from a dirty WAL.
    install_spill_fixture(&core);
    drop(core);

    let mut writer = TestWriter(
        Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "capacity_tests::killed_writer_discards_uncommitted_wal_frames",
            ])
            .env(WRITER_DB, &path)
            .spawn()
            .unwrap(),
    );
    let deadline = Instant::now() + Duration::from_secs(10);
    while !path.with_extension("commit-ready").exists() {
        assert!(
            writer.0.try_wait().unwrap().is_none(),
            "writer exited before commit"
        );
        assert!(
            Instant::now() < deadline,
            "writer did not reach the commit hook"
        );
        thread::sleep(Duration::from_millis(10));
    }
    // A WAL header is 32 bytes. The child starts with a truncated WAL.
    let wal_bytes = std::fs::metadata(dir.0.join("pilot.db-wal")).unwrap().len();
    assert!(
        wal_bytes > 32,
        "the test did not write uncommitted WAL frames"
    );
    writer.0.kill().unwrap();
    let exit_status = writer.0.wait().unwrap();
    assert!(!exit_status.success());
    #[cfg(unix)]
    {
        use std::os::unix::process::ExitStatusExt;
        assert_eq!(exit_status.signal(), Some(9)); // SIGKILL
    }

    assert_eq!(Core::read_status(&path).unwrap(), baseline);
    assert_eq!(Core::read_audit_page(&path, 0, 10).unwrap(), audit);
    assert_eq!(Core::read_run_status(&path, "run:cut").unwrap(), queued);
    let mut core = Core::open_existing(&path).unwrap();
    verify_and_remove_spill_fixture(&core);

    original.replayed = true;
    assert_eq!(
        core.invoke_local(&first, "run:first", DEMO_INSTANCE, "key:first", 103)
            .unwrap(),
        original
    );
    let request = Request::demo("req:cut", "grant:cut");
    let mut receipt = core
        .invoke_local(&request, "run:cut", DEMO_INSTANCE, "key:cut", 104)
        .unwrap();
    assert!(!receipt.replayed);
    receipt.replayed = true;
    assert_eq!(
        core.invoke_local(&request, "run:cut", DEMO_INSTANCE, "key:cut", 105)
            .unwrap(),
        receipt
    );
    assert_eq!(core.status().unwrap()["completed_invocations"], 2);
    assert_eq!(core.status().unwrap()["consumed_calls"], 2);
}
