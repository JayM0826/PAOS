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
#[test]
#[ignore = "requires tools/verify_ext4_enospc.sh and a disposable ext4 loop filesystem"]
fn physical_ext4_enospc_rolls_back_invocation() {
    const ROOT_ENV: &str = "PAOS_EXT4_ENOSPC_ROOT";
    const CHILD_ENV: &str = "PAOS_EXT4_ENOSPC_CHILD";
    const TEST_NAME: &str = "capacity_tests::physical_ext4_enospc_rolls_back_invocation";
    const TARGET_FREE_BYTES: u64 = 4 * 1024 * 1024;
    const TRIGGER_BLOB_BYTES: usize = 32 * 1024 * 1024;

    let root = PathBuf::from(std::env::var_os(ROOT_ENV).expect("missing disposable ext4 root"));
    let root = std::fs::canonicalize(root).expect("cannot resolve ext4 mount");
    verify_disposable_ext4_fixture(&root);
    let db_path = root.join("pilot.db");

    if std::env::var_os(CHILD_ENV).is_some() {
        assert!(
            db_path.is_file(),
            "missing initialized disposable test database"
        );
        assert!(
            root.join("filesystem-pressure.bin").is_file(),
            "missing disposable pressure file"
        );
        let mut core = Core::open_existing(&db_path).expect("could not reopen ext4 pilot database");
        let request = Request::demo("req:ext4-full", "grant:ext4");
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
        assert!(
            core.conn.is_autocommit(),
            "SQLite did not leave the connection in autocommit after the failed write"
        );
        let available_bytes = ext4_available_bytes(&root);
        assert!(
            available_bytes <= 1024 * 1024,
            "SQLITE_FULL left {available_bytes} bytes; physical ENOSPC was not demonstrated"
        );
        println!("PAOS_EXT4_SQLITE_FULL_OBSERVED available_bytes={available_bytes}");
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
    let baseline_status = core.status().unwrap();
    let baseline_audit = Core::read_audit_page(&db_path, 0, 20).unwrap();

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
    drop(core);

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

    let child = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", TEST_NAME, "--ignored", "--nocapture"])
        .env(ROOT_ENV, &root)
        .env(CHILD_ENV, "1")
        .output()
        .unwrap();
    assert!(
        child.status.success(),
        "the ext4 write probe failed\nstdout:\n{}\nstderr:\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    let child_stdout = String::from_utf8_lossy(&child.stdout);
    assert!(
        child_stdout.contains("PAOS_EXT4_SQLITE_FULL_OBSERVED"),
        "the child did not report the observed physical SQLITE_FULL path"
    );
    let observation = child_stdout
        .lines()
        .find(|line| line.starts_with("PAOS_EXT4_SQLITE_FULL_OBSERVED"))
        .unwrap();
    eprintln!("{observation}");
    eprintln!(
        "PAOS_EXT4_AFTER_WRITE available_bytes={}",
        ext4_available_bytes(&root)
    );

    std::fs::remove_file(&filler).expect("could not free the ext4 pressure file");
    std::fs::File::open(&root)
        .unwrap()
        .sync_all()
        .expect("could not sync the ext4 mount directory after freeing space");

    assert_eq!(Core::read_status(&db_path).unwrap(), baseline_status);
    assert_eq!(
        Core::read_audit_page(&db_path, 0, 20).unwrap(),
        baseline_audit
    );

    let mut core = Core::open_existing(&db_path).unwrap();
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
    let spill_rows: i64 = core
        .conn
        .query_row("SELECT count(*) FROM test_ext4_growth", [], |row| {
            row.get(0)
        })
        .unwrap();
    assert_eq!(spill_rows, 0);
    core.conn
        .execute_batch("DROP TRIGGER test_ext4_full; DROP TABLE test_ext4_growth;")
        .unwrap();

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
}
