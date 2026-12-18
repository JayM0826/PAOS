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
fn corrupt_queued_event_cannot_be_consumed_or_canceled() {
    let f = Fixture::new();
    damage(
        &f.active(),
        r#"UPDATE lifecycle_events SET payload_json='{"status":"canceled"}'
            WHERE event_type='run.created' AND correlation_id='run:other'"#,
    );
    let mut core = Core::open_existing(f.active()).unwrap();
    let before = core.status().unwrap();
    assert_eq!(core.cancel_local_run("run:other", 102), Err(Code::Internal));
    assert_eq!(
        core.invoke_local(
            &Request::demo("inv:next", "grant:test"),
            "run:other",
            DEMO_INSTANCE,
            "key:next",
            102
        ),
        Err(Code::Internal)
    );
    assert_eq!(core.status().unwrap(), before);
    drop(core);
    // Reopening also restored the append-only trigger. Repair the isolated
    // fixture under the same test-only conditions as the original mutation.
    damage(
        &f.active(),
        r#"UPDATE lifecycle_events SET payload_json='{"status":"queued"}' WHERE correlation_id='run:other'"#,
    );
    let mut core = Core::open_existing(f.active()).unwrap();
    core.invoke_local(
        &Request::demo("inv:next", "grant:test"),
        "run:other",
        DEMO_INSTANCE,
        "key:next",
        103,
    )
    .unwrap();
    assert_eq!(
        core.read_run_events("run:other", 6, 1).unwrap()["high_water"],
        7
    );
}

#[test]
fn corrupt_committed_event_blocks_replay_after_grant_checks() {
    let f = Fixture::new();
    damage(
        &f.active(),
        r#"UPDATE lifecycle_events SET correlation_id='inv:two'
            WHERE sequence=3 AND correlation_id='inv:one'"#,
    );
    let mut core = Core::open_existing(f.active()).unwrap();
    let request = Request::demo("inv:one", "grant:test");
    let before = core.status().unwrap();
    assert_eq!(core.invoke_demo(&request, 102), Err(Code::Internal));
    assert_eq!(core.status().unwrap(), before);
    core.revoke_demo_grant("grant:test", 103).unwrap();
    assert_eq!(core.invoke_demo(&request, 104), Err(Code::Revoked));
}

#[test]
fn changed_mock_receipt_cannot_be_returned_or_establish_snapshot_continuity() {
    for value in [
        r#"{"temperature":25.3,"unit":"celsius","simulated":false}"#,
        r#"{"temperature":25.3,"unit":"fahrenheit","simulated":true}"#,
        r#"{"temperature":-42,"unit":"celsius","simulated":true}"#,
        r#"{"temperature":25.3,"unit":"celsius","simulated":false,"simulated":true}"#,
    ] {
        let f = Fixture::new();
        let snapshot = f.snapshot();
        for path in [&f.active(), &snapshot] {
            assert_eq!(
                Connection::open(path)
                    .unwrap()
                    .execute(
                        "UPDATE invocations SET result_json=?1 WHERE id='inv:one'",
                        [value]
                    )
                    .unwrap(),
                1
            );
        }
        let mut core = Core::open_existing(f.active()).unwrap();
        let before = core.status().unwrap();
        assert_eq!(
            core.invoke_demo(&Request::demo("inv:one", "grant:test"), 102),
            Err(Code::Internal)
        );
        assert_eq!(core.status().unwrap(), before);
        drop(core);
        for path in [&f.active(), &snapshot] {
            assert_eq!(
                Core::read_run_history(path, "run:inv:one", 0, 1),
                Err(Code::Internal)
            );
        }
        assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
        let compare = Core::compare_snapshots(&snapshot, &snapshot).unwrap();
        assert_eq!(compare["continuous"], false);
        assert_eq!(compare["checks"]["completed_receipts"], false);
        let out = f.0.join("bad.db");
        assert_eq!(Core::create_snapshot(f.active(), &out), Err(Code::Internal));
        assert!(!out.exists());
    }
}

#[test]
fn snapshot_cannot_publish_if_source_or_storage_sanitization_was_skipped() {
    for reject in [
        "INSERT ON metadata WHEN NEW.key='snapshot.source_format'",
        "DELETE ON metadata WHEN OLD.key='storage.fixture'",
    ] {
        let f = Fixture::new();
        let conn = Connection::open(f.active()).unwrap();
        conn.execute_batch(&format!(
            "INSERT INTO metadata(key,value) VALUES('storage.fixture','local');
             CREATE TRIGGER skip_snapshot_metadata BEFORE {reject} BEGIN SELECT RAISE(IGNORE); END;"
        ))
        .unwrap();
        drop(conn);
        let output = f.0.join("bad-export.db");
        assert_eq!(
            Core::create_snapshot(f.active(), &output),
            Err(Code::Internal)
        );
        assert!(!output.exists());
        let conn = Connection::open(f.active()).unwrap();
        conn.execute_batch("DROP TRIGGER skip_snapshot_metadata")
            .unwrap();
        drop(conn);
        let snapshot = f.snapshot();
        let retained: bool = Connection::open(snapshot)
            .unwrap()
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM metadata WHERE key LIKE 'storage.%')",
                [],
                |r| r.get(0),
            )
            .unwrap();
        assert!(!retained);
    }
}

#[test]
fn route_owns_the_creation_correlation_even_for_identical_derived_run_ids() {
    for local in [false, true] {
        let f = Fixture::new();
        let mut core = Core::open_existing(f.active()).unwrap();
        let request = Request::demo("abc", "grant:test");
        let run = "run:abc";
        if local {
            core.prepare_local_run(run).unwrap();
        }
        let invoke = |core: &mut Core| {
            if local {
                core.invoke_local(&request, run, DEMO_INSTANCE, "key:abc", 102)
            } else {
                core.invoke_demo(&request, 102)
            }
        };
        assert!(!invoke(&mut core).unwrap().replayed);
        assert!(invoke(&mut core).unwrap().replayed);
        let page = core.read_run_events(run, 0, 3).unwrap();
        let source = page["source_id"].as_str().unwrap();
        let direct = page["events"][2]["correlation_id"].as_str().unwrap();
        assert_ne!(direct, run);
        assert_eq!(
            page["events"][0]["correlation_id"],
            if local { run } else { direct }
        );
        drop(core);
        let sql = format!(
            "UPDATE lifecycle_events SET correlation_id='{}' WHERE sequence=1 AND source_id='{source}'",
            if local { direct } else { run }
        );
        damage(&f.active(), &sql);
        f.assert_rejected(run, 7);
        let mut core = Core::open_existing(f.active()).unwrap();
        assert_eq!(invoke(&mut core), Err(Code::Internal));
    }
}

#[test]
fn lost_daemon_binding_does_not_convert_a_journaled_call_into_a_direct_replay() {
    let f = Fixture::new();
    let mut core = Core::open_existing(f.active()).unwrap();
    let request = Request::demo("abc", "grant:test");
    core.prepare_local_run("run:abc").unwrap();
    core.invoke_local(&request, "run:abc", DEMO_INSTANCE, "key:abc", 102)
        .unwrap();
    drop(core);
    let conn = Connection::open(f.active()).unwrap();
    assert_eq!(
        conn.execute(
            "DELETE FROM local_invocation_bindings WHERE invocation_id='abc'",
            []
        )
        .unwrap(),
        1
    );
    drop(conn);
    let mut core = Core::open_existing(f.active()).unwrap();
    let before = core.status().unwrap();
    assert_eq!(core.invoke_demo(&request, 103), Err(Code::Internal));
    assert_eq!(core.status().unwrap(), before);
    drop(core);
    f.assert_rejected("run:abc", 7);
}

#[test]
fn migrated_run_consumed_by_daemon_cannot_replay_directly_after_binding_loss() {
    for version in ["pilot-1", "pilot-2"] {
        let f = Fixture::new();
        let conn = Connection::open(f.active()).unwrap();
        conn.execute_batch(
            "PRAGMA foreign_keys=OFF; DROP TABLE lifecycle_events; DROP TABLE event_streams;",
        )
        .unwrap();
        conn.execute(
            "UPDATE metadata SET value=?1 WHERE key='version'",
            [version],
        )
        .unwrap();
        drop(conn);

        // The fixture prepared run:other before migration. Only the daemon
        // can consume it, even though the direct route derives the same ID.
        let mut core = Core::open_existing(f.active()).unwrap();
        let request = Request::demo("other", "grant:test");
        let run = "run:other";
        let invoke =
            |core: &mut Core| core.invoke_local(&request, run, DEMO_INSTANCE, "key:other", 102);
        assert!(!invoke(&mut core).unwrap().replayed);
        assert!(invoke(&mut core).unwrap().replayed);
        let page = core.read_run_events(run, 0, 1).unwrap();
        assert_eq!(page["history_complete"], false);
        assert_eq!(page["high_water"], 6);
        assert_eq!(core.invoke_demo(&request, 103), Err(Code::Conflict));
        drop(core);

        let snapshot = f.snapshot();
        for path in [f.active(), snapshot.clone()] {
            let conn = Connection::open(path).unwrap();
            assert_eq!(
                conn.execute(
                    "DELETE FROM local_invocation_bindings WHERE invocation_id='other'",
                    [],
                )
                .unwrap(),
                1
            );
        }
        let mut core = Core::open_existing(f.active()).unwrap();
        let before = core.status().unwrap();
        assert_eq!(core.invoke_demo(&request, 104), Err(Code::Internal));
        assert_eq!(core.status().unwrap(), before);
        drop(core);
        f.assert_rejected(run, 6);
        assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
        let comparison = Core::compare_snapshots(&snapshot, &snapshot).unwrap();
        assert_eq!(comparison["continuous"], false);
        assert_eq!(comparison["checks"]["replay_bindings"], false);
    }
}

#[test]
fn a_changed_daemon_instance_argument_digest_or_invalid_key_cannot_be_exported() {
    for changed in [
        "instance_id='instance:other'",
        "arguments_digest='sha256:bad'",
        "idempotency_key=''",
    ] {
        let f = Fixture::new();
        let mut core = Core::open_existing(f.active()).unwrap();
        let request = Request::demo("inv:later", "grant:test");
        core.invoke_local(&request, "run:other", DEMO_INSTANCE, "key:later", 102)
            .unwrap();
        drop(core);
        let snapshot = f.snapshot();
        for path in [&f.active(), &snapshot] {
            let conn = Connection::open(path).unwrap();
            assert_eq!(conn.execute(&format!("UPDATE local_invocation_bindings SET {changed} WHERE invocation_id='inv:later'"), []).unwrap(), 1);
        }
        f.assert_rejected("run:other", 7);
        assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
        let comparison = Core::compare_snapshots(&snapshot, &snapshot).unwrap();
        assert_eq!(comparison["continuous"], false);
        assert_eq!(comparison["checks"]["replay_bindings"], false);
    }
}

#[test]
fn legacy_label_must_not_hide_a_populated_journal_from_readers() {
    for version in ["pilot-1", "pilot-2"] {
        let f = Fixture::new();
        let mut core = Core::open_existing(f.active()).unwrap();
        let steps = [paos_core::LocalPlanStep {
            invocation_id: "inv:one".into(),
            grant_id: "grant:test".into(),
        }];
        core.bind_local_plan("plan:old", &steps, 102).unwrap();
        drop(core);
        let conn = Connection::open(f.active()).unwrap();
        assert_eq!(
            conn.execute(
                "UPDATE metadata SET value=?1 WHERE key='version'",
                [version]
            )
            .unwrap(),
            1
        );
        drop(conn);
        let read = || Core::read_run_history(f.active(), "run:inv:one", 0, 1);
        let plan = || Core::read_local_plan_status(f.active(), "plan:old");
        assert_eq!(read(), Err(Code::Internal));
        assert_eq!(plan(), Err(Code::Internal));
        assert_eq!(
            Core::read_task_center(f.active(), None),
            Err(Code::Internal)
        );
        // A real pre-journal file can still serve its committed history and
        // later migrate without inventing creation events.
        Connection::open(f.active())
            .unwrap()
            .execute_batch(
                "PRAGMA foreign_keys=OFF; DROP TABLE lifecycle_events; DROP TABLE event_streams;",
            )
            .unwrap();
        assert_eq!(read().unwrap()["source"], "active");
        assert_eq!(plan().unwrap()["confirmed_steps"], 1);
        let mut migrated = Core::open_existing(f.active()).unwrap();
        assert!(
            migrated
                .invoke_demo(&Request::demo("inv:one", "grant:test"), 103)
                .unwrap()
                .replayed
        );
        assert_eq!(
            migrated.read_run_events("run:inv:one", 0, 1).unwrap()["high_water"],
            0
        );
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
