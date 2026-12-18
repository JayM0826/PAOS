use paos_core::{Core, DEMO_INSTANCE};
use paos_types::{Code, Request};
use rusqlite::Connection;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let dir = std::env::temp_dir().join(format!(
            "paos-journal-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        std::fs::create_dir(&dir).unwrap();
        let mut core = Core::initialize_demo(dir.join("active.db")).unwrap();
        core.issue_demo_grant("grant:test", 100, 30, 3).unwrap();
        for id in ["inv:one", "inv:two"] {
            core.invoke_demo(&Request::demo(id, "grant:test"), 101)
                .unwrap();
        }
        core.prepare_local_run("run:other").unwrap();
        drop(core);
        Self(dir)
    }

    fn active(&self) -> PathBuf {
        self.0.join("active.db")
    }

    fn snapshot(&self) -> PathBuf {
        let snapshot = self.0.join("snapshot.db");
        Core::create_snapshot(self.active(), &snapshot).unwrap();
        Core::inspect_snapshot(&snapshot).unwrap();
        snapshot
    }

    fn assert_rejected(&self, run: &str, last: i64) {
        for after in [0, last - 1, last] {
            assert_eq!(
                Core::read_run_events_at(self.active(), run, after, 1),
                Err(Code::Internal),
                "cursor {after}"
            );
        }
        let output = self.0.join("bad-export.db");
        assert_eq!(
            Core::create_snapshot(self.active(), &output),
            Err(Code::Internal)
        );
        assert!(!output.exists());
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn damage(file: &Path, sql: &str) {
    let conn = Connection::open(file).unwrap();
    conn.execute_batch("DROP TRIGGER lifecycle_events_no_update")
        .unwrap();
    assert_eq!(conn.execute(sql, []).unwrap(), 1, "{sql}");
    let result: String = conn
        .query_row("PRAGMA integrity_check", [], |r| r.get(0))
        .unwrap();
    assert_eq!(result, "ok");
}

#[test]
fn reject_off_page_field_and_ownership_errors_without_blocking_other_runs() {
    for change in [
        r#"payload_json='{"invocation_id":"inv:two","invocation_id":"inv:one","status":"pending"}'"#,
        r#"payload_json='{"invocation_id":"inv:one","status":"pending","extra":"unexpected"}'"#,
        r#"payload_json='{"invocation_id":"inv:one","status":"authorized"}'"#,
        r#"payload_json='{"invocation_id":"inv:two","status":"pending"}',correlation_id='inv:two'"#,
        "correlation_id='inv:two'",
        "event_type='invocation.state_changed'",
        "id='event:' || lower(hex(zeroblob(32)))",
    ] {
        let fixture = Fixture::new();
        let snapshot = fixture.snapshot();
        let sql = format!(
            "UPDATE lifecycle_events SET {change} WHERE sequence=3 AND correlation_id='inv:one'"
        );
        damage(&fixture.active(), &sql);
        damage(&snapshot, &sql);
        fixture.assert_rejected("run:inv:one", 7);
        let other = Core::read_run_events_at(fixture.active(), "run:inv:two", 2, 1).unwrap();
        assert_eq!(other["events"][0]["payload"]["invocation_id"], "inv:two");
        assert_eq!(other["next_cursor"], 3);
        assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
        // Identical bad snapshots do not establish continuity.
        let result = Core::compare_snapshots(&snapshot, &snapshot);
        if change.starts_with("id=") {
            assert_eq!(result, Err(Code::Internal));
        } else {
            let result = result.unwrap();
            assert_eq!(result["continuous"], false);
            assert_eq!(result["checks"]["lifecycle_events"], false);
        }
    }
}

#[test]
fn reject_valid_foreign_key_to_the_wrong_run_and_disagreeing_terminal_state() {
    for sql in [
        "UPDATE invocations SET run_id='run:other' WHERE id='inv:one'",
        "UPDATE invocations SET actor_id='principal:demo-operator' WHERE id='inv:one'",
        "UPDATE runs SET status='canceled' WHERE id='run:inv:one'",
    ] {
        let fixture = Fixture::new();
        let snapshot = fixture.snapshot();
        damage(&fixture.active(), sql);
        damage(&snapshot, sql);
        fixture.assert_rejected("run:inv:one", 7);
        assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
        let result = Core::compare_snapshots(&snapshot, &snapshot).unwrap();
        assert_eq!(result["continuous"], false);
        assert_eq!(result["checks"]["run_lifecycle"], false);
    }
}

#[test]
fn migrated_empty_history_stays_readable_and_later_transitions_are_checked() {
    let fixture = Fixture::new();
    Connection::open(fixture.active())
        .unwrap()
        .execute_batch(
            "PRAGMA foreign_keys=OFF;
             DROP TABLE lifecycle_events;
             DROP TABLE event_streams;
             UPDATE metadata SET value='pilot-2' WHERE key='version';",
        )
        .unwrap();
    let mut core = Core::open_existing(fixture.active()).unwrap();
    let old = core.read_run_events("run:inv:one", 0, 1).unwrap();
    assert_eq!(old["history_complete"], false);
    assert_eq!(old["high_water"], 0);
    core.invoke_local(
        &Request::demo("inv:later", "grant:test"),
        "run:other",
        DEMO_INSTANCE,
        "key:later",
        102,
    )
    .unwrap();
    let page = core.read_run_events("run:other", 5, 1).unwrap();
    assert_eq!(page["history_complete"], false);
    assert_eq!(page["high_water"], 6);
    assert_eq!(page["events"][0]["payload"]["to"], "succeeded");
    drop(core);
    fixture.snapshot();
    damage(
        &fixture.active(),
        r#"UPDATE lifecycle_events SET payload_json='{"invocation_id":"inv:later","from":"pending","to":"dispatching"}' WHERE sequence=4"#,
    );
    fixture.assert_rejected("run:other", 6);
}
