use super::*;
use serde_json::json;
use std::os::unix::fs::{DirBuilderExt, PermissionsExt};
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};

struct Folder(PathBuf);
impl Folder {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        let dir = std::env::temp_dir().canonicalize().unwrap().join(format!(
            "paos-general-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::DirBuilder::new().mode(0o700).create(&dir).unwrap();
        Self(dir)
    }
}
impl Drop for Folder {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn empty_store_stays_unseeded_and_bound() {
    let folder = Folder::new();
    let file = folder.0.join("empty.db");
    let mut system = System::create_bound(&file, "home").unwrap();
    let level: i64 = system
        .db
        .query_row("PRAGMA synchronous", [], |row| row.get(0))
        .unwrap();
    assert_eq!(level, 3);
    let expected = json!({"tasks":0,"services":0,"principals":0,"events":0,"accounts":0});
    assert_eq!(system.execute_json(r#"{"op":"status"}"#).unwrap(), expected);
    drop(system);
    assert!(System::open_bound(&file, false, "elsewhere").is_err());
    assert!(System::create_bound(&file, "home").is_err());
    let mut read = System::open_bound(&file, true, "home").unwrap();
    assert_eq!(read.execute_json(r#"{"op":"status"}"#).unwrap(), expected);
    assert!(matches!(
        read.execute_json(r#"{"op":"subscribe","id":"ui"}"#),
        Err(Error::Denied)
    ));
    assert!(matches!(read.claim_next(), Err(Error::Denied)));
}

#[test]
fn private_files_and_rollback_mode_only() {
    let folder = Folder::new();
    let file = folder.0.join("empty.db");
    let journal = folder.0.join("empty.db-journal");
    fs::write(&journal, b"orphan").unwrap();
    assert!(System::create(&file).is_err());
    assert!(!file.exists());
    fs::remove_file(journal).unwrap();
    drop(System::create(&file).unwrap());
    let alias = folder.0.join("alias");
    std::os::unix::fs::symlink(&file, &alias).unwrap();
    assert!(System::open(&alias, false).is_err());
    fs::remove_file(&alias).unwrap();
    fs::hard_link(&file, &alias).unwrap();
    assert!(System::open(&file, true).is_err());
    fs::remove_file(alias).unwrap();
    fs::set_permissions(&file, fs::Permissions::from_mode(0o644)).unwrap();
    assert!(System::open(&file, false).is_err());
    fs::set_permissions(&file, fs::Permissions::from_mode(0o600)).unwrap();
    Connection::open(&file)
        .unwrap()
        .execute_batch("PRAGMA journal_mode=WAL;")
        .unwrap();
    assert!(System::open(&file, true).is_err());
    assert_eq!(fs::read_dir(&folder.0).unwrap().count(), 1);
}

#[test]
fn reopening_preserves_other_connections_process_locks() {
    // A second connection in this process would only test SQLite's internal locks.
    // 同进程内再开连接只能验证 SQLite 的内部锁，需要独立进程竞争写锁。
    const PROBE: &str = "PAOS_TEST_CORE_WRITER_PROBE";
    if let Some(path) = std::env::var_os(PROBE) {
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE).unwrap();
        db.busy_timeout(Duration::ZERO).unwrap();
        match db.execute_batch("BEGIN IMMEDIATE") {
            Ok(()) => {
                db.execute_batch("ROLLBACK").unwrap();
                println!("PROBE_ACQUIRED");
            }
            Err(e) if e.sqlite_error_code() == Some(rusqlite::ErrorCode::DatabaseBusy) => {
                println!("PROBE_BUSY");
            }
            Err(e) => panic!("unexpected writer probe error: {e}"),
        }
        return;
    }
    let folder = Folder::new();
    let file = folder.0.join("lock.db");
    let probe = |expected: &str| {
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "system::tests::reopening_preserves_other_connections_process_locks",
                "--nocapture",
            ])
            .env(PROBE, &file)
            .output()
            .unwrap();
        assert!(
            output.status.success() && String::from_utf8_lossy(&output.stdout).contains(expected),
            "expected {expected}, got {output:?}"
        );
    };
    let writer = System::create(&file).unwrap();
    writer.db.execute_batch("BEGIN IMMEDIATE").unwrap();
    probe("PROBE_BUSY");
    drop(System::open(&file, true).unwrap());
    drop(System::open(&file, false).unwrap());
    probe("PROBE_BUSY");
    writer.db.execute_batch("ROLLBACK").unwrap();
    probe("PROBE_ACQUIRED");
}

#[test]
fn invalid_and_duplicate_fields_have_no_effect() {
    let mut core = System::memory().unwrap();
    for bad in [
        r#"{"op":"status","x":1}"#,
        r#"{"op":"status","op":"status"}"#,
        r#"{"op":"subscribe","id":"x","id":"y"}"#,
        r#"{"op":"enroll","id":"a","kind":"user","op":"retire"}"#,
        r#"{"op":"events","after":-1,"limit":10}"#,
        r#"{"op":"events","after":0,"limit":101}"#,
        r#"{"op":"events","after":false,"limit":1}"#,
        r#"{"op":"subscribe","id":"bad/id"}"#,
        r#"{"op":"subscribe","id":""}"#,
        r#"{"op":"status"}{}"#,
    ] {
        assert_eq!(core.execute_json(bad), Err(Error::Invalid), "{bad}");
    }
    assert_eq!(
        core.execute_json(&" ".repeat(MAX_REQUEST + 1)),
        Err(Error::Invalid)
    );
    assert_eq!(
        core.execute_json(r#"{"op":"status"}"#).unwrap()["events"],
        0
    );
}

#[test]
fn poll_replays_only_unacknowledged_events_across_reopen() {
    let folder = Folder::new();
    let file = folder.0.join("events.db");
    let mut sys = System::create(&file).unwrap();
    sys.execute_json(r#"{"op":"subscribe","id":"one"}"#)
        .unwrap();
    sys.execute_json(r#"{"op":"subscribe","id":"two"}"#)
        .unwrap();
    for subject in ["alice", "bob"] {
        sys.execute_json(&json!({"op":"enroll","kind":"user","id":subject}).to_string())
            .unwrap();
    }
    let poll = r#"{"op":"poll","id":"one","limit":1}"#;
    let page = sys.execute_json(poll).unwrap();
    assert_eq!(page["events"][0]["subject"], "alice");
    assert!(sys
        .execute_json(r#"{"op":"ack","id":"one","seq":2}"#)
        .is_err());
    drop(sys);
    let mut sys = System::open(&file, false).unwrap();
    assert_eq!(sys.execute_json(poll).unwrap(), page);
    sys.execute_json(r#"{"op":"ack","id":"one","seq":1}"#)
        .unwrap();
    assert_eq!(
        sys.execute_json(poll).unwrap()["events"][0]["subject"],
        "bob"
    );
    assert_eq!(
        sys.execute_json(r#"{"op":"poll","id":"two","limit":1}"#)
            .unwrap(),
        page
    );
}

#[test]
fn ignored_writes_cannot_acknowledge_publication() {
    let mut sys = System::memory().unwrap();
    sys.db
        .execute_batch(
            "CREATE TEMP TRIGGER skip BEFORE INSERT ON events BEGIN SELECT RAISE(IGNORE); END;",
        )
        .unwrap();
    assert!(sys
        .execute_json(r#"{"op":"enroll","kind":"user","id":"alice"}"#)
        .is_err());
    assert_eq!(
        sys.execute_json(r#"{"op":"status"}"#).unwrap()["principals"],
        0
    );
}
