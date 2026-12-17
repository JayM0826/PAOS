use super::*;
use std::cell::Cell;
#[cfg(target_os = "linux")]
use std::io::{BufRead, Write};
#[cfg(target_os = "linux")]
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
#[cfg(target_os = "linux")]
use std::process::Stdio;
use std::process::{Child, Command};
use std::thread;
use std::time::{Duration, Instant};

thread_local! {
    static SQLITE_FULL_AUTOCOMMIT: Cell<Option<bool>> = const { Cell::new(None) };
}

pub(crate) fn record_sqlite_full_autocommit(is_autocommit: bool) {
    SQLITE_FULL_AUTOCOMMIT.with(|observed| observed.set(Some(is_autocommit)));
}

#[cfg(target_os = "linux")]
fn reset_sqlite_full_autocommit() {
    SQLITE_FULL_AUTOCOMMIT.with(|observed| observed.set(None));
}

#[cfg(target_os = "linux")]
fn take_sqlite_full_autocommit() -> Option<bool> {
    SQLITE_FULL_AUTOCOMMIT.with(|observed| observed.take())
}

#[cfg(target_os = "linux")]
fn wait_for_fixture_file(path: &Path, timeout: Duration) {
    let deadline = Instant::now() + timeout;
    while !path.is_file() && Instant::now() < deadline {
        thread::sleep(Duration::from_millis(10));
    }
    assert!(path.is_file(), "timed out waiting for {}", path.display());
}

#[cfg(target_os = "linux")]
fn assert_fixture_file_absent_for(path: &Path, duration: Duration) {
    let deadline = Instant::now() + duration;
    while Instant::now() < deadline {
        assert!(!path.exists(), "unexpectedly created {}", path.display());
        thread::sleep(Duration::from_millis(10));
    }
}

#[cfg(target_os = "linux")]
fn fixture_allocated_bytes(path: &Path) -> u64 {
    std::fs::metadata(path)
        .expect("fixture allocation marker must exist")
        .blocks()
        .saturating_mul(512)
}

#[cfg(target_os = "linux")]
fn checkpoint_ext4_wal_truncate(path: &Path) {
    let conn = Connection::open(path).expect("could not open ext4 fixture for WAL checkpoint");
    conn.busy_timeout(Duration::from_secs(5)).unwrap();
    let (busy, _, _): (i64, i64, i64) = conn
        .query_row("PRAGMA wal_checkpoint(TRUNCATE)", [], |row| {
            Ok((row.get(0)?, row.get(1)?, row.get(2)?))
        })
        .expect("could not checkpoint the ext4 fixture WAL");
    assert_eq!(busy, 0, "ext4 fixture WAL checkpoint was busy");
}

#[cfg(target_os = "linux")]
fn pin_ext4_wal_snapshot(path: &Path) -> Connection {
    let conn = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)
        .expect("could not open read-only ext4 fixture snapshot");
    conn.busy_timeout(Duration::from_secs(5)).unwrap();
    conn.execute_batch("BEGIN DEFERRED")
        .expect("could not begin the ext4 fixture WAL snapshot");
    let _: i64 = conn
        .query_row("SELECT count(*) FROM audit", [], |row| row.get(0))
        .expect("could not pin the ext4 fixture WAL snapshot");
    conn
}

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
fn sqlite_full_page_limit_can_leave_an_explicit_transaction_active() {
    let mut conn = Connection::open_in_memory().unwrap();
    conn.execute_batch(
        "CREATE TABLE test_growth(payload BLOB);
         CREATE TABLE test_sentinel(value INTEGER NOT NULL);
         INSERT INTO test_sentinel VALUES (0);",
    )
    .unwrap();
    let pages: u32 = conn
        .pragma_query_value(None, "page_count", |row| row.get(0))
        .unwrap();
    let cap: u32 = conn
        .pragma_update_and_check(None, "max_page_count", pages, |row| row.get(0))
        .unwrap();
    assert_eq!(cap, pages);

    let tx = conn
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .unwrap();
    tx.execute("UPDATE test_sentinel SET value=1", []).unwrap();
    // A multi-row write against the in-memory main-database page ceiling
    // returns a real SQLITE_FULL while the outer transaction remains active.
    // The physical ext4 child separately covers SQLite's full-transaction
    // auto-rollback path after actual ENOSPC.
    let full_error = tx
        .execute(
            "WITH RECURSIVE rows(n) AS (
                 SELECT 1 UNION ALL SELECT n + 1 FROM rows WHERE n < 2
             )
             INSERT INTO test_growth(payload)
             SELECT zeroblob(1048576) FROM rows",
            [],
        )
        .expect_err("the in-memory page limit must return SQLITE_FULL");
    assert!(matches!(
        full_error,
        rusqlite::Error::SqliteFailure(err, _) if err.code == ErrorCode::DiskFull
    ));
    assert!(
        !tx.is_autocommit(),
        "SQLITE_FULL must leave this explicit transaction active at the error return"
    );
    assert_eq!(
        tx.query_row("SELECT value FROM test_sentinel", [], |row| row
            .get::<_, i64>(0))
            .unwrap(),
        1,
        "the active transaction should retain its earlier write until rollback"
    );
    tx.rollback().unwrap();

    assert_eq!(
        conn.query_row("SELECT value FROM test_sentinel", [], |row| row
            .get::<_, i64>(0))
            .unwrap(),
        0
    );
    assert_eq!(
        conn.query_row("SELECT count(*) FROM test_growth", [], |row| row
            .get::<_, i64>(0))
            .unwrap(),
        0
    );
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

    drop(core);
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

#[cfg(target_os = "linux")]
fn qemu_ext4_emit(label: &str, value: &serde_json::Value) {
    println!("\nPAOS_JSON {label} {value}");
}

#[cfg(target_os = "linux")]
fn fill_qemu_ext4_pressure_file_until_full(state: &Path) -> std::io::Result<()> {
    let mut filler = std::fs::OpenOptions::new()
        .append(true)
        .open(state.join("lab-owned-filler"))?;
    let block = [0_u8; 64 * 1024];
    loop {
        match filler.write_all(&block) {
            Ok(()) => match filler.sync_data() {
                Ok(()) => {}
                Err(error) if error.kind() == std::io::ErrorKind::StorageFull => break,
                Err(error) => return Err(error),
            },
            Err(error) if error.kind() == std::io::ErrorKind::StorageFull => break,
            Err(error) => return Err(error),
        }
    }
    match filler.sync_all() {
        Ok(()) => {}
        Err(error) if error.kind() == std::io::ErrorKind::StorageFull => {}
        Err(error) => return Err(error),
    }
    std::fs::File::open(state)?.sync_all()
}

#[cfg(target_os = "linux")]
pub(crate) fn after_invocation_commit_before_receipt(database: &Path) {
    if std::env::var("PAOS_QEMU_EXT4_COMMIT_CUT").as_deref() != Ok("1") {
        return;
    }

    {
        let state = database.parent().expect("database must have a parent");
        assert_eq!(
            state,
            Path::new("/state/paos"),
            "the ENOSPC hook may only fill the disposable QEMU state disk"
        );
        let filler_path = state.join("lab-owned-filler");
        assert!(
            filler_path.is_file(),
            "the fixture-owned pressure file is missing"
        );
        let mut filler = std::fs::OpenOptions::new()
            .append(true)
            .open(&filler_path)
            .expect("open the fixture-owned ext4 pressure file");
        let block = [0_u8; 64 * 1024];
        loop {
            match filler.write_all(&block) {
                Ok(()) => match filler.sync_data() {
                    Ok(()) => {}
                    Err(error) if error.kind() == std::io::ErrorKind::StorageFull => {
                        break;
                    }
                    Err(error) => panic!("syncing the disposable ext4 fixture failed: {error}"),
                },
                Err(error) if error.kind() == std::io::ErrorKind::StorageFull => {
                    break;
                }
                Err(error) => panic!("filling the disposable ext4 fixture failed: {error}"),
            }
        }
        match filler.sync_all() {
            Ok(()) => {}
            // ENOSPC may also be reported while flushing the final partially
            // written chunk. Earlier chunks were synced before continuing.
            Err(error) if error.kind() == std::io::ErrorKind::StorageFull => {}
            Err(error) => panic!("syncing the disposable ext4 pressure file failed: {error}"),
        }
        std::fs::File::open(state)
            .expect("open the disposable state directory")
            .sync_all()
            .expect("sync the disposable state directory");
        let available_kib = qemu_ext4_available_kib(state);
        assert!(
            available_kib <= 3,
            "ext4 was not exhausted after the committed invocation: {available_kib} KiB remain"
        );
        println!("\nPAOS_EXT4_DISK_FULL_AFTER_COMMIT available_kib={available_kib}");
    }
    println!("\nPAOS_INVOCATION_COMMIT_DURABLE_BEFORE_REPLY");
    let _ = std::io::stdout().flush();
    // The QEMU host kills this disposable guest after observing the
    // marker, before invoke_local can return its committed receipt.
    thread::sleep(Duration::from_secs(130));
    std::process::abort();
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "needs the disposable near-full ext4 QEMU commit-cut fixture"]
fn qemu_ext4_reserve_commit_cut() {
    const DB_ENV: &str = "PAOS_QEMU_EXT4_COMMIT_DB";
    const MODE_ENV: &str = "PAOS_QEMU_EXT4_COMMIT_MODE";
    const RESERVE_BYTES: u64 = 64 * 1024;

    let path = PathBuf::from(std::env::var_os(DB_ENV).expect("missing QEMU ext4 database"));
    assert_eq!(
        path.parent().and_then(Path::to_str),
        Some("/state/paos"),
        "this ignored probe may only operate on the disposable QEMU state disk"
    );
    match std::env::var(MODE_ENV).as_deref() {
        Ok("seed") => {
            assert!(
                !path.exists(),
                "the QEMU ext4 commit-cut database already exists"
            );
            let mut core = Core::open(&path).unwrap();
            core.bootstrap_demo().unwrap();
            let now = current_time().unwrap();
            core.issue_demo_grant("grant:boot", now, 3600, 1).unwrap();
            core.issue_demo_grant("grant:capacity", now, 3600, 1)
                .unwrap();
            core.prepare_local_run("run:boot").unwrap();
            core.prepare_local_run("run:capacity").unwrap();
            let prior = Request::demo("inv:boot", "grant:boot");
            let prior_receipt = core
                .invoke_local(&prior, "run:boot", DEMO_INSTANCE, "key:boot", now)
                .unwrap();
            qemu_ext4_emit(
                "prior_receipt",
                &serde_json::to_value(prior_receipt).unwrap(),
            );
            drop(core);

            Core::enable_ext4_reserve(&path, RESERVE_BYTES).unwrap();
            let core = Core::open_existing(&path).unwrap();
            qemu_ext4_emit("initial_storage", &Core::storage_status(&path).unwrap());
            qemu_ext4_emit("before", &core.status().unwrap());
            qemu_ext4_emit("audit", &Core::read_audit_page(&path, 0, 20).unwrap());
            qemu_ext4_emit(
                "queued",
                &Core::read_run_status(&path, "run:capacity").unwrap(),
            );
            println!("PAOS_QEMU_EXT4_COMMIT_SEEDED");
        }
        Ok("invoke") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            assert!(
                path.with_file_name("lab-owned-filler").is_file(),
                "the QEMU ext4 pressure file is missing"
            );
            let mut core = Core::open_existing(&path).unwrap();
            assert_eq!(core.status().unwrap()["storage"]["status"], "ready");
            let request = Request::demo("inv:capacity", "grant:capacity");
            let result = core.invoke_local(
                &request,
                "run:capacity",
                DEMO_INSTANCE,
                "key:capacity",
                current_time().unwrap(),
            );
            panic!("committed invocation returned before the requested cut: {result:?}");
        }
        Ok("recover") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            assert!(
                path.with_file_name("lab-owned-filler").is_file(),
                "the ext4 pressure file must remain during near-full recovery"
            );
            let mut core = Core::open_existing(&path).unwrap();
            let before = core.status().unwrap();
            assert_eq!(before["storage"]["status"], "ready");
            assert_eq!(before["consumed_calls"], 2);
            assert_eq!(before["completed_invocations"], 2);
            qemu_ext4_emit("before", &before);
            qemu_ext4_emit("storage_before", &Core::storage_status(&path).unwrap());
            qemu_ext4_emit("audit", &Core::read_audit_page(&path, 0, 20).unwrap());
            qemu_ext4_emit(
                "run",
                &Core::read_run_status(&path, "run:capacity").unwrap(),
            );

            let request = Request::demo("inv:capacity", "grant:capacity");
            let receipt = core
                .invoke_local(
                    &request,
                    "run:capacity",
                    DEMO_INSTANCE,
                    "key:capacity",
                    current_time().unwrap(),
                )
                .unwrap();
            qemu_ext4_emit("receipt", &serde_json::to_value(&receipt).unwrap());
            let replay = core
                .invoke_local(
                    &request,
                    "run:capacity",
                    DEMO_INSTANCE,
                    "key:capacity",
                    current_time().unwrap(),
                )
                .unwrap();
            qemu_ext4_emit("replay", &serde_json::to_value(replay).unwrap());
            qemu_ext4_emit("after", &core.status().unwrap());
            qemu_ext4_emit("final_audit", &Core::read_audit_page(&path, 0, 20).unwrap());
            drop(core);

            let state = path.parent().unwrap();
            let free_before_cleanup_kib = qemu_ext4_available_kib(state);
            std::fs::remove_file(path.with_file_name("lab-owned-filler")).unwrap();
            std::fs::File::open(state).unwrap().sync_all().unwrap();
            let free_after_cleanup_kib = qemu_ext4_available_kib(state);
            qemu_ext4_emit(
                "space",
                &serde_json::json!({
                    "before_cleanup_kib": free_before_cleanup_kib,
                    "after_cleanup_kib": free_after_cleanup_kib,
                }),
            );
            println!("PASS ext4 commit recovery while near full");
        }
        _ => panic!("invalid QEMU ext4 commit-cut probe mode"),
    }
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "needs the disposable near-full ext4 pre-commit QEMU cut fixture"]
fn qemu_ext4_reserve_precommit_cut() {
    const DB_ENV: &str = "PAOS_QEMU_EXT4_PRECOMMIT_DB";
    const MODE_ENV: &str = "PAOS_QEMU_EXT4_PRECOMMIT_MODE";
    const RESERVE_BYTES: u64 = 64 * 1024;

    let path = PathBuf::from(std::env::var_os(DB_ENV).expect("missing QEMU ext4 database"));
    assert_eq!(
        path.parent().and_then(Path::to_str),
        Some("/state/paos"),
        "this ignored probe may only operate on the disposable QEMU state disk"
    );
    match std::env::var(MODE_ENV).as_deref() {
        Ok("seed") => {
            assert!(
                !path.exists(),
                "the QEMU ext4 pre-commit database already exists"
            );
            let mut core = Core::open(&path).unwrap();
            core.bootstrap_demo().unwrap();
            let now = current_time().unwrap();
            core.issue_demo_grant("grant:boot", now, 3600, 1).unwrap();
            core.issue_demo_grant("grant:capacity", now, 3600, 1)
                .unwrap();
            core.prepare_local_run("run:boot").unwrap();
            core.prepare_local_run("run:capacity").unwrap();
            let prior = Request::demo("inv:boot", "grant:boot");
            let prior_receipt = core
                .invoke_local(&prior, "run:boot", DEMO_INSTANCE, "key:boot", now)
                .unwrap();
            qemu_ext4_emit(
                "prior_receipt",
                &serde_json::to_value(prior_receipt).unwrap(),
            );
            drop(core);

            Core::enable_ext4_reserve(&path, RESERVE_BYTES).unwrap();
            let core = Core::open_existing(&path).unwrap();
            qemu_ext4_emit("initial_storage", &Core::storage_status(&path).unwrap());
            qemu_ext4_emit("before", &core.status().unwrap());
            qemu_ext4_emit("audit", &Core::read_audit_page(&path, 0, 20).unwrap());
            qemu_ext4_emit(
                "queued",
                &Core::read_run_status(&path, "run:capacity").unwrap(),
            );
            println!("PAOS_QEMU_EXT4_PRECOMMIT_SEEDED");
        }
        Ok("invoke") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            assert!(
                path.with_file_name("lab-owned-filler").is_file(),
                "the QEMU ext4 pressure file is missing"
            );
            let mut core = Core::open_existing(&path).unwrap();
            assert_eq!(core.status().unwrap()["storage"]["status"], "ready");
            let state = path.parent().unwrap().to_path_buf();
            core.conn
                .commit_hook(Some(move || {
                    if let Err(error) = fill_qemu_ext4_pressure_file_until_full(&state) {
                        eprintln!("filling the disposable ext4 fixture failed: {error}");
                        return true;
                    }
                    println!("\nPAOS_EXT4_DISK_FULL_BEFORE_COMMIT");
                    println!("PAOS_EXT4_PRECOMMIT_CUT_READY");
                    let _ = std::io::stdout().flush();
                    // The QEMU host cuts power while SQLite has not written
                    // the transaction commit record to the WAL.
                    thread::sleep(Duration::from_secs(130));
                    true
                }))
                .unwrap();
            let request = Request::demo("inv:capacity", "grant:capacity");
            let result = core.invoke_local(
                &request,
                "run:capacity",
                DEMO_INSTANCE,
                "key:capacity",
                current_time().unwrap(),
            );
            panic!("the invocation returned before the requested power cut: {result:?}");
        }
        Ok("recover") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            assert!(
                path.with_file_name("lab-owned-filler").is_file(),
                "the refilled ext4 pressure file is missing"
            );
            let core = Core::open_existing(&path).unwrap();
            let before = core.status().unwrap();
            assert_eq!(before["storage"]["status"], "degraded");
            assert_eq!(before["consumed_calls"], 1);
            assert_eq!(before["completed_invocations"], 1);
            qemu_ext4_emit("before", &before);
            qemu_ext4_emit("storage_before", &Core::storage_status(&path).unwrap());
            qemu_ext4_emit("audit", &Core::read_audit_page(&path, 0, 20).unwrap());
            let queued = Core::read_run_status(&path, "run:capacity").unwrap();
            assert_eq!(queued["run_status"], "queued");
            assert_eq!(queued["invocation_id"], serde_json::Value::Null);
            qemu_ext4_emit("queued", &queued);
            let binding_exists: bool = core
                .conn
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM local_invocation_bindings
                     WHERE idempotency_key='key:capacity')",
                    [],
                    |row| row.get(0),
                )
                .unwrap();
            assert!(!binding_exists, "the interrupted binding survived the cut");
            qemu_ext4_emit(
                "rollback",
                &serde_json::json!({"binding_exists": binding_exists}),
            );
            drop(core);

            let recovery =
                Core::recover_ext4_storage(&path, "recovery:qemu-ext4-precommit", RESERVE_BYTES)
                    .unwrap();
            qemu_ext4_emit("recovery_receipt", &recovery);
            qemu_ext4_emit("after_recovery", &Core::read_status(&path).unwrap());
            qemu_ext4_emit("storage_ready", &Core::storage_status(&path).unwrap());
            qemu_ext4_emit(
                "recovered_audit",
                &Core::read_audit_page(&path, 0, 20).unwrap(),
            );

            let mut core = Core::open_existing(&path).unwrap();

            let prior = Request::demo("inv:boot", "grant:boot");
            let prior_receipt = core
                .invoke_local(
                    &prior,
                    "run:boot",
                    DEMO_INSTANCE,
                    "key:boot",
                    current_time().unwrap(),
                )
                .unwrap();
            assert!(prior_receipt.replayed);
            qemu_ext4_emit(
                "prior_receipt",
                &serde_json::to_value(prior_receipt).unwrap(),
            );

            let request = Request::demo("inv:capacity", "grant:capacity");
            let receipt = core
                .invoke_local(
                    &request,
                    "run:capacity",
                    DEMO_INSTANCE,
                    "key:capacity",
                    current_time().unwrap(),
                )
                .unwrap();
            assert!(!receipt.replayed);
            qemu_ext4_emit("receipt", &serde_json::to_value(&receipt).unwrap());
            let replay = core
                .invoke_local(
                    &request,
                    "run:capacity",
                    DEMO_INSTANCE,
                    "key:capacity",
                    current_time().unwrap(),
                )
                .unwrap();
            assert!(replay.replayed);
            qemu_ext4_emit("replay", &serde_json::to_value(replay).unwrap());
            let after = core.status().unwrap();
            assert_eq!(after["consumed_calls"], 2);
            assert_eq!(after["completed_invocations"], 2);
            qemu_ext4_emit("after", &after);
            qemu_ext4_emit("final_audit", &Core::read_audit_page(&path, 0, 20).unwrap());
            println!("PASS ext4 pre-commit rollback and one-charge retry");
        }
        _ => panic!("invalid QEMU ext4 pre-commit probe mode"),
    }
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "needs the disposable ext4 QEMU transaction-cut fixture"]
fn qemu_ext4_reserve_transaction_cut() {
    const DB_ENV: &str = "PAOS_QEMU_EXT4_TRANSACTION_DB";
    const MODE_ENV: &str = "PAOS_QEMU_EXT4_TRANSACTION_MODE";
    const RESERVE_BYTES: u64 = 64 * 1024;
    const TRIGGER_BLOB_BYTES: usize = 32 * 1024 * 1024;

    let path = PathBuf::from(std::env::var_os(DB_ENV).expect("missing QEMU ext4 database"));
    assert_eq!(
        path.parent().and_then(Path::to_str),
        Some("/state/paos"),
        "this ignored probe may only operate on the disposable QEMU state disk"
    );
    match std::env::var(MODE_ENV).as_deref() {
        Ok("seed") => {
            assert!(
                !path.exists(),
                "the QEMU ext4 probe database already exists"
            );
            let mut core = Core::open(&path).unwrap();
            core.bootstrap_demo().unwrap();
            let now = current_time().unwrap();
            core.issue_demo_grant("grant:boot", now, 3600, 1).unwrap();
            core.issue_demo_grant("grant:capacity", now, 3600, 1)
                .unwrap();
            core.prepare_local_run("run:boot").unwrap();
            core.prepare_local_run("run:capacity").unwrap();
            let prior = Request::demo("inv:boot", "grant:boot");
            let prior_receipt = core
                .invoke_local(&prior, "run:boot", DEMO_INSTANCE, "key:boot", now)
                .unwrap();
            qemu_ext4_emit(
                "prior_receipt",
                &serde_json::to_value(prior_receipt).unwrap(),
            );
            core.conn
                .execute_batch(&format!(
                    "CREATE TABLE test_ext4_growth(payload BLOB);
                     CREATE TRIGGER test_ext4_full BEFORE INSERT ON audit
                     WHEN NEW.request_id='inv:capacity' AND NEW.action='invocation.complete'
                     BEGIN INSERT INTO test_ext4_growth VALUES (zeroblob({TRIGGER_BLOB_BYTES})); END;"
                ))
                .unwrap();
            drop(core);
            Core::enable_ext4_reserve(&path, RESERVE_BYTES).unwrap();
            println!("PAOS_QEMU_EXT4_TRANSACTION_SEEDED");
        }
        Ok("install-trigger") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            let core = Core::open_existing(&path).unwrap();
            core.conn
                .execute_batch(&format!(
                    "CREATE TABLE test_ext4_growth(payload BLOB);
                     CREATE TRIGGER test_ext4_full BEFORE INSERT ON audit
                     WHEN NEW.request_id='inv:capacity' AND NEW.action='invocation.complete'
                     BEGIN INSERT INTO test_ext4_growth VALUES (zeroblob({TRIGGER_BLOB_BYTES})); END;"
                ))
                .unwrap();
            println!("PAOS_QEMU_EXT4_FULL_TRIGGER_INSTALLED");
        }
        Ok("remove-trigger") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            let core = Core::open_existing(&path).unwrap();
            core.conn
                .execute_batch(
                    "DROP TRIGGER IF EXISTS test_ext4_full;
                     DROP TABLE IF EXISTS test_ext4_growth;",
                )
                .unwrap();
            println!("PAOS_QEMU_EXT4_FULL_TRIGGER_REMOVED");
        }
        Ok("invoke") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            assert!(
                path.with_file_name("lab-owned-filler").is_file(),
                "the QEMU ext4 pressure file is missing"
            );
            let mut core = Core::open_existing(&path).unwrap();
            let request = Request::demo("inv:capacity", "grant:capacity");
            reset_sqlite_full_autocommit();
            assert_eq!(
                core.invoke_local(
                    &request,
                    "run:capacity",
                    DEMO_INSTANCE,
                    "key:capacity",
                    current_time().unwrap(),
                ),
                Err(Code::ResourceExhausted),
                "the actual ext4 pressure must make the 32 MiB audit trigger fail"
            );
            assert_eq!(take_sqlite_full_autocommit(), Some(true));
            panic!("reserve release returned without reaching the requested power cut");
        }
        Ok("recover") => {
            assert!(path.is_file(), "the QEMU ext4 probe database is missing");
            assert!(
                !path.with_file_name("lab-owned-filler").exists(),
                "recovery must reclaim only the QEMU pressure file before reopening SQLite"
            );
            let core = Core::open_existing(&path).unwrap();
            let before = core.status().unwrap();
            assert_eq!(before["storage"]["status"], "degraded");
            qemu_ext4_emit("before", &before);
            qemu_ext4_emit("storage_before", &Core::storage_status(&path).unwrap());
            qemu_ext4_emit("audit", &Core::read_audit_page(&path, 0, 20).unwrap());
            qemu_ext4_emit(
                "queued",
                &Core::read_run_status(&path, "run:capacity").unwrap(),
            );
            let growth_rows: i64 = core
                .conn
                .query_row("SELECT count(*) FROM test_ext4_growth", [], |row| {
                    row.get(0)
                })
                .unwrap();
            let binding_exists: bool = core
                .conn
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM local_invocation_bindings
                     WHERE idempotency_key='key:capacity')",
                    [],
                    |row| row.get(0),
                )
                .unwrap();
            assert_eq!(growth_rows, 0, "the failed trigger write survived the cut");
            assert!(
                !binding_exists,
                "the failed invocation binding survived the cut"
            );
            qemu_ext4_emit(
                "rollback",
                &serde_json::json!({
                    "growth_rows": growth_rows,
                    "binding_exists": binding_exists,
                }),
            );
            drop(core);

            let recovery =
                Core::recover_ext4_storage(&path, "recovery:qemu-ext4-transaction", RESERVE_BYTES)
                    .unwrap();
            qemu_ext4_emit("recovery_receipt", &recovery);
            qemu_ext4_emit("after_recovery", &Core::read_status(&path).unwrap());
            qemu_ext4_emit("storage_ready", &Core::storage_status(&path).unwrap());
            qemu_ext4_emit(
                "recovered_audit",
                &Core::read_audit_page(&path, 0, 20).unwrap(),
            );

            let mut core = Core::open_existing(&path).unwrap();
            let admission = core.write_admission().unwrap();
            core.conn
                .execute_batch("DROP TRIGGER test_ext4_full; DROP TABLE test_ext4_growth;")
                .unwrap();
            drop(admission);
            let prior = Request::demo("inv:boot", "grant:boot");
            let mut prior_receipt = core
                .invoke_local(
                    &prior,
                    "run:boot",
                    DEMO_INSTANCE,
                    "key:boot",
                    current_time().unwrap(),
                )
                .unwrap();
            prior_receipt.replayed = true;
            qemu_ext4_emit(
                "prior_receipt",
                &serde_json::to_value(prior_receipt).unwrap(),
            );
            let request = Request::demo("inv:capacity", "grant:capacity");
            let receipt = core
                .invoke_local(
                    &request,
                    "run:capacity",
                    DEMO_INSTANCE,
                    "key:capacity",
                    current_time().unwrap(),
                )
                .unwrap();
            qemu_ext4_emit("receipt", &serde_json::to_value(&receipt).unwrap());
            let replay = core
                .invoke_local(
                    &request,
                    "run:capacity",
                    DEMO_INSTANCE,
                    "key:capacity",
                    current_time().unwrap(),
                )
                .unwrap();
            qemu_ext4_emit("replay", &serde_json::to_value(replay).unwrap());
            qemu_ext4_emit("after", &core.status().unwrap());
            qemu_ext4_emit("final_audit", &Core::read_audit_page(&path, 0, 20).unwrap());
        }
        _ => panic!("invalid QEMU ext4 transaction probe mode"),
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

#[cfg(target_os = "linux")]
fn ext4_available_bytes(path: &Path) -> u64 {
    let output = Command::new("df")
        .args(["--block-size=1", "--output=avail"])
        .arg(path)
        .output()
        .expect("df is required for the disposable ext4 evidence fixture");
    assert!(
        output.status.success(),
        "df failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    String::from_utf8_lossy(&output.stdout)
        .lines()
        .filter_map(|line| line.trim().parse::<u64>().ok())
        .next_back()
        .expect("df did not report available bytes")
}

#[cfg(target_os = "linux")]
fn qemu_ext4_available_kib(path: &Path) -> u64 {
    let output = Command::new("/bin/busybox")
        .args(["df", "-k"])
        .arg(path)
        .output()
        .expect("BusyBox df is required in the disposable QEMU guest");
    assert!(
        output.status.success(),
        "BusyBox df failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    String::from_utf8_lossy(&output.stdout)
        .lines()
        .filter_map(|line| line.split_whitespace().nth(3)?.parse::<u64>().ok())
        .next_back()
        .expect("BusyBox df did not report available KiB")
}

#[cfg(target_os = "linux")]
fn fill_ext4_to_free(root: &Path, path: &Path, target_free: u64) {
    let free_before = ext4_available_bytes(root);
    assert!(
        free_before > target_free,
        "fixture needs more than {target_free} bytes before pressure, has {free_before}"
    );
    let fill_bytes = free_before - target_free;
    let fill_length = fill_bytes.to_string();
    let fill = Command::new("fallocate")
        .args(["--length", fill_length.as_str()])
        .arg(path)
        .status()
        .expect("fallocate is required for the disposable ext4 pressure fixture");
    assert!(fill.success(), "could not fill disposable ext4 fixture");
    std::fs::File::open(path)
        .unwrap()
        .sync_all()
        .expect("could not sync the disposable pressure file");
    std::fs::File::open(root)
        .unwrap()
        .sync_all()
        .expect("could not sync the disposable ext4 directory");
}

#[cfg(target_os = "linux")]
fn verify_disposable_ext4_fixture(root: &Path) {
    let fs_type = Command::new("findmnt")
        .args(["--noheadings", "--output", "FSTYPE", "--target"])
        .arg(root)
        .output()
        .expect("findmnt is required for the disposable ext4 evidence fixture");
    assert!(fs_type.status.success());
    assert_eq!(
        String::from_utf8_lossy(&fs_type.stdout).trim(),
        "ext4",
        "physical exhaustion evidence must run on the qualified ext4 fixture"
    );

    let source = Command::new("findmnt")
        .args(["--noheadings", "--output", "SOURCE", "--target"])
        .arg(root)
        .output()
        .expect("findmnt is required to verify the disposable loop device");
    assert!(source.status.success());
    let source = String::from_utf8_lossy(&source.stdout).trim().to_owned();
    assert!(
        source.starts_with("/dev/loop"),
        "fixture must be backed by a disposable loop device, got {source:?}"
    );

    let work_dir = root.parent().expect("mount must have a fixture parent");
    assert_eq!(
        root.file_name().and_then(|name| name.to_str()),
        Some("mount")
    );
    assert!(
        work_dir
            .file_name()
            .and_then(|name| name.to_str())
            .is_some_and(|name| name.starts_with("paos-ext4-enospc.")),
        "fixture must be inside the script-created disposable directory"
    );
    assert!(work_dir.join("ext4.img").is_file());
    assert_eq!(
        std::fs::read(root.join(".paos-ext4-enospc-fixture")).unwrap(),
        b"PAOS disposable ext4 fixture v1\n",
        "refusing to write outside the marked disposable ext4 fixture"
    );
}

#[cfg(target_os = "linux")]
fn verify_protected_active_transaction_full(root: &Path) {
    const RESERVE_BYTES: u64 = 64 * 1024;
    const TRIGGER_BLOB_BYTES: usize = 16 * 1024 * 1024;

    let db_path = root.join("pilot-active-transaction-full.db");
    let mut core = Core::open(&db_path).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant("grant:active-full", 100, 3600, 1)
        .unwrap();
    core.prepare_local_run("run:active-full").unwrap();
    core.conn
        .execute_batch(&format!(
            "CREATE TABLE test_active_full_growth(payload BLOB);
             CREATE TRIGGER test_active_full_audit BEFORE INSERT ON audit
             WHEN NEW.request_id='req:active-full' AND NEW.action='invocation.complete'
             BEGIN INSERT INTO test_active_full_growth VALUES (zeroblob({TRIGGER_BLOB_BYTES})); END;"
        ))
        .unwrap();
    drop(core);

    Core::enable_ext4_reserve(&db_path, RESERVE_BYTES).unwrap();
    let mut core = Core::open_existing(&db_path).unwrap();
    let baseline = core.status().unwrap();
    let page_count: u32 = core
        .conn
        .pragma_query_value(None, "page_count", |row| row.get(0))
        .unwrap();
    let page_size: u32 = core
        .conn
        .pragma_query_value(None, "page_size", |row| row.get(0))
        .unwrap();
    assert!(
        TRIGGER_BLOB_BYTES / page_size as usize > 128,
        "the trigger payload must exceed the added SQLite page allowance"
    );
    let page_cap = page_count + 128;
    let configured_cap: u32 = core
        .conn
        .pragma_update_and_check(None, "max_page_count", page_cap, |row| row.get(0))
        .unwrap();
    assert_eq!(configured_cap, page_cap);

    reset_sqlite_full_autocommit();
    let request = Request::demo("req:active-full", "grant:active-full");
    assert_eq!(
        core.invoke_local(
            &request,
            "run:active-full",
            DEMO_INSTANCE,
            "key:active-full",
            101,
        ),
        Err(Code::ResourceExhausted),
        "the protected write must hit the logical SQLite page ceiling"
    );
    assert_eq!(
        take_sqlite_full_autocommit(),
        Some(false),
        "the protected Core must observe SQLITE_FULL while its transaction is still active"
    );
    assert!(
        core.conn.is_autocommit(),
        "dropping the failed Core transaction must roll it back before storage degradation"
    );
    drop(core);
    assert!(
        !root
            .join("pilot-active-transaction-full.db.paos-reserve")
            .exists(),
        "the active-transaction failure must release the reserve after rollback"
    );
    assert!(
        root.join("pilot-active-transaction-full.db.paos-degraded")
            .is_file(),
        "the active-transaction failure must durably close writer admission"
    );

    let mut degraded = Core::open_existing(&db_path).unwrap();
    let status = degraded.status().unwrap();
    assert_eq!(status["storage"]["status"], "degraded");
    assert_eq!(status["consumed_calls"], baseline["consumed_calls"]);
    assert_eq!(
        status["completed_invocations"],
        baseline["completed_invocations"]
    );
    assert_eq!(
        status["audit_records"],
        baseline["audit_records"].as_i64().unwrap() + 1,
        "only the durable storage-degraded audit may follow the rolled-back invocation"
    );
    let last_action: String = degraded
        .conn
        .query_row(
            "SELECT action FROM audit ORDER BY seq DESC LIMIT 1",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(last_action, "storage.degraded");
    let run: (String, bool) = degraded
        .conn
        .query_row(
            "SELECT status, EXISTS(SELECT 1 FROM local_invocation_bindings
             WHERE idempotency_key='key:active-full') FROM runs WHERE id='run:active-full'",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .unwrap();
    assert_eq!(run, ("queued".into(), false));
    assert_eq!(
        degraded.prepare_local_run("run:active-full-blocked"),
        Err(Code::ResourceExhausted)
    );
}

#[cfg(target_os = "linux")]
fn open_unlinked_files_in(directory: &Path) -> Vec<(String, PathBuf)> {
    std::fs::read_dir("/proc/self/fd")
        .expect("Linux procfs must expose the test process file descriptors")
        .filter_map(|entry| {
            let entry = entry.ok()?;
            let fd = entry.file_name().into_string().ok()?;
            let target = std::fs::read_link(entry.path()).ok()?;
            let target = target.to_str()?.strip_suffix(" (deleted)")?;
            let target = PathBuf::from(target);
            (target.parent() == Some(directory)).then_some((fd, target))
        })
        .collect()
}

#[cfg(target_os = "linux")]
fn verify_protected_temp_file_full(root: &Path) {
    const RESERVE_BYTES: u64 = 64 * 1024;
    const TEMP_TRIGGER_BLOB_BYTES: usize = 32 * 1024 * 1024;
    const TARGET_FREE_BYTES: u64 = 4 * 1024 * 1024;

    let db_path = root.join("pilot-temp-file-full.db");
    let mut core = Core::open(&db_path).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant("grant:temp-full", 100, 3600, 1)
        .unwrap();
    core.prepare_local_run("run:temp-full").unwrap();
    drop(core);

    Core::enable_ext4_reserve(&db_path, RESERVE_BYTES).unwrap();
    let mut core = Core::open_existing(&db_path).unwrap();
    let temp_store: i64 = core
        .conn
        .pragma_query_value(None, "temp_store", |row| row.get(0))
        .unwrap();
    assert_eq!(
        temp_store, 1,
        "protected SQLite must use file-backed temp storage"
    );
    let unlinked_files_before = open_unlinked_files_in(root);
    core.conn
        .execute_batch(
            "PRAGMA temp.cache_size=16;
             CREATE TEMP TABLE test_ext4_temp_growth(payload BLOB);
             INSERT INTO test_ext4_temp_growth VALUES (zeroblob(1048576));",
        )
        .unwrap();

    let databases = {
        let mut statement = core.conn.prepare("PRAGMA database_list").unwrap();
        statement
            .query_map([], |row| {
                Ok((row.get::<_, String>(1)?, row.get::<_, String>(2)?))
            })
            .unwrap()
            .collect::<rusqlite::Result<Vec<_>>>()
            .unwrap()
    };
    assert!(
        databases.iter().any(|(name, _)| name == "temp"),
        "TEMP objects must be attached to SQLite's temporary database"
    );
    let unlinked_files_after = open_unlinked_files_in(root);
    let (temp_fd, temp_filename) = unlinked_files_after
        .iter()
        .find(|file| !unlinked_files_before.contains(file))
        .expect("file-backed TEMP objects must open an unlinked temporary file");
    assert_eq!(
        temp_filename.parent(),
        Some(root),
        "SQLite's TEMP database file must be on the validated SQLITE_TMPDIR ext4 path"
    );
    assert!(
        std::fs::metadata(Path::new("/proc/self/fd").join(temp_fd))
            .unwrap()
            .len()
            >= 1024 * 1024,
        "the open TEMP database file must contain the seeded 1 MiB object"
    );
    core.conn
        .execute_batch(&format!(
            "CREATE TEMP TRIGGER test_ext4_temp_full_audit
             BEFORE INSERT ON main.audit
             WHEN NEW.request_id='req:temp-full' AND NEW.action='invocation.complete'
             BEGIN
                 INSERT INTO test_ext4_temp_growth VALUES (zeroblob({TEMP_TRIGGER_BLOB_BYTES}));
             END;"
        ))
        .unwrap();

    let baseline = core.status().unwrap();
    let pressure_path = root.join("temp-file-pressure.bin");
    assert!(!pressure_path.exists());
    fill_ext4_to_free(root, &pressure_path, TARGET_FREE_BYTES);
    assert!(
        ext4_available_bytes(root) <= TARGET_FREE_BYTES,
        "the temp-file ENOSPC case must begin with only bounded ext4 headroom"
    );

    reset_sqlite_full_autocommit();
    let request = Request::demo("req:temp-full", "grant:temp-full");
    assert_eq!(
        core.invoke_local(
            &request,
            "run:temp-full",
            DEMO_INSTANCE,
            "key:temp-full",
            101,
        ),
        Err(Code::ResourceExhausted),
        "a write that exhausts SQLite's TEMP database on ext4 must fail closed"
    );
    let observed_autocommit = take_sqlite_full_autocommit()
        .expect("SQLite must report SQLITE_FULL while writing the file-backed TEMP database");
    assert!(
        observed_autocommit,
        "SQLite must have automatically rolled back the failed TEMP transaction"
    );
    eprintln!("PAOS_EXT4_TEMP_SQLITE_FULL autocommit_at_error={observed_autocommit}");
    assert!(core.conn.is_autocommit());
    let temp_rows: i64 = core
        .conn
        .query_row("SELECT count(*) FROM test_ext4_temp_growth", [], |row| {
            row.get(0)
        })
        .unwrap();
    assert_eq!(temp_rows, 1, "the failed TEMP trigger write must roll back");
    let degraded = core.status().unwrap();
    assert_eq!(degraded["storage"]["status"], "degraded");
    assert_eq!(degraded["consumed_calls"], baseline["consumed_calls"]);
    assert_eq!(
        degraded["completed_invocations"],
        baseline["completed_invocations"]
    );
    let run: (String, bool) = core
        .conn
        .query_row(
            "SELECT status, EXISTS(SELECT 1 FROM local_invocation_bindings
             WHERE idempotency_key='key:temp-full') FROM runs WHERE id='run:temp-full'",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .unwrap();
    assert_eq!(run, ("queued".into(), false));
    let completed_audit_rows: i64 = core
        .conn
        .query_row(
            "SELECT count(*) FROM audit
             WHERE request_id='req:temp-full' AND action='invocation.complete'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(completed_audit_rows, 0);
    assert_eq!(
        core.prepare_local_run("run:temp-full-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(core);

    assert!(!root.join("pilot-temp-file-full.db.paos-reserve").exists());
    assert!(root.join("pilot-temp-file-full.db.paos-degraded").is_file());
    std::fs::remove_file(&pressure_path).unwrap();
    std::fs::File::open(root)
        .unwrap()
        .sync_all()
        .expect("could not sync temporary-file pressure removal");
    let mut reopened = Core::open_existing(&db_path).unwrap();
    assert_eq!(reopened.status().unwrap()["storage"]["status"], "degraded");
    assert_eq!(
        reopened.prepare_local_run("run:temp-full-reopen-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(reopened);
    println!("PAOS_EXT4_TEMP_FILE_ENOSPC path=SQLITE_TMPDIR outcome=degraded-read-only");
}

#[cfg(target_os = "linux")]
fn ext4_child(root: &Path, mode: &str, crash_at: Option<&str>) -> std::process::Output {
    ext4_child_command(root, mode, crash_at).output().unwrap()
}

#[cfg(target_os = "linux")]
fn ext4_measurements(output: &std::process::Output) -> Vec<Value> {
    String::from_utf8_lossy(&output.stdout)
        .lines()
        .filter_map(|line| line.strip_prefix("PAOS_EXT4_MEASURE "))
        .map(|sample| serde_json::from_str(sample).unwrap())
        .collect()
}

#[cfg(target_os = "linux")]
fn ext4_recovery_generation_and_receipt_count(db_path: &Path, recovery_id: &str) -> (i64, i64) {
    let conn = Connection::open_with_flags(db_path, OpenFlags::SQLITE_OPEN_READ_ONLY)
        .expect("could not open the ext4 fixture read-only");
    let generation = conn
        .query_row(
            "SELECT CAST(value AS INTEGER) FROM metadata WHERE key='storage.generation'",
            [],
            |row| row.get::<_, i64>(0),
        )
        .expect("could not read the ext4 storage generation");
    let receipts = conn
        .query_row(
            "SELECT count(*) FROM storage_recovery_receipts WHERE recovery_id=?1",
            [recovery_id],
            |row| row.get::<_, i64>(0),
        )
        .expect("could not count the ext4 recovery receipt");
    (generation, receipts)
}

#[cfg(target_os = "linux")]
fn assert_ext4_measurements(samples: &[Value], expected: &[&str]) {
    assert_eq!(samples.len(), expected.len());
    for (sample, phase) in samples.iter().zip(expected) {
        assert_eq!(sample["phase"], *phase);
        assert!(sample["available_bytes"].as_u64().is_some());
        assert!(sample["allocated_bytes"]["database"].as_u64().is_some());
        println!("PAOS_EXT4_MEASURE {sample}");
    }
}

#[cfg(target_os = "linux")]
fn ext4_child_command(root: &Path, mode: &str, crash_at: Option<&str>) -> Command {
    let mut command = Command::new(std::env::current_exe().unwrap());
    command
        .args([
            "--exact",
            "capacity_tests::physical_ext4_enospc_rolls_back_invocation",
            "--ignored",
            "--nocapture",
        ])
        .env("PAOS_EXT4_ENOSPC_ROOT", root)
        .env("PAOS_EXT4_ENOSPC_CHILD", mode);
    if matches!(
        mode,
        "full"
            | "degrade-marker"
            | "degrade-audit"
            | "recovery-reserve"
            | "recovery-commit"
            | "recovery-commit-enospc"
            | "recovery-commit-enospc-crash"
            | "recovery-ready-marker"
            | "recovery-marker-removed"
    ) {
        command.env("PAOS_EXT4_MEASURE", "1");
    } else {
        command.env_remove("PAOS_EXT4_MEASURE");
    }
    if matches!(
        mode,
        "recovery-commit-enospc" | "recovery-commit-enospc-crash"
    ) {
        command.env("PAOS_EXT4_FORCE_FULL_BEFORE_RECOVERY_COMMIT", "1");
    } else {
        command.env_remove("PAOS_EXT4_FORCE_FULL_BEFORE_RECOVERY_COMMIT");
    }
    if let Some(point) = crash_at {
        command.env("PAOS_STORAGE_CRASH_AT", point);
    } else {
        command.env_remove("PAOS_STORAGE_CRASH_AT");
    }
    command
}

#[cfg(target_os = "linux")]
fn ext4_paused_child(root: &Path, mode: &str, crash_at: &str) -> TestWriter {
    let mut child = TestWriter(
        ext4_child_command(root, mode, Some(crash_at))
            .env("PAOS_STORAGE_CRASH_HOLD", "1")
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()
            .unwrap(),
    );
    let stdout = child.0.stdout.take().unwrap();
    let (sender, receiver) = std::sync::mpsc::channel();
    thread::spawn(move || {
        let mut measurements = Vec::new();
        let mut sent_cut = false;
        for line in std::io::BufReader::new(stdout).lines() {
            let Ok(line) = line else { break };
            if let Some(sample) = line.strip_prefix("PAOS_EXT4_MEASURE ") {
                measurements.push(sample.to_owned());
            }
            if let Some(point) = line.strip_prefix("PAOS_STORAGE_CRASH_CUT_READY ") {
                if !sent_cut {
                    let _ = sender.send((point.to_owned(), measurements.clone()));
                    sent_cut = true;
                }
            }
        }
        if !sent_cut {
            let _ = sender.send((String::new(), measurements));
        }
    });
    match receiver.recv_timeout(Duration::from_secs(30)) {
        Ok((point, measurements)) if point == crash_at => {
            if mode == "recovery-reserve" {
                let expected = [
                    "reserve-temp-created",
                    "reserve-fallocated",
                    "reserve-file-synced",
                    "reserve-renamed",
                    "reserve-directory-synced",
                ];
                assert_eq!(measurements.len(), expected.len());
                let parsed = measurements
                    .iter()
                    .map(|sample| serde_json::from_str::<Value>(sample).unwrap())
                    .collect::<Vec<_>>();
                assert_ext4_measurements(&parsed, &expected);
                assert!(
                    parsed[0]["available_bytes"].as_u64().unwrap()
                        > parsed[1]["available_bytes"].as_u64().unwrap(),
                    "fallocate must reduce non-root available ext4 space"
                );
                assert!(
                    parsed[1]["allocated_bytes"]["reserve_tmp"]
                        .as_u64()
                        .unwrap()
                        >= 64 * 1024,
                    "fallocate sample must report allocated reserve blocks"
                );
                assert!(
                    parsed[3]["allocated_bytes"]["reserve"].as_u64().unwrap() >= 64 * 1024,
                    "renamed reserve must retain its allocated blocks"
                );
                assert!(parsed[3]["allocated_bytes"]["reserve_tmp"].is_null());
            } else if mode == "full" {
                let parsed = measurements
                    .iter()
                    .map(|sample| serde_json::from_str::<Value>(sample).unwrap())
                    .collect::<Vec<_>>();
                assert_ext4_measurements(
                    &parsed,
                    &[
                        "degraded-before-reserve-release",
                        "degraded-reserve-release",
                    ],
                );
                let reserve_bytes_before = parsed[0]["allocated_bytes"]["reserve"]
                    .as_u64()
                    .expect("the pre-release sample must include the allocated reserve");
                assert!(parsed[1]["allocated_bytes"]["reserve"].is_null());
                assert!(parsed[1]["allocated_bytes"]["degraded_marker"].is_null());
                assert!(
                    parsed[1]["available_bytes"].as_u64().unwrap()
                        > parsed[0]["available_bytes"].as_u64().unwrap(),
                    "releasing the reserve must return ext4 blocks before writing degraded latches"
                );
                assert!(reserve_bytes_before > 0);
            }
            child
        }
        result => {
            let _ = child.0.kill();
            let _ = child.0.wait();
            panic!("child did not pause at {crash_at}: {result:?}");
        }
    }
}

#[cfg(target_os = "linux")]
fn ext4_child_with_timeout(
    root: &Path,
    mode: &str,
    timeout: Duration,
) -> (bool, std::process::Output) {
    let mut child = ext4_child_command(root, mode, None)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    let deadline = Instant::now() + timeout;
    loop {
        if child.try_wait().unwrap().is_some() {
            return (true, child.wait_with_output().unwrap());
        }
        if Instant::now() >= deadline {
            let _ = child.kill();
            return (false, child.wait_with_output().unwrap());
        }
        thread::sleep(Duration::from_millis(10));
    }
}

#[cfg(target_os = "linux")]
fn verify_recovery_preflight_with_hot_journal(root: &Path) {
    const RESERVE_BYTES: u64 = 64 * 1024;
    const RECOVERY_HEADROOM_BYTES: u64 = 1024 * 1024;
    const PAYLOAD_BYTES: usize = 8 * 1024 * 1024;

    let db_path = root.join("pilot-hot-journal.db");
    let mut core = Core::open(&db_path).unwrap();
    core.bootstrap_demo().unwrap();
    core.conn
        .execute_batch(
            "CREATE TABLE test_hot_journal_payload(id INTEGER PRIMARY KEY, payload BLOB)",
        )
        .unwrap();
    let original_payload = vec![0x11; PAYLOAD_BYTES];
    core.conn
        .execute(
            "INSERT INTO test_hot_journal_payload(id,payload) VALUES (1,?1)",
            [&original_payload],
        )
        .unwrap();
    drop(core);
    Core::enable_ext4_reserve(&db_path, RESERVE_BYTES).unwrap();

    let hot_journal_crash = ext4_child(
        root,
        "recovery-hot-journal",
        Some("after-hot-journal-write"),
    );
    assert!(!hot_journal_crash.status.success());
    let hot_journal = root.join("pilot-hot-journal.db-journal");
    let journal_bytes = std::fs::metadata(&hot_journal)
        .expect("the crashed rollback journal must remain hot")
        .len();
    assert!(
        journal_bytes > 512,
        "the rollback journal has no page records"
    );

    std::fs::remove_file(root.join("pilot-hot-journal.db.paos-reserve")).unwrap();
    std::fs::File::open(root)
        .unwrap()
        .sync_all()
        .expect("could not sync hot-journal reserve removal");
    let pressure = root.join("hot-journal-recovery-pressure.bin");
    fill_ext4_to_free(root, &pressure, RECOVERY_HEADROOM_BYTES / 2);

    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:hot-journal", RESERVE_BYTES),
        Err(Code::ResourceExhausted),
        "recovery must refuse low headroom before opening SQLite read-write"
    );
    assert_eq!(
        std::fs::metadata(&hot_journal).unwrap().len(),
        journal_bytes,
        "the failed low-headroom attempt must not trigger SQLite hot-journal rollback"
    );
    assert!(root.join("pilot-hot-journal.db.paos-reserve").is_file());
    assert!(root.join("pilot-hot-journal.db.paos-degraded").is_file());

    std::fs::remove_file(&pressure).unwrap();
    std::fs::File::open(root)
        .unwrap()
        .sync_all()
        .expect("could not sync hot-journal pressure removal");
    assert!(ext4_available_bytes(root) >= RECOVERY_HEADROOM_BYTES);
    let receipt = Core::recover_ext4_storage(&db_path, "recovery:hot-journal", RESERVE_BYTES)
        .expect("recovery should replay SQLite's hot journal after reserve and headroom are ready");
    assert_eq!(receipt["status"], "recovered");
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");
    assert!(
        !hot_journal.exists(),
        "SQLite did not clear the hot journal"
    );

    let recovered = Core::open_existing(&db_path).unwrap();
    let persisted_payload: Vec<u8> = recovered
        .conn
        .query_row(
            "SELECT payload FROM test_hot_journal_payload WHERE id=1",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(
        persisted_payload, original_payload,
        "SQLite recovery must roll back the uncommitted page writes"
    );
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires tools/verify_ext4_enospc.sh and a disposable ext4 loop filesystem"]
fn physical_ext4_enospc_rolls_back_invocation() {
    const ROOT_ENV: &str = "PAOS_EXT4_ENOSPC_ROOT";
    const CHILD_ENV: &str = "PAOS_EXT4_ENOSPC_CHILD";
    const TARGET_FREE_BYTES: u64 = 4 * 1024 * 1024;
    const TRIGGER_BLOB_BYTES: usize = 32 * 1024 * 1024;
    const RESERVE_BYTES: u64 = 64 * 1024;
    const MAX_OBSERVED_NET_AVAILABLE_DROP_BYTES: u64 = 512 * 1024;

    let root = PathBuf::from(std::env::var_os(ROOT_ENV).expect("missing disposable ext4 root"));
    let root = std::fs::canonicalize(root).expect("cannot resolve ext4 mount");
    verify_disposable_ext4_fixture(&root);
    let db_path = root.join("pilot.db");

    if let Ok(child_mode) = std::env::var(CHILD_ENV) {
        match child_mode.as_str() {
            "full" => {
                assert!(
                    db_path.is_file(),
                    "missing initialized disposable test database"
                );
                assert!(
                    root.join("filesystem-pressure.bin").is_file(),
                    "missing disposable pressure file"
                );
                let mut core =
                    Core::open_existing(&db_path).expect("could not reopen ext4 pilot database");
                let request = Request::demo("req:ext4-full", "grant:ext4");
                reset_sqlite_full_autocommit();
                assert_eq!(
                    core.invoke_local(
                        &request,
                        "run:ext4-full",
                        DEMO_INSTANCE,
                        "key:ext4-full",
                        102,
                    ),
                    Err(Code::ResourceExhausted),
                    "the 32 MiB transaction must encounter real filesystem exhaustion"
                );
                assert_eq!(
                    take_sqlite_full_autocommit(),
                    Some(true),
                    "SQLite must have automatically rolled back the full transaction before rusqlite Transaction::drop"
                );
                assert!(
                    core.conn.is_autocommit(),
                    "failed transaction was not rolled back"
                );
                println!(
                    "PAOS_EXT4_SQLITE_FULL_OBSERVED available_bytes={}",
                    ext4_available_bytes(&root)
                );
            }
            "stale-writer-failure-race" => {
                let mut core = Core::open_existing(&db_path)
                    .expect("could not pre-open the healthy protected database");
                assert_eq!(core.status().unwrap()["storage"]["status"], "ready");
                std::fs::write(root.join("failure-race-writer-ready"), b"ready\n").unwrap();
                wait_for_fixture_file(
                    &root.join("failure-race-writer-go"),
                    Duration::from_secs(30),
                );
                assert!(matches!(
                    core.storage.try_acquire_recovery_lock(),
                    Err(Code::Unavailable)
                ));
                std::fs::write(root.join("failure-race-writer-started"), b"started\n").unwrap();
                assert_eq!(
                    core.prepare_local_run("run:failure-race-writer"),
                    Err(Code::ResourceExhausted),
                    "a pre-opened healthy Core must recheck storage state after waiting for the failure transition lock"
                );
                let marker = root.join("failure-race-writer-rejected");
                let mut marker_file = std::fs::File::create(&marker).unwrap();
                marker_file.write_all(b"rejected\n").unwrap();
                marker_file.sync_all().unwrap();
                std::fs::File::open(&root).unwrap().sync_all().unwrap();
                wait_for_fixture_file(
                    &root.join("failure-race-writer-release"),
                    Duration::from_secs(30),
                );
            }
            "recovery-race-writer" => {
                let store = storage::Store::open(&db_path).unwrap();
                assert!(matches!(
                    store.try_acquire_recovery_lock(),
                    Err(Code::Unavailable)
                ));
                std::fs::write(root.join("recovery-race-writer-blocked"), b"blocked\n").unwrap();
                let mut core = Core::open_existing(&db_path)
                    .expect("recovery contender could not reopen the protected database");
                assert_eq!(core.status().unwrap()["storage"]["status"], "degraded");
                assert_eq!(
                    core.prepare_local_run("run:recovery-race-writer"),
                    Err(Code::ResourceExhausted),
                    "a writer waiting behind interrupted recovery must observe the degraded profile"
                );
                std::fs::write(root.join("recovery-race-writer-rejected"), b"rejected\n").unwrap();
            }
            "write-intent-active" => {
                // This is a fresh OS process: it has no access to the writer's
                // in-memory poison latch. The durable SQLite intent alone must
                // report degradation and refuse a protected write.
                let mut core = Core::open_existing(&db_path)
                    .expect("could not reopen the pending-intent profile");
                let status = core.status().unwrap()["storage"].clone();
                assert_eq!(status["status"], "degraded");
                assert_eq!(status["write_intent"], "active");
                assert_eq!(
                    core.prepare_local_run("run:cross-process-intent-blocked"),
                    Err(Code::ResourceExhausted)
                );
            }
            "recovery-reserve" => {
                let _ = Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES);
                panic!("the reserve recreation crash cut did not abort");
            }
            "recovery-commit" => {
                let _ =
                    Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2);
                panic!("the recovery commit crash cut did not abort");
            }
            "recovery-commit-enospc" => {
                assert_eq!(
                    Core::recover_ext4_storage(
                        &db_path,
                        "recovery:ext4-commit-enospc",
                        RESERVE_BYTES,
                    ),
                    Err(Code::ResourceExhausted),
                    "a real SQLITE_FULL at recovery commit must map to RESOURCE_EXHAUSTED"
                );
                println!("PAOS_EXT4_RECOVERY_WRITE_ERROR_MAPPED RESOURCE_EXHAUSTED");
            }
            "recovery-commit-enospc-crash" => {
                let _ = Core::recover_ext4_storage(
                    &db_path,
                    "recovery:ext4-write-full-crash",
                    RESERVE_BYTES,
                );
                panic!("the recovery SQLITE_FULL rollback crash cut did not abort");
            }
            "recovery-marker-removed" => {
                let _ =
                    Core::recover_ext4_storage(&db_path, "recovery:ext4-finalize", RESERVE_BYTES);
                panic!("the final recovery-marker crash cut did not abort");
            }
            "recovery-ready-marker" => {
                let _ = Core::recover_ext4_storage(
                    &db_path,
                    "recovery:ext4-ready-marker",
                    RESERVE_BYTES,
                );
                panic!("the ready-marker crash cut did not abort");
            }
            "recovery-hot-journal" => {
                let hot_db = root.join("pilot-hot-journal.db");
                let conn = Connection::open(&hot_db).unwrap();
                let mode: String = conn
                    .query_row("PRAGMA journal_mode=DELETE", [], |row| row.get(0))
                    .unwrap();
                assert_eq!(mode.to_ascii_lowercase(), "delete");
                conn.pragma_update(None, "synchronous", "FULL").unwrap();
                conn.pragma_update(None, "cache_size", 1).unwrap();
                conn.pragma_update(None, "cache_spill", true).unwrap();
                conn.execute_batch("BEGIN IMMEDIATE").unwrap();
                let replacement = vec![0x22; 8 * 1024 * 1024];
                conn.execute(
                    "UPDATE test_hot_journal_payload SET payload=?1 WHERE id=1",
                    [replacement],
                )
                .unwrap();
                conn.execute(
                    "UPDATE metadata SET value='invalid' WHERE key='storage.generation'",
                    [],
                )
                .unwrap();
                storage::crash_at("after-hot-journal-write");
                panic!("the hot-journal crash cut did not abort");
            }
            "enable-primary" => {
                let _ = Core::enable_ext4_reserve(&db_path, RESERVE_BYTES);
                panic!("the storage-init crash cut did not abort");
            }
            "enable-reserve-cut" => {
                let interrupted_db = root.join("pilot-enable-reserve.db");
                let _ = Core::enable_ext4_reserve(&interrupted_db, RESERVE_BYTES);
                panic!("the pre-marker storage-init crash cut did not abort");
            }
            "enable-commit-cut" => {
                let interrupted_db = root.join("pilot-enable-commit.db");
                let _ = Core::enable_ext4_reserve(&interrupted_db, RESERVE_BYTES);
                panic!("the post-commit storage-init crash cut did not abort");
            }
            "degrade-marker" => {
                storage::Store::open(&db_path)
                    .unwrap()
                    .test_degrade_after_full()
                    .unwrap();
                panic!("the degraded-marker crash cut did not abort");
            }
            "degrade-audit" => {
                storage::Store::open(&db_path)
                    .unwrap()
                    .test_degrade_after_full()
                    .unwrap();
                panic!("the degraded-audit crash cut did not abort");
            }
            "writer" => {
                let store = storage::Store::open(&db_path).unwrap();
                assert!(matches!(
                    store.try_acquire_recovery_lock(),
                    Err(Code::Unavailable)
                ));
                std::fs::write(root.join("writer-blocked"), b"PAOS_EXT4_WRITER_BLOCKED\n").unwrap();
                let mut core =
                    Core::open_existing(&db_path).expect("could not reopen protected database");
                core.prepare_local_run("run:lock-writer").unwrap();
                std::fs::write(
                    root.join("writer-completed"),
                    b"PAOS_EXT4_LOCKED_WRITER_COMPLETED\n",
                )
                .unwrap();
            }
            "fifo-marker" => {
                let status = Core::read_status(&db_path).expect("FIFO marker blocked status read");
                assert_eq!(status["storage"]["status"], "degraded");
                println!("PAOS_EXT4_FIFO_MARKER_DIAGNOSED");
            }
            "fifo-degraded-marker" => {
                let mut core = Core::open_existing(&db_path)
                    .expect("unsafe degraded marker blocked read-only startup");
                assert_eq!(core.status().unwrap()["storage"]["status"], "degraded");
                assert_eq!(
                    core.prepare_local_run("run:fifo-degraded-marker-blocked"),
                    Err(Code::ResourceExhausted)
                );
                println!("PAOS_EXT4_DEGRADED_FIFO_MARKER_DIAGNOSED");
            }
            "fifo-database" => {
                let fifo_path = root.join("pilot-database-fifo");
                assert!(
                    matches!(Core::read_status(&fifo_path), Err(Code::PermissionDenied)),
                    "a FIFO database path must be rejected before opening it"
                );
                println!("PAOS_EXT4_FIFO_DATABASE_REJECTED");
            }
            other => panic!("unexpected ext4 child mode {other}"),
        }
        return;
    }

    assert!(
        !db_path.exists(),
        "refusing to overwrite an existing fixture database"
    );
    assert!(
        !root.join("filesystem-pressure.bin").exists(),
        "refusing to overwrite an existing pressure file"
    );

    verify_protected_temp_file_full(&root);
    verify_protected_active_transaction_full(&root);
    verify_recovery_preflight_with_hot_journal(&root);

    let mut core = Core::open(&db_path).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant("grant:ext4", 100, 3600, 5).unwrap();
    core.prepare_local_run("run:ext4-first").unwrap();
    core.prepare_local_run("run:ext4-full").unwrap();

    let first_request = Request::demo("req:ext4-first", "grant:ext4");
    let first_receipt = core
        .invoke_local(
            &first_request,
            "run:ext4-first",
            DEMO_INSTANCE,
            "key:ext4-first",
            101,
        )
        .unwrap();
    drop(core);

    // A stop after the preallocated reserve is durable but before the
    // initializing marker exists leaves no protected profile. The retry must
    // reuse the same reserve size and finish initialization safely.
    let interrupted_reserve_db = root.join("pilot-enable-reserve.db");
    let mut interrupted_reserve_core = Core::open(&interrupted_reserve_db).unwrap();
    interrupted_reserve_core.bootstrap_demo().unwrap();
    drop(interrupted_reserve_core);
    let init_reserve_crash = ext4_child(
        &root,
        "enable-reserve-cut",
        Some("after-storage-reserve-created"),
    );
    assert!(!init_reserve_crash.status.success());
    assert!(root.join("pilot-enable-reserve.db.paos-reserve").is_file());
    assert!(!root.join("pilot-enable-reserve.db.paos-storage").exists());
    assert!(matches!(
        Core::open_existing(&interrupted_reserve_db),
        Err(Code::Unavailable)
    ));
    assert_eq!(
        Core::enable_ext4_reserve(&interrupted_reserve_db, RESERVE_BYTES * 2),
        Err(Code::Conflict),
        "a stale reserve must not be adopted under a different explicit size"
    );
    Core::enable_ext4_reserve(&interrupted_reserve_db, RESERVE_BYTES).unwrap();
    assert_eq!(
        Core::storage_status(&interrupted_reserve_db).unwrap()["status"],
        "ready",
        "same-size retry must complete pre-marker initialization"
    );

    // An interruption after the reserve and initializing marker are synced,
    // but before pilot-2 metadata commits, must leave initialization safely
    // retryable while all legacy writers remain stopped.
    let init_prepare_crash = ext4_child(
        &root,
        "enable-primary",
        Some("after-storage-initializing-marker"),
    );
    assert!(!init_prepare_crash.status.success());
    assert!(root.join("pilot.db.paos-reserve").is_file());
    assert!(root.join("pilot.db.paos-storage").is_file());
    assert!(matches!(
        Core::open_existing(&db_path),
        Err(Code::Unavailable)
    ));
    Core::enable_ext4_reserve(&db_path, RESERVE_BYTES).unwrap();

    let mut protected = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        Core::storage_status(&db_path).unwrap()["write_intent"],
        "clean",
        "startup schema preparation must clear its intent in its own commit"
    );
    assert_eq!(
        protected.prepare_local_run("run:ext4-first"),
        Err(Code::Conflict)
    );
    drop(protected);
    assert_eq!(
        Core::storage_status(&db_path).unwrap()["write_intent"],
        "clean",
        "a confirmed application rollback must clear its intent"
    );

    // A healthy v1 reserve profile must be explicitly upgraded while all
    // writers are stopped; normal startup remains read-only until then.
    let v1_db = root.join("pilot-v1-upgrade.db");
    let mut v1_core = Core::open(&v1_db).unwrap();
    v1_core.bootstrap_demo().unwrap();
    drop(v1_core);
    Core::enable_ext4_reserve(&v1_db, RESERVE_BYTES).unwrap();
    let v1_conn = Connection::open(&v1_db).unwrap();
    v1_conn
        .execute(
            "UPDATE metadata SET value='ext4-reserve-v1' WHERE key='storage.mode'",
            [],
        )
        .unwrap();
    v1_conn
        .execute("DELETE FROM metadata WHERE key='storage.write_intent'", [])
        .unwrap();
    drop(v1_conn);
    assert_eq!(
        Core::storage_status(&v1_db).unwrap()["status"],
        "upgrade_required"
    );
    let mut v1_read_only = Core::open_existing(&v1_db).unwrap();
    assert_eq!(
        v1_read_only.prepare_local_run("run:v1-upgrade-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(v1_read_only);
    let before_recovery = Core::storage_status(&v1_db).unwrap();
    let before_bytes = std::fs::read(&v1_db).unwrap();
    assert_eq!(
        Core::recover_ext4_storage(&v1_db, "recovery:healthy-v1", RESERVE_BYTES),
        Err(Code::Conflict)
    );
    assert_eq!(Core::storage_status(&v1_db).unwrap(), before_recovery);
    assert_eq!(std::fs::read(&v1_db).unwrap(), before_bytes);
    // A newer database format must be rejected before touching the profile.
    let set_version = |version: &str| {
        Connection::open(&v1_db)
            .unwrap()
            .execute(
                "UPDATE metadata SET value=?1 WHERE key='version'",
                [version],
            )
            .unwrap();
    };
    set_version("pilot-unknown");
    let unknown = std::fs::read(&v1_db).unwrap();
    assert_eq!(
        Core::upgrade_ext4_storage(&v1_db),
        Err(Code::VersionMismatch)
    );
    assert_eq!(std::fs::read(&v1_db).unwrap(), unknown);
    set_version(super::DB_VERSION);
    assert_eq!(Core::storage_status(&v1_db).unwrap(), before_recovery);
    let upgraded = Core::upgrade_ext4_storage(&v1_db).unwrap();
    assert_eq!(upgraded["mode"], "ext4-reserve-v2");
    assert_eq!(upgraded["status"], "ready");
    assert_eq!(upgraded["write_intent"], "clean");

    // A separate disposable pilot exercises interruption after the profile
    // transaction (including application ID) commits but before the ready
    // marker. Startup must close writes, then operator recovery must settle exactly once.
    let interrupted_enable_db = root.join("pilot-enable-commit.db");
    let mut interrupted_enable_core = Core::open(&interrupted_enable_db).unwrap();
    interrupted_enable_core.bootstrap_demo().unwrap();
    drop(interrupted_enable_core);
    let init_commit_crash = ext4_child(
        &root,
        "enable-commit-cut",
        Some("after-storage-profile-commit"),
    );
    assert!(!init_commit_crash.status.success());
    let mut interrupted_core = Core::open_existing(&interrupted_enable_db).unwrap();
    assert_eq!(
        interrupted_core.status().unwrap()["storage"]["status"],
        "degraded",
        "a committed profile with an initializing marker must start read-only"
    );
    assert_eq!(
        interrupted_core.prepare_local_run("run:init-cut-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(interrupted_core);
    let init_receipt = Core::recover_ext4_storage(
        &interrupted_enable_db,
        "recovery:init-commit-cut",
        RESERVE_BYTES,
    )
    .unwrap();
    assert_eq!(init_receipt["status"], "recovered");
    assert_eq!(
        Core::storage_status(&interrupted_enable_db).unwrap()["status"],
        "ready"
    );
    assert!(
        storage::Store::open(&interrupted_enable_db)
            .unwrap()
            .is_protected(),
        "recovery must retain the protected database identity after the sidecar marker is removed"
    );
    assert_eq!(
        Core::recover_ext4_storage(
            &interrupted_enable_db,
            "recovery:init-commit-cut",
            RESERVE_BYTES,
        )
        .unwrap(),
        init_receipt,
        "repeating the recovery after interrupted initialization must replay one receipt"
    );

    let core = Core::open_existing(&db_path).unwrap();
    let baseline_status = core.status().unwrap();
    let baseline_audit = Core::read_audit_page(&db_path, 0, 20).unwrap();
    // Keep a healthy Core open across recovery to prove it reads the current
    // marker/profile rather than relying on the values cached at startup.
    let mut long_lived_core = Core::open_existing(&db_path).unwrap();

    let admission = core.write_admission().unwrap();
    core.conn
        .execute_batch(&format!(
            "CREATE TABLE test_ext4_growth(payload BLOB);
             CREATE TRIGGER test_ext4_full BEFORE INSERT ON audit
             WHEN NEW.request_id='req:ext4-full' AND NEW.action='invocation.complete'
             BEGIN INSERT INTO test_ext4_growth VALUES (zeroblob({TRIGGER_BLOB_BYTES})); END;"
        ))
        .unwrap();
    let page_count: i64 = core
        .conn
        .pragma_query_value(None, "page_count", |row| row.get(0))
        .unwrap();
    let max_page_count: i64 = core
        .conn
        .pragma_query_value(None, "max_page_count", |row| row.get(0))
        .unwrap();
    assert!(
        max_page_count > page_count + 8192,
        "the test must not rely on SQLite's logical page limit"
    );
    drop(admission);
    drop(core);

    // Start from a checkpointed WAL, then pin its read snapshot before the
    // ENOSPC transaction so later writes cannot hide space use by recycling it.
    checkpoint_ext4_wal_truncate(&db_path);
    let failure_wal_snapshot = pin_ext4_wal_snapshot(&db_path);

    // Keep a second process's healthy Core open before the failure transition.
    // Its next write must wait for the sidecar lock and recheck the reserve.
    let mut failure_racer = TestWriter(
        ext4_child_command(&root, "stale-writer-failure-race", None)
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .unwrap(),
    );
    wait_for_fixture_file(
        &root.join("failure-race-writer-ready"),
        Duration::from_secs(10),
    );

    let free_before = ext4_available_bytes(&root);
    assert!(
        free_before > TARGET_FREE_BYTES + TRIGGER_BLOB_BYTES as u64,
        "the ext4 fixture needs room to initialize before it is filled"
    );
    let filler = root.join("filesystem-pressure.bin");
    let fill_bytes = free_before - TARGET_FREE_BYTES;
    let fill_length = fill_bytes.to_string();
    let fill = Command::new("fallocate")
        .args(["--length", fill_length.as_str()])
        .arg(&filler)
        .status()
        .expect("fallocate is required to allocate real ext4 blocks");
    assert!(fill.success(), "fallocate could not fill the ext4 fixture");
    std::fs::File::open(&filler)
        .unwrap()
        .sync_all()
        .expect("could not sync the ext4 pressure file");
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync the ext4 mount directory");

    let free_after_fill = ext4_available_bytes(&root);
    assert!(
        free_after_fill <= TARGET_FREE_BYTES + 1024 * 1024,
        "fallocate did not bring ext4 close to full: {free_after_fill} bytes remain"
    );
    assert!(
        free_after_fill > 0,
        "the fixture must leave enough space to reopen SQLite and begin the transaction"
    );
    eprintln!("PAOS_EXT4_BEFORE_WRITE free={free_after_fill} blob={TRIGGER_BLOB_BYTES}");

    let mut failure_cut = ext4_paused_child(&root, "full", "after-reserve-release");
    std::fs::write(root.join("failure-race-writer-go"), b"go\n").unwrap();
    wait_for_fixture_file(
        &root.join("failure-race-writer-started"),
        Duration::from_secs(10),
    );
    assert_fixture_file_absent_for(
        &root.join("failure-race-writer-rejected"),
        Duration::from_millis(250),
    );
    let lock_probe = storage::Store::open(&db_path).unwrap();
    assert!(matches!(
        lock_probe.try_acquire_recovery_lock(),
        Err(Code::Unavailable)
    ));
    let free_before_degraded_latches = ext4_available_bytes(&root);
    failure_cut.0.kill().unwrap();
    let failure_cut_status = failure_cut.0.wait().unwrap();
    assert!(!failure_cut_status.success());
    wait_for_fixture_file(
        &root.join("failure-race-writer-rejected"),
        Duration::from_secs(10),
    );
    let free_after_degraded_latches = ext4_available_bytes(&root);
    let test_marker_allocation =
        fixture_allocated_bytes(&root.join("failure-race-writer-rejected"));
    let degraded_latch_growth = free_before_degraded_latches
        .checked_sub(free_after_degraded_latches)
        .expect("available ext4 space increased during the degraded-latch measurement")
        .checked_sub(test_marker_allocation)
        .expect("fixture marker exceeded the measured available-space drop");
    assert!(
        degraded_latch_growth <= MAX_OBSERVED_NET_AVAILABLE_DROP_BYTES,
        "degraded admission marker/database/audit path reduced available space by {degraded_latch_growth} net bytes, above the fixture threshold"
    );
    eprintln!(
        "PAOS_EXT4_DEGRADED_LATCH_NET_AVAILABLE_DROP reserve={} available_before={} available_after={} fixture_marker={} measured_net={} fixture_threshold={}",
        RESERVE_BYTES,
        free_before_degraded_latches,
        free_after_degraded_latches,
        test_marker_allocation,
        degraded_latch_growth,
        MAX_OBSERVED_NET_AVAILABLE_DROP_BYTES
    );
    drop(failure_wal_snapshot);
    std::fs::write(root.join("failure-race-writer-release"), b"release\n").unwrap();
    assert!(failure_racer.0.wait().unwrap().success());
    assert!(!root.join("pilot.db.paos-reserve").exists());
    assert!(
        !root.join("pilot.db.paos-degraded").exists(),
        "the process was cut before sidecar persistence; the durable intent must be the remaining latch"
    );
    let interrupted_status = Core::read_status(&db_path).unwrap();
    assert_eq!(interrupted_status["storage"]["status"], "degraded");
    assert_eq!(interrupted_status["storage"]["write_intent"], "active");

    std::fs::remove_file(&filler).expect("could not free the ext4 pressure file");
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync the ext4 mount directory after freeing space");

    // Reopening sees the durable intent and missing reserve, then exposes a
    // read-only Core. Recovery will record the degradation event later.
    let mut core = Core::open_existing(&db_path).unwrap();
    assert_eq!(core.status().unwrap()["storage"]["status"], "degraded");
    assert_eq!(core.status().unwrap()["storage"]["write_intent"], "active");
    assert_eq!(
        core.prepare_local_run("run:blocked-while-degraded"),
        Err(Code::ResourceExhausted)
    );
    drop(core);

    let degraded_status = Core::read_status(&db_path).unwrap();
    assert_eq!(
        degraded_status["consumed_calls"],
        baseline_status["consumed_calls"]
    );
    assert_eq!(
        degraded_status["completed_invocations"],
        baseline_status["completed_invocations"]
    );
    assert_eq!(
        degraded_status["audit_records"],
        baseline_status["audit_records"]
    );
    assert_eq!(degraded_status["storage"]["status"], "degraded");
    assert_eq!(degraded_status["storage"]["write_intent"], "active");
    let degraded_audit = Core::read_audit_page(&db_path, 0, 20).unwrap();
    assert_eq!(
        degraded_audit["events"], baseline_audit["events"],
        "the crash cut occurs before the degradation audit transaction"
    );

    let core = Core::open_existing(&db_path).unwrap();
    let run: (String, bool) = core
        .conn
        .query_row(
            "SELECT status, EXISTS(SELECT 1 FROM local_invocation_bindings
             WHERE idempotency_key='key:ext4-full') FROM runs WHERE id='run:ext4-full'",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .unwrap();
    assert_eq!(run, ("queued".into(), false));
    let raced_runs: i64 = core
        .conn
        .query_row(
            "SELECT count(*) FROM runs WHERE id='run:failure-race-writer'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(raced_runs, 0, "the racing writer must not create a run");
    let spill_rows: i64 = core
        .conn
        .query_row("SELECT count(*) FROM test_ext4_growth", [], |row| {
            row.get(0)
        })
        .unwrap();
    assert_eq!(spill_rows, 0);
    drop(core);

    let mut recovery_cut = ext4_paused_child(&root, "recovery-reserve", "after-reserve-recreated");
    let mut recovery_racer = TestWriter(
        ext4_child_command(&root, "recovery-race-writer", None)
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .unwrap(),
    );
    wait_for_fixture_file(
        &root.join("recovery-race-writer-blocked"),
        Duration::from_secs(10),
    );
    assert_fixture_file_absent_for(
        &root.join("recovery-race-writer-rejected"),
        Duration::from_millis(250),
    );
    recovery_cut.0.kill().unwrap();
    assert!(!recovery_cut.0.wait().unwrap().success());
    wait_for_fixture_file(
        &root.join("recovery-race-writer-rejected"),
        Duration::from_secs(10),
    );
    assert!(recovery_racer.0.wait().unwrap().success());
    assert!(root.join("pilot.db.paos-reserve").is_file());
    let recovery_race_status = Core::read_status(&db_path).unwrap();
    assert_eq!(recovery_race_status["storage"]["status"], "degraded");
    assert_eq!(
        recovery_race_status["audit_records"], degraded_status["audit_records"],
        "the recovery contender must not add writes or audit entries"
    );
    let recovery_race_core = Core::open_existing(&db_path).unwrap();
    let recovery_race_runs: i64 = recovery_race_core
        .conn
        .query_row(
            "SELECT count(*) FROM runs WHERE id='run:recovery-race-writer'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(
        recovery_race_runs, 0,
        "the recovery writer must not create a run"
    );
    drop(recovery_race_core);

    // A pre-commit recovery must not begin SQLite writes until the reserve is
    // back and the documented recovery headroom is available.
    std::fs::remove_file(root.join("pilot.db.paos-reserve")).unwrap();
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync reserve removal");
    let low_headroom_file = root.join("recovery-low-headroom.bin");
    fill_ext4_to_free(&root, &low_headroom_file, 512 * 1024);
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES),
        Err(Code::ResourceExhausted)
    );
    assert_eq!(
        Core::read_status(&db_path).unwrap()["storage"]["status"],
        "degraded"
    );
    assert!(
        root.join("pilot.db.paos-reserve").is_file(),
        "low-headroom recovery must leave the recreated reserve in place"
    );
    let mut low_headroom_core = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        low_headroom_core.prepare_local_run("run:ext4-low-headroom-blocked"),
        Err(Code::ResourceExhausted),
        "writes must remain denied when reserve recreation succeeds but recovery headroom is insufficient"
    );
    drop(low_headroom_core);
    std::fs::remove_file(&low_headroom_file).unwrap();
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync low-headroom fixture removal");
    let mut freed_headroom_core = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        freed_headroom_core.prepare_local_run("run:ext4-recovery-still-required"),
        Err(Code::ResourceExhausted),
        "freeing capacity alone must not admit writes before recovery commits"
    );
    drop(freed_headroom_core);
    std::fs::remove_file(root.join("pilot.db.paos-reserve")).unwrap();
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync reserve removal before changed-size recovery");
    let recovery_store = storage::Store::open(&db_path).unwrap();
    let recovery_lock = recovery_store.acquire_recovery_lock().unwrap();
    recovery_store.recreate_reserve(RESERVE_BYTES * 2).unwrap();
    drop(recovery_lock);

    checkpoint_ext4_wal_truncate(&db_path);
    let recovery_wal_snapshot = pin_ext4_wal_snapshot(&db_path);
    let free_before_commit = ext4_available_bytes(&root);
    let crash_after_recovery_commit =
        ext4_child(&root, "recovery-commit", Some("after-recovery-commit"));
    assert!(!crash_after_recovery_commit.status.success());
    let recovery_samples = ext4_measurements(&crash_after_recovery_commit);
    assert_ext4_measurements(
        &recovery_samples,
        &[
            "recovery-file-preflight-complete",
            "recovery-sqlite-opened",
            "recovery-before-transaction",
            "recovery-transaction-committed",
        ],
    );
    let free_after_commit = ext4_available_bytes(&root);
    let recovery_transaction_growth = free_before_commit
        .checked_sub(free_after_commit)
        .expect("available ext4 space increased during the recovery-transaction measurement");
    assert!(
        recovery_transaction_growth <= MAX_OBSERVED_NET_AVAILABLE_DROP_BYTES,
        "recovery metadata transaction reduced available space by {recovery_transaction_growth} net bytes, above the fixture threshold"
    );
    let committed_recovery_status = Core::read_status(&db_path).unwrap();
    assert_eq!(committed_recovery_status["storage"]["status"], "degraded");
    assert_eq!(
        committed_recovery_status["audit_records"],
        baseline_status["audit_records"].as_i64().unwrap() + 2
    );

    // The recovery commit is durable even though its marker still describes
    // the previous reserve size. Startup repairs this state from the receipt.
    let repaired = Core::open_existing(&db_path).unwrap();
    assert_eq!(repaired.status().unwrap()["storage"]["status"], "ready");
    drop(repaired);

    let recovery =
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2).unwrap();
    eprintln!(
        "PAOS_EXT4_RECOVERY reserve={} transaction_net_available_drop={} fixture_threshold={} headroom_min=1048576",
        RESERVE_BYTES * 2,
        recovery_transaction_growth,
        MAX_OBSERVED_NET_AVAILABLE_DROP_BYTES
    );
    drop(recovery_wal_snapshot);
    assert_eq!(
        recovery,
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2).unwrap(),
        "same recovery ID and binding must replay the stored recovery receipt"
    );
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 4),
        Err(Code::Conflict),
        "same recovery ID with a changed reserve binding must conflict"
    );
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");

    // A live Core from before recovery must accept the new explicit reserve
    // size on its next admitted write.
    long_lived_core
        .prepare_local_run("run:live-core-after-recovery")
        .unwrap();
    assert_eq!(
        Core::storage_status(&db_path).unwrap()["write_intent"],
        "clean",
        "a committed protected write must clear its intent atomically"
    );

    // Replaying a committed recovery after reserve loss still requires enough
    // free space. A failed attempt keeps the reserve and degraded latch in
    // place, and every retry checks headroom again before opening SQLite RW.
    std::fs::remove_file(root.join("pilot.db.paos-reserve")).unwrap();
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync reserve removal before replay test");
    let replay_pressure = root.join("recovery-replay-pressure.bin");
    fill_ext4_to_free(&root, &replay_pressure, 512 * 1024);
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2),
        Err(Code::ResourceExhausted)
    );
    assert!(root.join("pilot.db.paos-reserve").is_file());
    assert_eq!(
        Core::storage_status(&db_path).unwrap()["status"],
        "degraded"
    );
    std::fs::remove_file(&replay_pressure).unwrap();
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync replay pressure removal");
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2).unwrap(),
        recovery
    );

    // A matching receipt row is not enough: recovery must validate the
    // persisted payload before presenting it as a successful replay.
    let receipt_tamper = rusqlite::Connection::open_with_flags(
        &db_path,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE,
    )
    .unwrap();
    receipt_tamper
        .execute(
            "UPDATE storage_recovery_receipts SET receipt_json=?1 WHERE recovery_id=?2",
            [r#"{"status":"recovered"}"#, "recovery:ext4-first"],
        )
        .unwrap();
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2),
        Err(Code::Internal),
        "a corrupt persisted receipt must never be replayed as success"
    );
    let mut extra_field_receipt = recovery.clone();
    extra_field_receipt["unexpected"] = serde_json::json!(true);
    receipt_tamper
        .execute(
            "UPDATE storage_recovery_receipts SET receipt_json=?1 WHERE recovery_id=?2",
            rusqlite::params![extra_field_receipt.to_string(), "recovery:ext4-first"],
        )
        .unwrap();
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2),
        Err(Code::Internal),
        "a persisted receipt with unknown fields must not be replayed"
    );
    let duplicate_key_receipt = format!(
        r#"{{"mode":"LOCAL_SIMULATION_ONLY","storage":"ext4-reserve-v1","status":"recovered","recovery_id":"recovery:ext4-first","generation":{},"reserve_bytes":{},"status":"corrupt"}}"#,
        recovery["generation"].as_i64().unwrap(),
        recovery["reserve_bytes"].as_u64().unwrap(),
    );
    receipt_tamper
        .execute(
            "UPDATE storage_recovery_receipts SET receipt_json=?1 WHERE recovery_id=?2",
            rusqlite::params![duplicate_key_receipt, "recovery:ext4-first"],
        )
        .unwrap();
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2),
        Err(Code::Internal),
        "a persisted receipt with duplicate keys must not be replayed"
    );
    receipt_tamper
        .execute(
            "UPDATE storage_recovery_receipts SET receipt_json=?1 WHERE recovery_id=?2",
            rusqlite::params![recovery.to_string(), "recovery:ext4-first"],
        )
        .unwrap();
    drop(receipt_tamper);
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:ext4-first", RESERVE_BYTES * 2).unwrap(),
        recovery
    );

    let mut core = Core::open_existing(&db_path).unwrap();
    let held_lock = core.storage.acquire_recovery_lock().unwrap();
    let writer_blocked = root.join("writer-blocked");
    let writer_completed = root.join("writer-completed");
    assert!(!writer_blocked.exists() && !writer_completed.exists());
    let mut competing = TestWriter(
        Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "capacity_tests::physical_ext4_enospc_rolls_back_invocation",
                "--ignored",
                "--nocapture",
            ])
            .env(ROOT_ENV, &root)
            .env(CHILD_ENV, "writer")
            .env_remove("PAOS_STORAGE_CRASH_AT")
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .unwrap(),
    );
    let deadline = Instant::now() + Duration::from_secs(5);
    while !writer_blocked.exists()
        && Instant::now() < deadline
        && competing.0.try_wait().unwrap().is_none()
    {
        thread::sleep(Duration::from_millis(10));
    }
    assert_eq!(
        std::fs::read(&writer_blocked).ok().as_deref(),
        Some(b"PAOS_EXT4_WRITER_BLOCKED\n".as_slice()),
        "writer child did not report its nonblocking lock result"
    );
    assert!(competing.0.try_wait().unwrap().is_none());
    drop(held_lock);
    let writer_status = competing.0.wait().unwrap();
    assert!(
        writer_status.success(),
        "competing writer exited with {writer_status}"
    );
    assert_eq!(
        std::fs::read(&writer_completed).unwrap(),
        b"PAOS_EXT4_LOCKED_WRITER_COMPLETED\n"
    );

    let admission = core.write_admission().unwrap();
    core.conn
        .execute_batch("DROP TRIGGER test_ext4_full; DROP TABLE test_ext4_growth;")
        .unwrap();
    drop(admission);

    let mut expected_replay = first_receipt;
    expected_replay.replayed = true;
    assert_eq!(
        core.invoke_local(
            &first_request,
            "run:ext4-first",
            DEMO_INSTANCE,
            "key:ext4-first",
            103,
        )
        .unwrap(),
        expected_replay
    );

    let failed_request = Request::demo("req:ext4-full", "grant:ext4");
    let retry = core
        .invoke_local(
            &failed_request,
            "run:ext4-full",
            DEMO_INSTANCE,
            "key:ext4-full",
            104,
        )
        .unwrap();
    assert!(!retry.replayed);
    assert_eq!(core.status().unwrap()["completed_invocations"], 2);
    assert_eq!(core.status().unwrap()["consumed_calls"], 2);

    drop(core);
    let audit_records_before_degraded_transition = Core::read_status(&db_path).unwrap()
        ["audit_records"]
        .as_i64()
        .unwrap();
    checkpoint_ext4_wal_truncate(&db_path);
    let degraded_transition_wal_snapshot = pin_ext4_wal_snapshot(&db_path);
    let marker_crash = ext4_child(&root, "degrade-marker", Some("after-degraded-marker"));
    assert!(!marker_crash.status.success());
    let marker_samples = ext4_measurements(&marker_crash);
    assert_ext4_measurements(
        &marker_samples,
        &[
            "degraded-before-reserve-release",
            "degraded-reserve-release",
            "degraded-sidecar-marker-verified",
        ],
    );
    assert!(marker_samples[0]["allocated_bytes"]["reserve"]
        .as_u64()
        .is_some());
    assert!(marker_samples[0]["allocated_bytes"]["degraded_marker"].is_null());
    assert!(marker_samples[1]["allocated_bytes"]["reserve"].is_null());
    assert!(marker_samples[1]["allocated_bytes"]["degraded_marker"].is_null());
    assert!(marker_samples[2]["allocated_bytes"]["degraded_marker"]
        .as_u64()
        .is_some());
    assert!(
        marker_samples[1]["available_bytes"].as_u64().unwrap()
            > marker_samples[0]["available_bytes"].as_u64().unwrap(),
        "releasing the reserve must return ext4 blocks before writing degraded latches"
    );
    assert!(
        marker_samples[2]["available_bytes"].as_u64().unwrap()
            < marker_samples[1]["available_bytes"].as_u64().unwrap(),
        "writing the durable degraded marker must consume measurable ext4 blocks"
    );
    assert!(!root.join("pilot.db.paos-reserve").exists());
    assert!(root.join("pilot.db.paos-degraded").is_file());
    let audit_crash = ext4_child(&root, "degrade-audit", Some("after-degraded-audit"));
    assert!(!audit_crash.status.success());
    let audit_samples = ext4_measurements(&audit_crash);
    assert_ext4_measurements(
        &audit_samples,
        &[
            "degraded-before-reserve-release",
            "degraded-reserve-release",
            "degraded-sidecar-marker-verified",
            "degraded-database-audit-committed",
        ],
    );
    assert!(audit_samples[0]["allocated_bytes"]["reserve"].is_null());
    assert!(audit_samples[0]["allocated_bytes"]["degraded_marker"]
        .as_u64()
        .is_some());
    assert!(audit_samples[2]["allocated_bytes"]["degraded_marker"]
        .as_u64()
        .is_some());
    assert!(audit_samples[3]["allocated_bytes"]["database"]
        .as_u64()
        .is_some());
    let wal_bytes_after_audit = audit_samples[3]["allocated_bytes"]["wal"]
        .as_u64()
        .expect("the committed degraded audit must leave an allocated WAL");
    assert!(
        wal_bytes_after_audit > 0,
        "the committed degraded audit must allocate WAL blocks"
    );
    let wal_bytes_after_marker = audit_samples[2]["allocated_bytes"]["wal"]
        .as_u64()
        .unwrap_or_default();
    assert!(
        wal_bytes_after_audit >= wal_bytes_after_marker,
        "the degraded metadata/audit boundary must preserve or grow the pinned WAL allocation"
    );
    assert!(
        audit_samples[3]["available_bytes"].as_u64().unwrap()
            < audit_samples[2]["available_bytes"].as_u64().unwrap(),
        "persisting degraded metadata and its audit must consume measurable ext4 blocks"
    );
    assert_eq!(
        Core::read_status(&db_path).unwrap()["audit_records"]
            .as_i64()
            .unwrap(),
        audit_records_before_degraded_transition + 1,
        "the degraded database commit must add exactly one audit record"
    );
    drop(degraded_transition_wal_snapshot);
    assert_eq!(
        Core::read_status(&db_path).unwrap()["storage"]["status"],
        "degraded"
    );

    let core = Core::open_existing(&db_path).unwrap();
    assert_eq!(core.status().unwrap()["storage"]["status"], "degraded");
    drop(core);
    let recovery =
        Core::recover_ext4_storage(&db_path, "recovery:ext4-second", RESERVE_BYTES).unwrap();
    assert_eq!(recovery["status"], "recovered");
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");

    // A crash after the ready marker is durable but before the degraded latch
    // is removed must be repaired from the committed receipt on next startup.
    let core = Core::open_existing(&db_path).unwrap();
    core.storage.test_degrade_after_full().unwrap();
    drop(core);
    let ready_marker_crash = ext4_child(
        &root,
        "recovery-ready-marker",
        Some("after-recovery-ready-marker"),
    );
    assert!(!ready_marker_crash.status.success());
    let ready_marker_samples = ext4_measurements(&ready_marker_crash);
    assert_ext4_measurements(
        &ready_marker_samples,
        &[
            "reserve-temp-created",
            "reserve-fallocated",
            "reserve-file-synced",
            "reserve-renamed",
            "reserve-directory-synced",
            "recovery-file-preflight-complete",
            "recovery-sqlite-opened",
            "recovery-before-transaction",
            "recovery-transaction-committed",
            "recovery-ready-marker-synced",
        ],
    );
    assert!(ready_marker_samples[9]["allocated_bytes"]["storage_marker"]
        .as_u64()
        .is_some());
    assert!(ready_marker_samples[9]["allocated_bytes"]["storage_marker_tmp"].is_null());
    assert!(
        ready_marker_samples[9]["allocated_bytes"]["degraded_marker"]
            .as_u64()
            .is_some()
    );
    assert!(root.join("pilot.db.paos-reserve").is_file());
    assert!(root.join("pilot.db.paos-degraded").is_file());
    let ready_marker_repaired = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        ready_marker_repaired.status().unwrap()["storage"]["status"],
        "ready"
    );
    assert!(!root.join("pilot.db.paos-degraded").exists());
    drop(ready_marker_repaired);

    // Kill after the final sidecar unlink. A committed recovery must reopen as
    // ready even when no process returned its CLI receipt to the operator.
    let core = Core::open_existing(&db_path).unwrap();
    core.storage.test_degrade_after_full().unwrap();
    drop(core);
    let marker_removed_crash = ext4_child(
        &root,
        "recovery-marker-removed",
        Some("after-degraded-marker-removed"),
    );
    assert!(!marker_removed_crash.status.success());
    let marker_removed_samples = ext4_measurements(&marker_removed_crash);
    assert_ext4_measurements(
        &marker_removed_samples,
        &[
            "reserve-temp-created",
            "reserve-fallocated",
            "reserve-file-synced",
            "reserve-renamed",
            "reserve-directory-synced",
            "recovery-file-preflight-complete",
            "recovery-sqlite-opened",
            "recovery-before-transaction",
            "recovery-transaction-committed",
            "recovery-ready-marker-synced",
            "recovery-degraded-marker-cleared",
        ],
    );
    assert!(
        marker_removed_samples[10]["allocated_bytes"]["storage_marker"]
            .as_u64()
            .is_some()
    );
    assert!(marker_removed_samples[10]["allocated_bytes"]["storage_marker_tmp"].is_null());
    assert!(marker_removed_samples[10]["allocated_bytes"]["degraded_marker"].is_null());
    assert!(root.join("pilot.db.paos-reserve").is_file());
    assert!(!root.join("pilot.db.paos-degraded").exists());
    // The parent process retains its local poison until a new Core validates
    // the later-generation recovery receipt and healthy sidecars.
    assert_eq!(
        Core::storage_status(&db_path).unwrap()["status"],
        "degraded"
    );
    let reopened = Core::open_existing(&db_path).unwrap();
    assert_eq!(reopened.status().unwrap()["storage"]["status"], "ready");
    drop(reopened);

    // Even if reserve removal fails, SQLITE_FULL must persist an independent
    // degraded latch and deny the next write while the reserve file remains.
    let core = Core::open_existing(&db_path).unwrap();
    core.storage
        .test_degrade_after_full_with_release_failure()
        .unwrap();
    drop(core);
    assert!(root.join("pilot.db.paos-reserve").is_file());
    assert!(root.join("pilot.db.paos-degraded").is_file());
    let mut release_failed_core = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        release_failed_core.status().unwrap()["storage"]["status"],
        "degraded"
    );
    assert!(
        storage::profile_metadata(&release_failed_core.conn)
            .unwrap()
            .unwrap()
            .1,
        "the SQLite degraded latch must also persist when reserve removal fails",
    );
    assert_eq!(
        release_failed_core.prepare_local_run("run:release-failed-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(release_failed_core);
    Core::recover_ext4_storage(&db_path, "recovery:reserve-release-failed", RESERVE_BYTES).unwrap();
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");

    // If every on-disk degradation signal fails, the process-local latch must
    // still block existing and newly opened Core instances until recovery.
    let mut all_latches_failed = Core::open_existing(&db_path).unwrap();
    all_latches_failed
        .storage
        .test_degrade_after_full_with_all_latches_failing()
        .unwrap();
    assert!(root.join("pilot.db.paos-reserve").is_file());
    assert!(!root.join("pilot.db.paos-degraded").exists());
    assert!(
        !storage::profile_metadata(&all_latches_failed.conn)
            .unwrap()
            .unwrap()
            .1
    );
    assert_eq!(
        all_latches_failed.prepare_local_run("run:all-latches-failed-blocked"),
        Err(Code::ResourceExhausted)
    );
    assert_eq!(
        Core::storage_status(&db_path).unwrap()["status"],
        "degraded"
    );
    let mut reopened_after_all_latches_failed = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        reopened_after_all_latches_failed.status().unwrap()["storage"]["status"],
        "degraded"
    );
    assert_eq!(
        reopened_after_all_latches_failed
            .prepare_local_run("run:reopened-all-latches-failed-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(reopened_after_all_latches_failed);
    let cross_process_intent = ext4_child(&root, "write-intent-active", None);
    assert!(
        cross_process_intent.status.success(),
        "a fresh process did not honor the durable write intent: stdout={} stderr={}",
        String::from_utf8_lossy(&cross_process_intent.stdout),
        String::from_utf8_lossy(&cross_process_intent.stderr)
    );
    Core::recover_ext4_storage(&db_path, "recovery:all-latches-failed", RESERVE_BYTES).unwrap();
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");
    assert_eq!(
        all_latches_failed.prepare_local_run("run:old-core-remains-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(all_latches_failed);

    // A marker visible after parent-directory sync failure is not sufficient
    // for an ambiguous rollback; reserve removal and directory sync must make
    // the fallback durable before the handler returns.
    let core = Core::open_existing(&db_path).unwrap();
    core.storage
        .test_degrade_after_ambiguous_full_with_unsynced_marker()
        .unwrap();
    assert!(!root.join("pilot.db.paos-reserve").exists());
    assert!(root.join("pilot.db.paos-degraded").is_file());
    assert!(!core.storage.files_healthy(Some(RESERVE_BYTES)).unwrap());
    drop(core);
    let mut ambiguous_reopened = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        ambiguous_reopened.status().unwrap()["storage"]["status"],
        "degraded"
    );
    assert_eq!(
        ambiguous_reopened.prepare_local_run("run:ambiguous-marker-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(ambiguous_reopened);
    Core::recover_ext4_storage(&db_path, "recovery:ambiguous-marker-sync", RESERVE_BYTES).unwrap();
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");

    // REQ-045 / CTS-049 partial: force real ext4 ENOSPC after the recovery
    // receipt, generation and audit writes are in SQLite's transaction but
    // before its commit record, then prove rollback and same-ID retry.
    let core = Core::open_existing(&db_path).unwrap();
    core.storage.test_degrade_after_full().unwrap();
    drop(core);
    checkpoint_ext4_wal_truncate(&db_path);
    let full_recovery_id = "recovery:ext4-commit-enospc";
    let before_full_recovery = Core::read_status(&db_path).unwrap();
    assert_eq!(before_full_recovery["storage"]["status"], "degraded");
    let (generation_before_full_recovery, receipts_before_full_recovery) =
        ext4_recovery_generation_and_receipt_count(&db_path, full_recovery_id);
    assert_eq!(receipts_before_full_recovery, 0);
    let recovery_pressure = root.join(storage::TEST_RECOVERY_PRESSURE_FILE);
    assert!(!recovery_pressure.exists());
    let full_recovery = ext4_child(&root, "recovery-commit-enospc", None);
    assert!(
        full_recovery.status.success(),
        "recovery ENOSPC child failed: stdout={} stderr={}",
        String::from_utf8_lossy(&full_recovery.stdout),
        String::from_utf8_lossy(&full_recovery.stderr)
    );
    let full_recovery_stdout = String::from_utf8_lossy(&full_recovery.stdout);
    assert!(recovery_pressure.is_file());
    assert!(full_recovery_stdout.contains("PAOS_EXT4_RECOVERY_PRESSURE_ENOSPC"));
    assert!(full_recovery_stdout
        .contains("PAOS_EXT4_RECOVERY_SQLITE_FULL observed_at=transaction_write"));
    assert!(
        full_recovery_stdout.contains("PAOS_EXT4_RECOVERY_WRITE_ERROR_MAPPED RESOURCE_EXHAUSTED")
    );
    let full_recovery_samples = ext4_measurements(&full_recovery);
    let failed_write_samples = full_recovery_samples
        .iter()
        .filter(|sample| sample["phase"] == "recovery-before-commit-enospc")
        .collect::<Vec<_>>();
    assert_eq!(failed_write_samples.len(), 1);
    let failed_write_sample = failed_write_samples[0];
    let available_during_failed_write = failed_write_sample["available_bytes"].as_u64().unwrap();
    assert!(available_during_failed_write < storage::RECOVERY_HEADROOM_BYTES);
    assert_eq!(
        failed_write_sample["allocated_bytes"]["reserve"].as_u64(),
        Some(RESERVE_BYTES)
    );
    assert!(failed_write_sample["allocated_bytes"]["degraded_marker"]
        .as_u64()
        .is_some());
    assert!(
        failed_write_sample["allocated_bytes"]["test_recovery_pressure"]
            .as_u64()
            .is_some()
    );
    std::fs::remove_file(&recovery_pressure).unwrap();
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync removal of the recovery-pressure fixture file");

    let after_failed_recovery = Core::read_status(&db_path).unwrap();
    assert_eq!(after_failed_recovery["storage"]["status"], "degraded");
    assert_eq!(
        after_failed_recovery["audit_records"], before_full_recovery["audit_records"],
        "a failed recovery transaction must not append its audit record"
    );
    assert_eq!(
        after_failed_recovery["completed_invocations"],
        before_full_recovery["completed_invocations"]
    );
    assert_eq!(
        after_failed_recovery["consumed_calls"],
        before_full_recovery["consumed_calls"]
    );
    assert_eq!(
        Core::storage_status(&db_path).unwrap()["status"],
        "degraded",
        "degraded storage status must remain after transaction rollback"
    );
    assert!(
        !root.join("pilot.db.paos-reserve").exists(),
        "the full-disk handler must release the reserve so it can persist degraded status"
    );
    assert!(root.join("pilot.db.paos-degraded").is_file());
    let (generation_after_failed_recovery, receipts_after_failed_recovery) =
        ext4_recovery_generation_and_receipt_count(&db_path, full_recovery_id);
    assert_eq!(
        generation_after_failed_recovery,
        generation_before_full_recovery
    );
    assert_eq!(receipts_after_failed_recovery, 0);
    let degraded_profile_after_failure = {
        let conn = Connection::open_with_flags(&db_path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        storage::profile_metadata(&conn).unwrap().unwrap()
    };
    assert!(
        degraded_profile_after_failure.1,
        "the SQLite degraded latch must roll back neither to ready nor away after SQLITE_FULL"
    );
    assert_eq!(
        degraded_profile_after_failure.2, generation_before_full_recovery,
        "the failed recovery transaction must not advance the SQLite generation"
    );
    let mut full_recovery_blocked_core = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        full_recovery_blocked_core.prepare_local_run("run:recovery-enospc-blocked"),
        Err(Code::ResourceExhausted),
        "writes must stay denied until the failed recovery transaction is retried"
    );
    drop(full_recovery_blocked_core);

    let full_recovery_receipt =
        Core::recover_ext4_storage(&db_path, full_recovery_id, RESERVE_BYTES).unwrap();
    assert_eq!(full_recovery_receipt["status"], "recovered");
    assert_eq!(
        full_recovery_receipt["generation"],
        generation_before_full_recovery + 1
    );
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");
    assert!(!root.join("pilot.db.paos-degraded").exists());
    let after_successful_retry = Core::read_status(&db_path).unwrap();
    assert_eq!(
        after_successful_retry["audit_records"],
        before_full_recovery["audit_records"].as_i64().unwrap() + 1,
        "same-ID retry must append exactly one recovery audit record"
    );
    let (generation_after_successful_retry, receipts_after_successful_retry) =
        ext4_recovery_generation_and_receipt_count(&db_path, full_recovery_id);
    assert_eq!(
        generation_after_successful_retry,
        generation_before_full_recovery + 1
    );
    assert_eq!(receipts_after_successful_retry, 1);
    assert_eq!(
        Core::recover_ext4_storage(&db_path, full_recovery_id, RESERVE_BYTES).unwrap(),
        full_recovery_receipt,
        "a completed retry must replay its single durable recovery receipt"
    );
    assert_eq!(
        Core::read_status(&db_path).unwrap()["audit_records"],
        after_successful_retry["audit_records"]
    );

    // A crash after SQLite rolls back SQLITE_FULL but before the admission
    // guard's drop handler releases the reserve must remain safely degraded.
    let core = Core::open_existing(&db_path).unwrap();
    core.storage.test_degrade_after_full().unwrap();
    drop(core);
    checkpoint_ext4_wal_truncate(&db_path);
    let write_full_crash_id = "recovery:ext4-write-full-crash";
    let before_write_full_crash = Core::read_status(&db_path).unwrap();
    assert_eq!(before_write_full_crash["storage"]["status"], "degraded");
    let (generation_before_write_full_crash, receipts_before_write_full_crash) =
        ext4_recovery_generation_and_receipt_count(&db_path, write_full_crash_id);
    assert_eq!(receipts_before_write_full_crash, 0);
    assert!(!recovery_pressure.exists());
    let mut recovery_write_full_cut = ext4_paused_child(
        &root,
        "recovery-commit-enospc-crash",
        "after-recovery-sqlite-full-rollback",
    );
    assert!(recovery_pressure.is_file());
    recovery_write_full_cut.0.kill().unwrap();
    assert!(!recovery_write_full_cut.0.wait().unwrap().success());
    std::fs::remove_file(&recovery_pressure).unwrap();
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync removal of recovery crash pressure file");

    let after_write_full_crash = Core::read_status(&db_path).unwrap();
    assert_eq!(after_write_full_crash["storage"]["status"], "degraded");
    assert_eq!(
        after_write_full_crash["audit_records"], before_write_full_crash["audit_records"],
        "the crashed recovery transaction must not append its audit record"
    );
    assert_eq!(
        after_write_full_crash["completed_invocations"],
        before_write_full_crash["completed_invocations"]
    );
    assert_eq!(
        after_write_full_crash["consumed_calls"],
        before_write_full_crash["consumed_calls"]
    );
    assert!(
        root.join("pilot.db.paos-reserve").is_file(),
        "the preflight reserve must remain until normal failure cleanup runs"
    );
    assert!(root.join("pilot.db.paos-degraded").is_file());
    let (generation_after_write_full_crash, receipts_after_write_full_crash) =
        ext4_recovery_generation_and_receipt_count(&db_path, write_full_crash_id);
    assert_eq!(
        generation_after_write_full_crash,
        generation_before_write_full_crash
    );
    assert_eq!(receipts_after_write_full_crash, 0);
    let mut write_full_crash_blocked_core = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        write_full_crash_blocked_core.prepare_local_run("run:recovery-write-full-crash-blocked"),
        Err(Code::ResourceExhausted),
        "writes must remain denied after the failed recovery process is killed"
    );
    drop(write_full_crash_blocked_core);

    let write_full_crash_receipt =
        Core::recover_ext4_storage(&db_path, write_full_crash_id, RESERVE_BYTES).unwrap();
    assert_eq!(write_full_crash_receipt["status"], "recovered");
    assert_eq!(
        write_full_crash_receipt["generation"],
        generation_before_write_full_crash + 1
    );
    let after_write_full_retry = Core::read_status(&db_path).unwrap();
    assert_eq!(
        after_write_full_retry["audit_records"],
        before_write_full_crash["audit_records"].as_i64().unwrap() + 1
    );
    let (generation_after_write_full_retry, receipts_after_write_full_retry) =
        ext4_recovery_generation_and_receipt_count(&db_path, write_full_crash_id);
    assert_eq!(
        generation_after_write_full_retry,
        generation_before_write_full_crash + 1
    );
    assert_eq!(receipts_after_write_full_retry, 1);
    assert_eq!(
        Core::recover_ext4_storage(&db_path, write_full_crash_id, RESERVE_BYTES).unwrap(),
        write_full_crash_receipt,
        "retry after the failed recovery crash must replay exactly one receipt"
    );
    assert_eq!(
        Core::read_status(&db_path).unwrap()["audit_records"],
        after_write_full_retry["audit_records"]
    );

    // Malformed sidecars remain diagnosable but never admit a writer. A bad
    // marker can be repaired by the normal recovery path; an unexpected
    // reserve file must first be explicitly removed by the operator.
    let marker_path = root.join("pilot.db.paos-storage");
    let reserve_path = root.join("pilot.db.paos-reserve");
    std::fs::write(&marker_path, b"\xff").expect("could not corrupt the marker fixture");
    assert_eq!(
        Core::read_status(&db_path).unwrap()["storage"]["status"],
        "degraded",
        "invalid UTF-8 in the marker must still expose read-only status"
    );
    // Prevent the startup repair path from treating an earlier recovery
    // receipt plus a complete reserve as proof that only marker cleanup failed.
    std::fs::remove_file(&reserve_path).expect("could not remove reserve for marker test");
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync marker-test reserve removal");
    let mut damaged_marker_core = Core::open_existing(&db_path).unwrap();
    assert_eq!(
        damaged_marker_core.status().unwrap()["storage"]["status"],
        "degraded"
    );
    assert_eq!(
        damaged_marker_core.prepare_local_run("run:invalid-marker-blocked"),
        Err(Code::ResourceExhausted)
    );
    drop(damaged_marker_core);
    Core::recover_ext4_storage(&db_path, "recovery:ext4-invalid-marker", RESERVE_BYTES).unwrap();
    assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");

    #[cfg(target_os = "linux")]
    {
        use std::os::unix::fs::PermissionsExt;

        let storage_marker = root.join("pilot.db.paos-storage");
        std::fs::set_permissions(&storage_marker, std::fs::Permissions::from_mode(0o644))
            .expect("could not make the storage marker metadata unsafe");
        let mut unsafe_marker_core = Core::open_existing(&db_path).unwrap();
        assert_eq!(
            unsafe_marker_core.status().unwrap()["storage"]["status"],
            "degraded",
            "startup recovery must not rewrite a marker with unsafe metadata"
        );
        assert_eq!(
            unsafe_marker_core.prepare_local_run("run:unsafe-marker-blocked"),
            Err(Code::ResourceExhausted)
        );
        drop(unsafe_marker_core);
        assert_eq!(
            std::fs::metadata(&storage_marker)
                .unwrap()
                .permissions()
                .mode()
                & 0o7777,
            0o644,
            "startup repair must leave an unsafe storage marker for diagnosis"
        );
        assert_eq!(
            Core::recover_ext4_storage(
                &db_path,
                "recovery:ext4-unsafe-storage-marker-refused",
                RESERVE_BYTES,
            ),
            Err(Code::PermissionDenied),
            "explicit recovery must not replace an unsafe storage-marker object"
        );
        assert_eq!(
            std::fs::metadata(&storage_marker)
                .unwrap()
                .permissions()
                .mode()
                & 0o7777,
            0o644,
            "rejected recovery must leave the unsafe marker untouched"
        );
        std::fs::remove_file(&storage_marker)
            .expect("operator repair must remove the unsafe storage marker");
        std::fs::File::open(&root)
            .unwrap()
            .sync_all()
            .expect("could not sync unsafe storage marker removal");
        Core::recover_ext4_storage(
            &db_path,
            "recovery:ext4-unsafe-storage-marker",
            RESERVE_BYTES,
        )
        .unwrap();
        assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");

        std::fs::set_permissions(&reserve_path, std::fs::Permissions::from_mode(0o644))
            .expect("could not make the reserve metadata unsafe");
        assert_eq!(
            Core::read_status(&db_path).unwrap()["storage"]["status"],
            "degraded",
            "unsafe reserve metadata must still expose read-only status"
        );
        let mut unsafe_reserve_core = Core::open_existing(&db_path).unwrap();
        assert_eq!(
            unsafe_reserve_core.prepare_local_run("run:unsafe-reserve-blocked"),
            Err(Code::ResourceExhausted)
        );
        drop(unsafe_reserve_core);
        assert_eq!(
            Core::recover_ext4_storage(&db_path, "recovery:ext4-unsafe-reserve", RESERVE_BYTES,),
            Err(Code::PermissionDenied),
            "recovery must not replace a reserve file with unsafe metadata"
        );
        std::fs::remove_file(&reserve_path).expect("could not remove unsafe reserve fixture");
        std::fs::File::open(&root)
            .unwrap()
            .sync_all()
            .expect("could not sync unsafe reserve removal");
        Core::recover_ext4_storage(
            &db_path,
            "recovery:ext4-unsafe-reserve-repair",
            RESERVE_BYTES,
        )
        .unwrap();
        assert_eq!(Core::storage_status(&db_path).unwrap()["status"], "ready");
    }

    std::fs::remove_file(&marker_path).expect("could not remove the valid marker fixture");
    let fifo = Command::new("mkfifo")
        .arg(&marker_path)
        .status()
        .expect("mkfifo is required for the FIFO marker regression");
    assert!(fifo.success(), "could not create the FIFO marker fixture");
    let (completed, child) = ext4_child_with_timeout(&root, "fifo-marker", Duration::from_secs(5));
    assert!(
        completed,
        "FIFO marker status inspection exceeded its deadline\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        child.status.success(),
        "FIFO marker status inspection failed\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        String::from_utf8_lossy(&child.stdout).contains("PAOS_EXT4_FIFO_MARKER_DIAGNOSED"),
        "FIFO marker status inspection did not report degraded state"
    );

    std::fs::remove_file(&marker_path).expect("could not remove marker FIFO fixture");
    let degraded_marker_path = root.join("pilot.db.paos-degraded");
    let fifo = Command::new("mkfifo")
        .arg(&degraded_marker_path)
        .status()
        .expect("mkfifo is required for the degraded-marker regression");
    assert!(
        fifo.success(),
        "could not create degraded marker FIFO fixture"
    );
    assert_eq!(
        Core::recover_ext4_storage(&db_path, "recovery:unsafe-degraded-latch", RESERVE_BYTES),
        Err(Code::PermissionDenied),
        "recovery must not replace an unexpected degraded-marker sidecar"
    );
    let (completed, child) =
        ext4_child_with_timeout(&root, "fifo-degraded-marker", Duration::from_secs(5));
    assert!(
        completed,
        "degraded-marker inspection exceeded its deadline\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        child.status.success(),
        "degraded-marker inspection failed\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        String::from_utf8_lossy(&child.stdout).contains("PAOS_EXT4_DEGRADED_FIFO_MARKER_DIAGNOSED"),
        "degraded-marker inspection did not report read-only degraded state"
    );

    let database_fifo = root.join("pilot-database-fifo");
    let fifo = Command::new("mkfifo")
        .arg(&database_fifo)
        .status()
        .expect("mkfifo is required for the database-path FIFO regression");
    assert!(
        fifo.success(),
        "could not create database-path FIFO fixture"
    );
    let (completed, child) =
        ext4_child_with_timeout(&root, "fifo-database", Duration::from_secs(5));
    assert!(
        completed,
        "FIFO database-path inspection exceeded its deadline\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        child.status.success(),
        "FIFO database-path rejection failed\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        String::from_utf8_lossy(&child.stdout).contains("PAOS_EXT4_FIFO_DATABASE_REJECTED"),
        "FIFO database-path rejection did not complete"
    );
    std::fs::remove_file(&database_fifo).expect("could not remove database FIFO fixture");
}
