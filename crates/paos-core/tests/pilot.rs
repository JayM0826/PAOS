use paos_core::{Core, DEMO_INSTANCE};
use paos_types::{Code, Request, DOMAIN};
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};

static NEXT: AtomicU64 = AtomicU64::new(0);

#[test]
fn named_plan_requires_a_contiguous_prefix_even_after_reopen() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::initialize_demo(&path).unwrap();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs() as i64;
    let plan = "plan:ordered";
    let requests = [
        Request::demo("inv:first", "grant:first"),
        Request::demo("inv:second", "grant:second"),
        Request::demo("inv:third", "grant:third"),
    ];
    let steps = requests.each_ref().map(|r| paos_core::LocalPlanStep {
        invocation_id: r.id.clone(),
        grant_id: r.grant_id.clone(),
    });
    core.bind_local_plan(plan, &steps, now).unwrap();
    for request in &requests[1..] {
        core.issue_demo_grant(&request.grant_id, now, 300, 1)
            .unwrap();
    }
    let reject_gap = |core: &mut Core, index: usize| {
        let before = core.status().unwrap();
        assert_eq!(
            core.invoke_local_plan_step_now(plan, index, &requests[index]),
            Err(Code::Conflict)
        );
        assert_eq!(core.status().unwrap(), before);
        assert_eq!(
            core.read_run_events(&format!("run:{}", requests[index].id), 0, 10),
            Err(Code::NotFound)
        );
    };
    reject_gap(&mut core, 1);
    assert_eq!(
        core.invoke_local_plan_step_now(plan, 0, &requests[0]),
        Err(Code::PermissionDenied)
    );
    reject_gap(&mut core, 1);
    core.issue_demo_grant("grant:first", now, 300, 1).unwrap();
    core.invoke_local_plan_step_now(plan, 0, &requests[0])
        .unwrap();
    drop(core);
    let mut core = Core::open_existing(&path).unwrap();
    reject_gap(&mut core, 2);
    assert_eq!(
        Core::read_local_plan_status(&path, plan).unwrap()["next_step"],
        2
    );
    for (index, request) in requests.iter().enumerate() {
        let result = core
            .invoke_local_plan_step_now(plan, index, request)
            .unwrap();
        assert_eq!(result.replayed, index == 0);
    }
    assert!(
        core.invoke_local_plan_step_now(plan, 2, &requests[2])
            .unwrap()
            .replayed
    );
    assert_eq!(core.status().unwrap()["consumed_calls"], 3);
    assert_eq!(
        Core::read_local_plan_status(&path, plan).unwrap()["confirmed_steps"],
        3
    );
}

#[cfg(not(target_os = "linux"))]
#[test]
fn imported_reserve_profile_cannot_fall_back_to_ordinary_writes() {
    let scratch = Scratch::new();
    let empty = scratch.0.join("empty-reserve.db");
    let reserved = rusqlite::Connection::open(&empty).unwrap();
    reserved
        .pragma_update(None, "application_id", 0x5041_4f52)
        .unwrap();
    drop(reserved);
    let untouched = std::fs::read(&empty).unwrap();
    assert!(matches!(
        Core::initialize_demo(&empty),
        Err(Code::Unsupported)
    ));
    assert_eq!(std::fs::read(&empty).unwrap(), untouched);
    let path = scratch.db();
    drop(Core::initialize_demo(&path).unwrap());
    let marker = path.with_file_name(format!(
        "{}.paos-storage",
        path.file_name().unwrap().to_str().unwrap()
    ));
    std::fs::write(&marker, b"incomplete").unwrap();
    assert!(matches!(Core::open_existing(&path), Err(Code::Unsupported)));
    std::fs::remove_file(marker).unwrap();
    let conn = rusqlite::Connection::open(&path).unwrap();
    conn.pragma_update(None, "application_id", 0x5041_4f52)
        .unwrap();
    assert!(matches!(Core::open_existing(&path), Err(Code::Unsupported)));
    conn.pragma_update(None, "application_id", 0).unwrap();
    conn.execute(
        "INSERT INTO metadata VALUES ('storage.mode','ext4-reserve-v1')",
        [],
    )
    .unwrap();
    drop(conn);
    let before = std::fs::read(&path).unwrap();
    assert!(matches!(Core::open_existing(&path), Err(Code::Unsupported)));
    assert_eq!(Core::storage_status(&path), Err(Code::Unsupported));
    assert_eq!(std::fs::read(&path).unwrap(), before);
}

struct Scratch(PathBuf);
impl Scratch {
    fn new() -> Self {
        let p = std::env::temp_dir().join(format!(
            "paos-test-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        std::fs::create_dir(&p).unwrap();
        Self(p)
    }
    fn db(&self) -> PathBuf {
        self.0.join("pilot.db")
    }
}
impl Drop for Scratch {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn initialized() -> Core {
    let mut core = Core::open(":memory:").unwrap();
    core.bootstrap_demo().unwrap();
    core
}

#[test]
fn task_center_bounds_runs_and_events_with_resumable_cursors() {
    let scratch = Scratch::new();
    let db = scratch.db();
    let mut core = Core::initialize_demo(&db).unwrap();
    for number in 0..=100 {
        core.prepare_local_run(&format!("run:{number:03}")).unwrap();
        core.bind_local_plan(
            &format!("plan:{number:03}"),
            &[paos_core::LocalPlanStep {
                invocation_id: "inv:center".into(),
                grant_id: "grant:center".into(),
            }],
            99,
        )
        .unwrap();
    }
    core.issue_demo_grant("grant:center", 100, 60, 1).unwrap();
    let request = Request::demo("inv:center", "grant:center");
    for _ in 0..=20 {
        core.invoke_local(&request, "run:000", DEMO_INSTANCE, "key:center", 101)
            .unwrap();
    }
    let first = Core::read_task_center(&db, None).unwrap();
    assert_eq!(first["source"], "active");
    let runs = first["runs"].as_array().unwrap();
    assert_eq!(runs.len(), 100);
    assert_eq!(first["next_cursor"], "run:099");
    let plans = first["plans"].as_array().unwrap();
    assert_eq!(plans.len(), 100);
    assert_eq!(plans[0]["plan_id"], "plan:000");
    assert_eq!(plans[0]["confirmed_steps"], 0);
    assert_eq!(plans[0]["next_step"], 1);
    assert_eq!(first["next_plan_cursor"], "plan:099");
    let events = runs[0]["events"].as_array().unwrap();
    assert_eq!(runs[0]["run_id"], "run:000");
    assert_eq!(events.len(), 20);
    assert_eq!(events[0]["action"], "invocation.authorize");
    assert_eq!(runs[0]["next_cursor"], events[19]["seq"]);

    let next = Core::read_task_center(&db, first["next_cursor"].as_str()).unwrap();
    let next_runs = next["runs"].as_array().unwrap();
    assert_eq!(next_runs.len(), 1);
    assert_eq!(next_runs[0]["run_id"], "run:100");
    assert!(next["next_cursor"].is_null());
    let plan_page =
        Core::read_task_center_page(&db, None, first["next_plan_cursor"].as_str()).unwrap();
    assert_eq!(plan_page["plans"].as_array().unwrap().len(), 1);
    assert_eq!(plan_page["plans"][0]["plan_id"], "plan:100");
    assert!(plan_page["next_plan_cursor"].is_null());
    assert_eq!(plan_page["next_cursor"], "run:099");
    assert_eq!(core.status().unwrap()["consumed_calls"], 1);
}

#[test]
fn snapshot_comparison_detects_independent_continuity_failures() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let source = scratch.db();
    let older = scratch.0.join("older.sqlite");
    let newer = scratch.0.join("newer.sqlite");
    let mut core = Core::initialize_demo(&source).unwrap();
    {
        let fixture = Connection::open(&source).unwrap();
        fixture
            .execute("UPDATE domains SET epoch=2,term=2", [])
            .unwrap();
    }
    core.issue_demo_grant("grant:z", 100, 60, 2).unwrap();
    core.prepare_local_run("run:z").unwrap();
    core.invoke_local(
        &Request::demo("inv:z", "grant:z"),
        "run:z",
        DEMO_INSTANCE,
        "key:z",
        101,
    )
    .unwrap();
    core.revoke_demo_grant("grant:z", 102).unwrap();
    core.prepare_local_run("run:queued").unwrap();
    core.prepare_local_run("run:canceled").unwrap();
    core.cancel_local_run("run:canceled", 103).unwrap();
    core.prepare_local_run("run:complete-later").unwrap();
    core.bind_local_plan(
        "plan:preserve",
        &[paos_core::LocalPlanStep {
            invocation_id: "inv:plan".into(),
            grant_id: "grant:plan".into(),
        }],
        103,
    )
    .unwrap();
    Core::create_snapshot(&source, &older).unwrap();
    // A new grant sorts before the established one and should be permitted.
    core.issue_demo_grant("grant:a", 104, 60, 1).unwrap();
    core.invoke_local(
        &Request::demo("inv:complete-later", "grant:a"),
        "run:complete-later",
        DEMO_INSTANCE,
        "key:complete-later",
        105,
    )
    .unwrap();
    Core::create_snapshot(&source, &newer).unwrap();
    let initial = std::fs::read(&newer).unwrap();

    let result = Core::compare_snapshots(&older, &newer).unwrap();
    assert_eq!(result["continuous"], true);
    assert_eq!(result["baseline_audit_watermark"], 6);
    assert_eq!(result["candidate_audit_watermark"], 9);
    assert_eq!(std::fs::read(&newer).unwrap(), initial);
    assert_eq!(
        Core::compare_snapshots(&newer, &older).unwrap()["continuous"],
        false
    );
    assert_eq!(
        Core::compare_snapshots(&newer, &source),
        Err(Code::VersionMismatch)
    );

    for (check, mutation) in [
        (
            "audit_prefix",
            "DROP TRIGGER audit_no_update; UPDATE audit SET timestamp=timestamp+1 WHERE seq=1",
        ),
        (
            "domain_epochs_and_terms",
            "UPDATE domains SET epoch=1,term=1",
        ),
        (
            "grant_quota_and_revocation",
            "UPDATE grants SET revoked=0,calls=0 WHERE id='grant:z'",
        ),
        (
            "completed_receipts",
            "UPDATE invocations SET result_json='{}' WHERE id='inv:z'",
        ),
        (
            "replay_bindings",
            "DELETE FROM local_invocation_bindings WHERE invocation_id='inv:z'",
        ),
        (
            "task_ownership",
            "UPDATE tasks SET owner_id='principal:demo-agent' WHERE id='task:demo'",
        ),
        (
            "run_lifecycle",
            "UPDATE runs SET status='queued' WHERE id='run:canceled'",
        ),
        (
            "local_plans",
            "DELETE FROM local_plans WHERE id='plan:preserve'",
        ),
        (
            "lifecycle_events",
            "DROP TRIGGER lifecycle_events_no_update;
             UPDATE lifecycle_events SET payload_json='{}' WHERE sequence=1",
        ),
    ] {
        let target = scratch.0.join(format!("{check}.sqlite"));
        std::fs::copy(&newer, &target).unwrap();
        {
            let fixture = Connection::open(&target).unwrap();
            fixture.execute_batch(mutation).unwrap();
        }
        let result = Core::compare_snapshots(&older, &target).unwrap();
        assert_eq!(result["continuous"], false, "{check} was not rejected");
        let checks = result["checks"].as_object().unwrap();
        assert_eq!(checks.len(), 11);
        for (name, pass) in checks {
            assert_eq!(
                *pass,
                name != check,
                "unexpected result for {name} after {check}"
            );
        }
    }

    let missing_run = scratch.0.join("missing-run.sqlite");
    std::fs::copy(&newer, &missing_run).unwrap();
    Connection::open(&missing_run)
        .unwrap()
        .execute("DELETE FROM runs WHERE id='run:queued'", [])
        .unwrap();
    let missing = Core::compare_snapshots(&older, &missing_run).unwrap();
    assert_eq!(missing["continuous"], false);
    assert_eq!(missing["checks"]["run_lifecycle"], false);
}

#[test]
fn snapshot_rejects_an_inconsistent_lifecycle_journal() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let source = scratch.db();
    let snapshot = scratch.0.join("broken-events.sqlite");
    let mut core = Core::initialize_demo(&source).unwrap();
    core.prepare_local_run("run:snapshot-events").unwrap();
    Core::create_snapshot(&source, &snapshot).unwrap();

    let missing_stream = scratch.0.join("missing-stream.sqlite");
    std::fs::copy(&snapshot, &missing_stream).unwrap();
    Connection::open(&missing_stream)
        .unwrap()
        .execute_batch(
            "DROP TRIGGER lifecycle_events_no_delete;
             DROP TRIGGER event_streams_no_delete;
             DELETE FROM lifecycle_events;
             DELETE FROM event_streams;",
        )
        .unwrap();
    assert_eq!(Core::inspect_snapshot(&missing_stream), Err(Code::Internal));

    let fixture = Connection::open(&snapshot).unwrap();
    fixture
        .execute_batch(
            "DROP TRIGGER event_streams_monotonic;
             UPDATE event_streams SET last_sequence=2;",
        )
        .unwrap();
    assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
}

#[test]
fn event_stream_identity_guard_repairs_existing_pilot3_schema() {
    use rusqlite::{params, Connection};

    let scratch = Scratch::new();
    let db = scratch.db();
    drop(Core::initialize_demo(&db).unwrap());

    let original_source = format!("run:{}", "1".repeat(64));
    let replacement_source = format!("run:{}", "2".repeat(64));
    {
        let connection = Connection::open(&db).unwrap();
        connection
            .execute(
                "INSERT INTO event_streams(domain_id,source_id,last_sequence,history_complete)
                 VALUES (?1,?2,0,0)",
                params![DOMAIN, original_source],
            )
            .unwrap();
        connection
            .execute_batch(
                "DROP TRIGGER event_streams_identity_guard;
                 DROP TRIGGER event_streams_monotonic;
                 CREATE TRIGGER event_streams_monotonic
                 BEFORE UPDATE ON event_streams
                 WHEN NEW.last_sequence <> OLD.last_sequence + 1
                   OR NEW.history_complete <> OLD.history_complete
                 BEGIN
                     SELECT RAISE(ABORT,'event stream metadata is monotonic');
                 END;",
            )
            .unwrap();
    }

    // Model a preview pilot-3 database created before the separate identity
    // trigger existed. Normal startup schema application must install it.
    drop(Core::open_existing(&db).unwrap());

    let connection = Connection::open(&db).unwrap();
    assert!(connection
        .execute(
            "UPDATE event_streams SET source_id=?1,last_sequence=last_sequence+1
             WHERE domain_id=?2 AND source_id=?3",
            params![replacement_source, DOMAIN, original_source],
        )
        .is_err());
    let (source_id, last_sequence): (String, i64) = connection
        .query_row(
            "SELECT source_id,last_sequence FROM event_streams WHERE domain_id=?1",
            [DOMAIN],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .unwrap();
    assert_eq!(source_id, original_source);
    assert_eq!(last_sequence, 0);
}

#[test]
fn snapshot_includes_committed_wal_and_ignores_an_in_progress_write() {
    use rusqlite::{Connection, OpenFlags, TransactionBehavior};

    let scratch = Scratch::new();
    let db = scratch.db();
    let exported = scratch.0.join("export.sqlite");
    let mut core = Core::initialize_demo(&db).unwrap();
    core.issue_demo_grant("grant:export", 100, 60, 2).unwrap();
    let receipt = core
        .invoke_demo(&Request::demo("req:export", "grant:export"), 101)
        .unwrap();
    core.revoke_demo_grant("grant:export", 102).unwrap();
    let baseline = core.status().unwrap();
    assert!(
        std::fs::metadata(scratch.0.join("pilot.db-wal"))
            .unwrap()
            .len()
            > 32
    );

    let mut writer = Connection::open(&db).unwrap();
    let tx = writer
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .unwrap();
    tx.execute("UPDATE grants SET revoked=0 WHERE id='grant:export'", [])
        .unwrap();

    let summary = Core::create_snapshot(&db, &exported).unwrap();
    assert_eq!(summary["status"], baseline);
    assert_eq!(summary["audit_watermark"], 4);
    assert_eq!(summary["status"]["revoked_grants"], 1);
    assert_eq!(summary["status"]["consumed_calls"], 1);
    let copy = Connection::open_with_flags(&exported, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    let result_json: String = copy
        .query_row(
            "SELECT result_json FROM invocations WHERE id='req:export'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&result_json).unwrap(),
        serde_json::to_value(receipt.result).unwrap()
    );
    let last_action: String = copy
        .query_row("SELECT action FROM audit WHERE seq=4", [], |row| row.get(0))
        .unwrap();
    assert_eq!(last_action, "grant.revoke");
    assert!(matches!(
        Core::open_existing(&exported),
        Err(Code::VersionMismatch)
    ));
    tx.rollback().unwrap();
    assert_eq!(core.status().unwrap(), baseline);
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(
            std::fs::metadata(exported).unwrap().permissions().mode() & 0o777,
            0o600
        );
    }
}

#[test]
fn audit_export_rejects_snapshot_integrity_failure_before_writing() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let source = scratch.db();
    let snapshot = scratch.0.join("corrupt.sqlite");
    Core::initialize_demo(&source).unwrap();
    Core::create_snapshot(&source, &snapshot).unwrap();

    {
        let fixture = Connection::open(&snapshot).unwrap();
        fixture
            .execute("CREATE INDEX snapshot_integrity_probe ON audit(action)", [])
            .unwrap();
        let audit_root: i64 = fixture
            .query_row(
                "SELECT rootpage FROM sqlite_schema WHERE name='audit'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        fixture.execute_batch("PRAGMA writable_schema=ON").unwrap();
        fixture
            .execute(
                "UPDATE sqlite_schema SET rootpage=?1 WHERE name='snapshot_integrity_probe'",
                [audit_root],
            )
            .unwrap();
    }

    assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
    let mut output = Vec::new();
    assert_eq!(
        Core::write_audit_export(&snapshot, &mut output),
        Err(Code::Internal)
    );
    assert!(output.is_empty());
}

#[test]
fn durable_replay_revoke_and_reopen() {
    let scratch = Scratch::new();
    let req = Request::demo("req:1", "grant:1");
    {
        let mut c = Core::open(scratch.db()).unwrap();
        c.bootstrap_demo().unwrap();
        c.issue_demo_grant("grant:1", 100, 60, 1).unwrap();
        let r = c.invoke_demo(&req, 101).unwrap();
        assert!(r.result.simulated);
        assert!(!r.replayed);
    }
    {
        let mut c = Core::open(scratch.db()).unwrap();
        c.bootstrap_demo().unwrap();
        let r = c.invoke_demo(&req, 102).unwrap();
        assert!(r.replayed);
        assert_eq!(c.status().unwrap()["consumed_calls"].as_i64(), Some(1));
        assert_eq!(
            c.status().unwrap()["completed_invocations"].as_i64(),
            Some(1)
        );
        assert_eq!(
            c.invoke_demo(&Request::demo("req:2", "grant:1"), 102),
            Err(Code::ResourceExhausted)
        );
        c.revoke_demo_grant("grant:1", 103).unwrap();
    }
    let mut c = Core::open(scratch.db()).unwrap();
    c.bootstrap_demo().unwrap();
    assert_eq!(c.invoke_demo(&req, 104), Err(Code::Revoked));
    assert_eq!(
        c.invoke_demo(&Request::demo("req:3", "grant:1"), 104),
        Err(Code::Revoked)
    );
    assert_eq!(
        c.issue_demo_grant("grant:1", 104, 60, 1),
        Err(Code::Conflict)
    );
    assert_eq!(
        c.status().unwrap()["completed_invocations"].as_i64(),
        Some(1)
    );
}

#[test]
fn deny_unknown_actor_domain_wrong_version_expiry_and_bad_input() {
    let mut c = initialized();
    c.issue_demo_grant("grant:1", 100, 10, 5).unwrap();
    assert_eq!(
        c.invoke_demo(&Request::demo("req:no", "grant:no"), 101),
        Err(Code::PermissionDenied)
    );
    let base = Request::demo("req:1", "grant:1");
    let mut q = base.clone();
    q.actor_id = "principal:impostor".into();
    assert_eq!(c.invoke_demo(&q, 101), Err(Code::Unauthenticated));
    let mut q = base.clone();
    q.domain_id = "domain:other".into();
    assert_eq!(c.invoke_demo(&q, 101), Err(Code::PermissionDenied));
    let mut q = base.clone();
    q.task_id = "task:other".into();
    assert_eq!(c.invoke_demo(&q, 101), Err(Code::PermissionDenied));
    let mut q = base.clone();
    q.capability_version = "2.0.0".into();
    assert_eq!(c.invoke_demo(&q, 101), Err(Code::VersionMismatch));
    let mut q = base.clone();
    q.unit = "fahrenheit".into();
    assert_eq!(c.invoke_demo(&q, 101), Err(Code::InvalidArgument));
    assert_eq!(c.invoke_demo(&base, 99), Err(Code::Expired));
    assert_eq!(c.invoke_demo(&base, 110), Err(Code::Expired));
    assert_eq!(c.status().unwrap()["consumed_calls"].as_i64(), Some(0));
    assert_eq!(
        c.status().unwrap()["completed_invocations"].as_i64(),
        Some(0)
    );
    assert_eq!(c.invoke_demo(&base, 109).unwrap().result.temperature, 25.3);
}

#[test]
fn same_request_id_different_grant_conflicts() {
    let mut c = initialized();
    c.issue_demo_grant("grant:a", 100, 60, 1).unwrap();
    c.issue_demo_grant("grant:b", 100, 60, 1).unwrap();
    c.invoke_demo(&Request::demo("req:1", "grant:a"), 101)
        .unwrap();
    assert_eq!(
        c.invoke_demo(&Request::demo("req:1", "grant:b"), 102),
        Err(Code::Conflict)
    );
    assert_eq!(c.status().unwrap()["consumed_calls"].as_i64(), Some(1));
}

#[test]
fn stale_epoch_and_inactive_membership_rejected() {
    let scratch = Scratch::new();
    {
        let mut c = Core::open(scratch.db()).unwrap();
        c.bootstrap_demo().unwrap();
        c.issue_demo_grant("grant:1", 100, 60, 2).unwrap();
    }
    let sql = rusqlite::Connection::open(scratch.db()).unwrap();
    sql.execute("UPDATE domains SET epoch=epoch+1", []).unwrap();
    let mut c = Core::open(scratch.db()).unwrap();
    assert_eq!(
        c.invoke_demo(&Request::demo("req:1", "grant:1"), 101),
        Err(Code::StaleEpoch)
    );
    c.issue_demo_grant("grant:2", 101, 60, 1).unwrap();
    sql.execute(
        "UPDATE memberships SET active=0 WHERE principal_id='principal:demo-agent'",
        [],
    )
    .unwrap();
    assert_eq!(
        c.invoke_demo(&Request::demo("req:2", "grant:2"), 102),
        Err(Code::PermissionDenied)
    );
}

#[test]
fn invalid_grant_bounds_and_unbootstrapped_denied() {
    let mut c = Core::open(":memory:").unwrap();
    assert_eq!(
        c.issue_demo_grant("grant:x", 100, 60, 1),
        Err(Code::PermissionDenied)
    );
    c.bootstrap_demo().unwrap();
    for (ttl, max) in [(0, 1), (3601, 1), (1, 0), (1, 101)] {
        assert_eq!(
            c.issue_demo_grant("grant:x", 100, ttl, max),
            Err(Code::InvalidArgument)
        );
    }
    assert_eq!(
        c.issue_demo_grant("grant:x", i64::MAX, 60, 1),
        Err(Code::InvalidArgument)
    );
}

#[test]
fn grant_issue_and_revoke_denials_are_audited_without_mutation() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::initialize_demo(&path).unwrap();
    core.issue_demo_grant("grant:tracked", 100, 60, 1).unwrap();

    assert_eq!(
        core.issue_demo_grant("grant:tracked", 101, 60, 1),
        Err(Code::Conflict)
    );
    assert_eq!(
        core.revoke_demo_grant("grant:missing", 102),
        Err(Code::NotFound)
    );

    let sql = rusqlite::Connection::open(&path).unwrap();
    sql.execute(
        "UPDATE memberships SET active=0 WHERE principal_id=?1",
        [paos_types::ISSUER],
    )
    .unwrap();
    assert_eq!(
        core.revoke_demo_grant("grant:tracked", 103),
        Err(Code::PermissionDenied)
    );
    assert_eq!(
        core.issue_demo_grant("grant:after-disable", 104, 60, 1),
        Err(Code::PermissionDenied)
    );

    let status = core.status().unwrap();
    assert_eq!(status["grants"], 1);
    assert_eq!(status["revoked_grants"], 0);
    let events = Core::read_audit_page(&path, 0, 10).unwrap();
    let events = events["events"].as_array().unwrap();
    assert_eq!(events.len(), 5);
    let observed: Vec<_> = events
        .iter()
        .map(|event| {
            (
                event["request_id"].as_str().unwrap(),
                event["action"].as_str().unwrap(),
                event["outcome"].as_str().unwrap(),
            )
        })
        .collect();
    assert_eq!(
        observed,
        [
            ("grant:tracked", "grant.issue", "ALLOW"),
            ("grant:tracked", "grant.issue", "CONFLICT"),
            ("grant:missing", "grant.revoke", "NOT_FOUND"),
            ("grant:tracked", "grant.revoke", "PERMISSION_DENIED"),
            ("grant:after-disable", "grant.issue", "PERMISSION_DENIED"),
        ]
    );
}

#[test]
fn concurrent_first_open_yields_a_usable_database() {
    for attempt in 1..=8 {
        let scratch = Scratch::new();
        let path = scratch.db();
        let start = std::sync::Barrier::new(2);

        let [first, second] = std::thread::scope(|scope| {
            [(), ()]
                .map(|_| {
                    scope.spawn(|| {
                        start.wait();
                        Core::initialize_demo(&path)
                    })
                })
                .map(|handle| handle.join().unwrap())
        });

        let mut first = first.unwrap_or_else(|code| {
            panic!("first connection failed on attempt {attempt}: {code:?}")
        });
        let mut second = second.unwrap_or_else(|code| {
            panic!("second connection failed on attempt {attempt}: {code:?}")
        });
        second
            .issue_demo_grant("grant:startup", 100, 60, 1)
            .unwrap();
        assert!(
            first
                .invoke_demo(&Request::demo("req:startup", "grant:startup"), 101)
                .unwrap()
                .result
                .simulated
        );
        assert_eq!(second.status().unwrap()["consumed_calls"].as_i64(), Some(1));
    }
}

#[test]
fn concurrent_duplicates_use_one_quota() {
    let scratch = Scratch::new();
    {
        let mut c = Core::open(scratch.db()).unwrap();
        c.bootstrap_demo().unwrap();
        c.issue_demo_grant("grant:concurrent", 100, 60, 1).unwrap();
    }
    let handles: Vec<_> = (0..2)
        .map(|_| {
            let path = scratch.db();
            std::thread::spawn(move || {
                let mut c = Core::open(path).unwrap();
                c.invoke_demo(&Request::demo("req:one", "grant:concurrent"), 101)
                    .unwrap()
                    .replayed
            })
        })
        .collect();
    let replays = handles
        .into_iter()
        .map(|h| h.join().unwrap())
        .filter(|v| *v)
        .count();
    assert_eq!(replays, 1);
    assert_eq!(
        Core::open(scratch.db()).unwrap().status().unwrap()["consumed_calls"].as_i64(),
        Some(1)
    );
}

#[test]
fn replay_and_revocation_follow_committed_audit_order() {
    enum Schedule {
        ReplayFirst,
        RevokeFirst,
        Contended,
    }

    for schedule in [
        Schedule::ReplayFirst,
        Schedule::RevokeFirst,
        Schedule::Contended,
    ] {
        let scratch = Scratch::new();
        let path = scratch.db();
        let request = Request::demo("req:replay", "grant:replay");
        let mut replayer = Core::open(&path).unwrap();
        replayer.bootstrap_demo().unwrap();
        replayer
            .issue_demo_grant(&request.grant_id, 100, 60, 1)
            .unwrap();
        let mut original = replayer.invoke_demo(&request, 101).unwrap();
        assert!(!original.replayed);
        original.replayed = true;

        let before = Core::read_audit_page(&path, 0, 10).unwrap();
        let cursor = before["events"].as_array().unwrap().last().unwrap()["seq"]
            .as_i64()
            .unwrap();
        let mut revoker = Core::open(&path).unwrap();

        // Use the same timestamp so the committed sequence establishes the order.
        let result = match schedule {
            Schedule::ReplayFirst => {
                let result = replayer.invoke_demo(&request, 102);
                revoker.revoke_demo_grant(&request.grant_id, 102).unwrap();
                assert!(result.is_ok());
                result
            }
            Schedule::RevokeFirst => {
                revoker.revoke_demo_grant(&request.grant_id, 102).unwrap();
                let result = replayer.invoke_demo(&request, 102);
                assert_eq!(result, Err(Code::Revoked));
                result
            }
            Schedule::Contended => {
                let ready = std::sync::Barrier::new(2);
                std::thread::scope(|scope| {
                    let replay = scope.spawn(|| {
                        ready.wait();
                        replayer.invoke_demo(&request, 102)
                    });
                    let revoke = scope.spawn(|| {
                        ready.wait();
                        revoker.revoke_demo_grant(&request.grant_id, 102)
                    });
                    revoke.join().unwrap().unwrap();
                    replay.join().unwrap()
                })
            }
        };

        drop(replayer);
        drop(revoker);
        let report = Core::read_audit_page(&path, cursor, 10).unwrap();
        let events = report["events"].as_array().unwrap();
        let observed = events
            .iter()
            .map(|event| {
                (
                    event["request_id"].as_str().unwrap(),
                    event["action"].as_str().unwrap(),
                    event["outcome"].as_str().unwrap(),
                )
            })
            .collect::<Vec<_>>();
        let revocation = (request.grant_id.as_str(), "grant.revoke", "ALLOW");
        let expected = match result {
            Ok(receipt) => {
                assert_eq!(receipt, original);
                [
                    (request.id.as_str(), "invocation.replay", "ALLOW"),
                    revocation,
                ]
            }
            Err(Code::Revoked) => [
                revocation,
                (request.id.as_str(), "invocation.deny", "REVOKED"),
            ],
            Err(code) => panic!("unexpected replay result: {code:?}"),
        };
        assert_eq!(observed, expected);
        let first = events[0]["seq"].as_i64().unwrap();
        let second = events[1]["seq"].as_i64().unwrap();
        assert!(cursor < first && first < second);

        let mut reopened = Core::open(&path).unwrap();
        let status = reopened.status().unwrap();
        assert_eq!(status["consumed_calls"], 1);
        assert_eq!(status["runs"], 1);
        assert_eq!(status["completed_invocations"], 1);
        assert_eq!(status["revoked_grants"], 1);
        assert_eq!(reopened.invoke_demo(&request, 103), Err(Code::Revoked));
        let new_request = Request::demo("req:after-revoke", &request.grant_id);
        assert_eq!(reopened.invoke_demo(&new_request, 103), Err(Code::Revoked));
    }
}

#[test]
fn read_status_keeps_counters_consistent_across_invocation_commits() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let mut writer = Core::open(&path).unwrap();
    writer.bootstrap_demo().unwrap();
    let calls = 32;
    writer
        .issue_demo_grant("grant:snapshot", 100, 60, calls)
        .unwrap();
    let ready = std::sync::Barrier::new(2);

    std::thread::scope(|scope| {
        let commits = scope.spawn(|| {
            ready.wait();
            for id in 0..calls {
                let request = Request::demo(&format!("req:snapshot-{id}"), "grant:snapshot");
                writer.invoke_demo(&request, 101).unwrap();
            }
        });
        ready.wait();
        for _ in 0..64 {
            let status = Core::read_status(&path).unwrap();
            let consumed = status["consumed_calls"].as_i64().unwrap();
            assert_eq!(status["runs"], consumed);
            assert_eq!(status["completed_invocations"], consumed);
        }
        commits.join().unwrap();
    });

    let final_status = Core::read_status(&path).unwrap();
    assert_eq!(final_status["consumed_calls"], calls);
    assert_eq!(final_status["runs"], calls);
    assert_eq!(final_status["completed_invocations"], calls);
}

#[test]
fn failed_receipt_write_rolls_back_and_allows_retry() {
    let scratch = Scratch::new();
    let mut core = Core::open(scratch.db()).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant("grant:retry", 100, 60, 1).unwrap();
    let request = Request::demo("req:retry", "grant:retry");

    let sql = rusqlite::Connection::open(scratch.db()).unwrap();
    sql.execute_batch(
        "CREATE TRIGGER fail_receipt BEFORE UPDATE OF status ON invocations
         WHEN NEW.status = 'succeeded'
         BEGIN SELECT RAISE(ABORT, 'simulated receipt write failure'); END;",
    )
    .unwrap();

    let before = core.status().unwrap();
    assert_eq!(core.invoke_demo(&request, 101), Err(Code::Internal));
    drop(core);
    let mut core = Core::open(scratch.db()).unwrap();
    assert_eq!(core.status().unwrap(), before);
    let invocations: i64 = sql
        .query_row("SELECT count(*) FROM invocations", [], |row| row.get(0))
        .unwrap();
    assert_eq!(invocations, 0);

    sql.execute_batch("DROP TRIGGER fail_receipt;").unwrap();
    let receipt = core.invoke_demo(&request, 102).unwrap();
    assert!(!receipt.replayed);
    assert_eq!(core.status().unwrap()["consumed_calls"].as_i64(), Some(1));
    assert_eq!(
        core.status().unwrap()["completed_invocations"].as_i64(),
        Some(1)
    );
}

#[test]
fn foreign_database_is_not_adopted_or_moved_to_wal() {
    for schema in [
        "CREATE TABLE unrelated (x INTEGER);",
        "CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
         INSERT INTO metadata VALUES ('version', 'unrelated');",
        "CREATE VIEW unrelated AS SELECT 1 AS x;",
    ] {
        let scratch = Scratch::new();
        let sql = rusqlite::Connection::open(scratch.db()).unwrap();
        sql.execute_batch(schema).unwrap();
        drop(sql);

        assert!(matches!(
            Core::open(scratch.db()),
            Err(Code::VersionMismatch)
        ));

        let sql = rusqlite::Connection::open(scratch.db()).unwrap();
        let mode: String = sql
            .query_row("PRAGMA journal_mode", [], |row| row.get(0))
            .unwrap();
        assert_eq!(mode, "delete");
        let count: i64 = sql
            .query_row(
                "SELECT count(*) FROM sqlite_master WHERE name='domains'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(count, 0);
    }
}

#[test]
fn discovery_only_reports_the_active_fixture_capability() {
    let scratch = Scratch::new();
    let mut core = Core::open(scratch.db()).unwrap();
    let empty = serde_json::json!({"mode": "LOCAL_SIMULATION_ONLY", "capabilities": []});
    assert_eq!(Core::discover(scratch.db()).unwrap(), empty);

    core.bootstrap_demo().unwrap();
    let status = core.status().unwrap();
    let expected = serde_json::json!({
        "mode": "LOCAL_SIMULATION_ONLY",
        "capabilities": [{
            "domain_id": "domain:demo",
            "capability_id": "cap:mock-temperature",
            "provider_id": "principal:mock-sensor",
            "version": "1.0.0",
        }],
    });
    assert_eq!(Core::discover(scratch.db()).unwrap(), expected);

    let sql = rusqlite::Connection::open(scratch.db()).unwrap();
    for (change, restore) in [
        (
            "UPDATE capabilities SET enabled=0",
            "UPDATE capabilities SET enabled=1",
        ),
        ("UPDATE domains SET active=0", "UPDATE domains SET active=1"),
        (
            "UPDATE principals SET active=0 WHERE id='principal:mock-sensor'",
            "UPDATE principals SET active=1 WHERE id='principal:mock-sensor'",
        ),
        (
            "UPDATE memberships SET active=0 WHERE principal_id='principal:mock-sensor'",
            "UPDATE memberships SET active=1 WHERE principal_id='principal:mock-sensor'",
        ),
        (
            "UPDATE capabilities SET version='2.0.0'",
            "UPDATE capabilities SET version='1.0.0'",
        ),
        (
            "UPDATE capabilities SET provider_id='principal:demo-agent'",
            "UPDATE capabilities SET provider_id='principal:mock-sensor'",
        ),
    ] {
        sql.execute_batch(change).unwrap();
        assert_eq!(Core::discover(scratch.db()).unwrap(), empty, "{change}");
        sql.execute_batch(restore).unwrap();
    }
    assert_eq!(Core::discover(scratch.db()).unwrap(), expected);
    assert_eq!(core.status().unwrap(), status);
    assert_eq!(
        core.invoke_demo(&Request::demo("req:discover", "grant:absent"), 100),
        Err(Code::PermissionDenied)
    );
}

#[test]
fn discovery_leaves_empty_and_foreign_databases_unchanged() {
    for schema in [
        "",
        "CREATE TABLE unrelated (x INTEGER); INSERT INTO unrelated VALUES (17);",
    ] {
        let scratch = Scratch::new();
        let path = scratch.db();
        std::fs::File::create(&path).unwrap();
        if !schema.is_empty() {
            let sql = rusqlite::Connection::open(&path).unwrap();
            sql.execute_batch(schema).unwrap();
        }
        let original = std::fs::read(&path).unwrap();
        assert_eq!(Core::discover(&path), Err(Code::VersionMismatch));
        assert_eq!(std::fs::read(path).unwrap(), original);
    }
}

#[test]
fn local_mock_requires_preprovisioned_run_and_replays_after_reopen() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let request = Request::demo("req:local", "grant:local");
    let run = "run:local";
    let key = "key:local";

    let mut core = Core::open(&path).unwrap();
    assert_eq!(core.prepare_local_run(run), Err(Code::PermissionDenied));
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant(&request.grant_id, 100, 30, 1)
        .unwrap();
    assert_eq!(
        core.invoke_local(&request, run, DEMO_INSTANCE, key, 101),
        Err(Code::PermissionDenied)
    );
    assert_eq!(core.status().unwrap()["consumed_calls"], 0);
    core.prepare_local_run(run).unwrap();
    let queued = Core::read_run_status(&path, run).unwrap();
    assert_eq!(queued["run_status"], "queued");
    assert!(queued["invocation_id"].is_null());
    assert!(queued["invocation_status"].is_null());
    assert_eq!(core.prepare_local_run(run), Err(Code::Conflict));
    assert_eq!(
        core.invoke_local(&request, run, "instance:different", key, 101),
        Err(Code::PermissionDenied)
    );
    let first = core
        .invoke_local(&request, run, DEMO_INSTANCE, key, 101)
        .unwrap();
    assert_eq!(first.run_id, run);
    assert_eq!(first.invocation_id, request.id);
    assert!(first.result.simulated && !first.replayed);
    drop(core);

    let committed = Core::read_run_status(&path, run).unwrap();
    assert_eq!(committed["run_status"], "succeeded");
    assert_eq!(committed["invocation_id"], request.id);
    assert_eq!(committed["invocation_status"], "succeeded");
    let mut core = Core::open(&path).unwrap();
    let replay = core
        .invoke_local(&request, run, DEMO_INSTANCE, key, 102)
        .unwrap();
    assert!(replay.replayed);
    assert_eq!(replay.result, first.result);
    assert_eq!(replay.invocation_id, first.invocation_id);
    assert_eq!(replay.run_id, first.run_id);
    assert_eq!(
        core.invoke_local(&request, run, DEMO_INSTANCE, key, 130),
        Err(Code::Expired)
    );
    core.revoke_demo_grant(&request.grant_id, 103).unwrap();
    assert_eq!(
        core.invoke_local(&request, run, DEMO_INSTANCE, key, 104),
        Err(Code::Revoked)
    );
    let status = core.status().unwrap();
    assert_eq!(status["runs"], 1);
    assert_eq!(status["consumed_calls"], 1);
    assert_eq!(status["completed_invocations"], 1);
}

#[test]
fn damaged_journal_blocks_both_cancel_and_dispatch_without_committing_changes() {
    use rusqlite::Connection;

    let run = "run:damaged";
    let request = Request::demo("inv:damaged", "grant:damaged");
    for (name, damage) in [
        ("ahead", "UPDATE event_streams SET last_sequence=2"),
        (
            "missing",
            "PRAGMA foreign_keys=OFF;
             DROP TRIGGER event_streams_no_delete;
             DELETE FROM event_streams",
        ),
        (
            "misplaced",
            "UPDATE event_streams SET last_sequence=2;
             INSERT INTO lifecycle_events
             SELECT printf('event:%064d',2),domain_id,source_id,2,event_type,
                    occurred_at,correlation_id,payload_json FROM lifecycle_events WHERE sequence=1;
             DROP TRIGGER lifecycle_events_no_update;
             UPDATE lifecycle_events SET event_type='run.state_changed' WHERE sequence=1",
        ),
        (
            "fractional",
            // Count, minimum and maximum still agree with the head.
            "UPDATE event_streams SET last_sequence=2;
             UPDATE event_streams SET last_sequence=3;
             DROP TRIGGER lifecycle_events_sequence_guard;
             WITH extra(n) AS (VALUES (1.5),(3))
             INSERT INTO lifecycle_events
             SELECT printf('event:%064d',n),domain_id,source_id,n,'run.state_changed',
                    occurred_at,correlation_id,payload_json FROM lifecycle_events,extra
             WHERE sequence=1",
        ),
    ] {
        let scratch = Scratch::new();
        let path = scratch.db();
        let mut core = Core::initialize_demo(&path).unwrap();
        core.issue_demo_grant(&request.grant_id, 100, 30, 1)
            .unwrap();
        core.prepare_local_run(run).unwrap();
        let fixture = Connection::open(&path).unwrap();
        fixture.execute_batch(damage).unwrap();
        let version = || {
            fixture
                .query_row("PRAGMA data_version", [], |r| r.get::<_, i64>(0))
                .unwrap()
        };
        let before = version();
        assert_eq!(
            core.read_run_events(run, 0, 1),
            Err(Code::Internal),
            "{name}"
        );
        assert_eq!(
            core.cancel_local_run(run, 101),
            Err(Code::Internal),
            "{name}"
        );
        assert_eq!(
            core.invoke_local(&request, run, DEMO_INSTANCE, "key:damaged", 102),
            Err(Code::Internal),
            "{name}"
        );
        assert_eq!(version(), before, "{name} committed changes");
        assert_eq!(
            Core::read_run_status(&path, run).unwrap()["run_status"],
            "queued"
        );
        assert_eq!(core.status().unwrap()["consumed_calls"], 0);
    }
}

#[test]
fn new_run_and_legacy_migration_do_not_adopt_an_orphaned_event() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let path = scratch.db();
    let run = "run:orphan";
    let mut core = Core::initialize_demo(&path).unwrap();
    core.issue_demo_grant("grant:orphan", 100, 30, 1).unwrap();
    core.prepare_local_run(run).unwrap();
    core.cancel_local_run(run, 101).unwrap();
    let fixture = Connection::open(&path).unwrap();
    // Leave sequence two behind so inserting sequence one would not collide.
    fixture
        .execute_batch(
            "PRAGMA foreign_keys=OFF;
             DROP TRIGGER lifecycle_events_no_delete;
             DROP TRIGGER event_streams_no_delete;
             DELETE FROM lifecycle_events WHERE sequence=1;
             DELETE FROM event_streams;
             DELETE FROM runs;",
        )
        .unwrap();
    let before = core.status().unwrap();
    assert_eq!(core.prepare_local_run(run), Err(Code::Internal));
    assert_eq!(
        core.invoke_demo(&Request::demo("orphan", "grant:orphan"), 102),
        Err(Code::Internal)
    );
    assert_eq!(core.status().unwrap(), before);
    drop(core);
    fixture
        .execute(
            "UPDATE metadata SET value='pilot-2' WHERE key='version'",
            [],
        )
        .unwrap();
    assert!(matches!(Core::open_existing(&path), Err(Code::Internal)));
    let unchanged: bool = fixture
        .query_row(
            "SELECT value='pilot-2' AND NOT EXISTS(SELECT 1 FROM event_streams)
               AND (SELECT count(*) FROM lifecycle_events WHERE sequence=2)=1
             FROM metadata WHERE key='version'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    assert!(unchanged);
}

#[test]
fn skipped_plan_mutations_cannot_publish_success_audits() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::initialize_demo(&path).unwrap();
    let sql = rusqlite::Connection::open(&path).unwrap();
    let id = "plan:record";
    let steps = [paos_core::LocalPlanStep {
        invocation_id: "inv:record".into(),
        grant_id: "grant:record".into(),
    }];
    for (index, operation) in ["INSERT", "UPDATE"].into_iter().enumerate() {
        let change = |core: &mut Core| {
            if index == 0 {
                core.bind_local_plan(id, &steps, 100)
            } else {
                core.cancel_local_plan(id, 101)
            }
        };
        let before = Core::read_audit_page(&path, 0, 10).unwrap();
        sql.execute_batch(&format!(
            "CREATE TRIGGER skip_plan BEFORE {operation} ON local_plans
             BEGIN SELECT RAISE(IGNORE); END;"
        ))
        .unwrap();
        assert_eq!(change(&mut core), Err(Code::Internal), "{operation}");
        assert_eq!(Core::read_audit_page(&path, 0, 10).unwrap(), before);
        drop(core);
        core = Core::open_existing(&path).unwrap();
        if index == 0 {
            assert!(matches!(core.load_local_plan(id), Err(Code::NotFound)));
        } else {
            assert!(core.load_local_plan(id).unwrap() == steps);
        }
        sql.execute_batch("DROP TRIGGER skip_plan").unwrap();
        change(&mut core).unwrap();
        change(&mut core).unwrap();
    }
    let page = Core::read_audit_page(&path, 0, 10).unwrap();
    let events = page["events"].as_array().unwrap();
    assert_eq!(events.len(), 2);
    assert_eq!(events[0]["action"], "plan.bind");
    assert_eq!(events[1]["action"], "plan.cancel");
}

#[test]
fn skipped_version_update_rolls_back_the_entire_migration() {
    for (version, stop_at) in [
        ("pilot-1", "pilot-2"),
        ("pilot-1", "pilot-3"),
        ("pilot-2", "pilot-3"),
    ] {
        let scratch = Scratch::new();
        let path = scratch.db();
        let mut core = Core::initialize_demo(&path).unwrap();
        core.prepare_local_run("run:migration").unwrap();
        drop(core);
        let sql = rusqlite::Connection::open(&path).unwrap();
        sql.execute_batch(&format!(
            "DROP TABLE lifecycle_events;
             DROP TABLE event_streams;
             UPDATE metadata SET value='{version}' WHERE key='version';
             CREATE TRIGGER skip_version BEFORE UPDATE ON metadata
             WHEN NEW.key='version' AND NEW.value='{stop_at}'
             BEGIN SELECT RAISE(IGNORE); END;"
        ))
        .unwrap();
        assert!(
            matches!(Core::open_existing(&path), Err(Code::Internal)),
            "{version} at {stop_at}"
        );
        let unchanged: bool = sql
            .query_row(
                "SELECT value=?1 AND NOT EXISTS(SELECT 1 FROM sqlite_schema
             WHERE name IN ('event_streams','lifecycle_events'))
             FROM metadata WHERE key='version'",
                [version],
                |row| row.get(0),
            )
            .unwrap();
        assert!(unchanged);
        sql.execute_batch("DROP TRIGGER skip_version").unwrap();
        let mut reopened = Core::open_existing(&path).unwrap();
        let page = reopened.read_run_events("run:migration", 0, 10).unwrap();
        assert_eq!(page["history_complete"], false);
        assert_eq!(page["high_water"], 0);
    }
}

#[test]
fn skipped_final_event_or_audit_rolls_back_the_local_operation() {
    use paos_core::LocalTransportRejection;
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::initialize_demo(&path).unwrap();
    let run = "run:skipped";
    let request = Request::demo("inv:skipped", "grant:skipped");
    core.issue_demo_grant(&request.grant_id, 100, 30, 1)
        .unwrap();
    core.prepare_local_run(run).unwrap();
    let fixture = Connection::open(&path).unwrap();
    let before = core.status().unwrap();
    let history = core.read_run_events(run, 0, 10).unwrap();
    let invoke =
        |core: &mut Core| core.invoke_local(&request, run, DEMO_INSTANCE, "key:skipped", 101);

    // Skip the final event of each operation, where no subsequent append
    // would catch a missing row. Also skip the final audit after dispatch.
    for (target, cancel) in [
        ("local_invocation_bindings", false),
        ("invocations", false),
        ("lifecycle_events WHEN NEW.sequence=2", true),
        ("lifecycle_events WHEN NEW.sequence=7", false),
        ("audit WHEN NEW.action='invocation.complete'", false),
    ] {
        fixture
            .execute_batch(&format!(
                "CREATE TRIGGER skip_log BEFORE INSERT ON {target}
                 BEGIN SELECT RAISE(IGNORE); END;"
            ))
            .unwrap();
        if cancel {
            assert_eq!(core.cancel_local_run(run, 101), Err(Code::Internal));
        } else {
            assert_eq!(invoke(&mut core), Err(Code::Internal));
        }
        assert_eq!(core.status().unwrap(), before, "{target}");
        assert_eq!(core.read_run_events(run, 0, 10).unwrap(), history);
        let rolled_back: bool = fixture
            .query_row(
                "SELECT status='queued' AND NOT EXISTS(SELECT 1 FROM invocations)
                    AND NOT EXISTS(SELECT 1 FROM local_invocation_bindings)
                 FROM runs WHERE id=?1",
                [run],
                |row| row.get(0),
            )
            .unwrap();
        assert!(rolled_back, "{target}");
        fixture.execute_batch("DROP TRIGGER skip_log").unwrap();
    }
    fixture
        .execute_batch(
            "CREATE TRIGGER skip_rejection BEFORE INSERT ON audit
             WHEN NEW.action='transport.request.reject'
             BEGIN SELECT RAISE(IGNORE); END;",
        )
        .unwrap();
    assert_eq!(
        core.record_local_transport_rejection("msg:skipped", LocalTransportRejection::Stale),
        Err(Code::Internal)
    );
    assert_eq!(core.status().unwrap(), before);
    fixture
        .execute_batch("DROP TRIGGER skip_rejection")
        .unwrap();
    assert!(!invoke(&mut core).unwrap().replayed);
    assert_eq!(core.status().unwrap()["consumed_calls"], 1);
    assert_eq!(core.read_run_events(run, 0, 10).unwrap()["high_water"], 7);
}

#[test]
fn skipped_migration_head_rolls_back_earlier_heads_and_version() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::initialize_demo(&path).unwrap();
    let runs = ["run:migrate-a", "run:migrate-b"];
    for id in runs {
        core.prepare_local_run(id).unwrap();
    }
    drop(core);
    let fixture = Connection::open(&path).unwrap();
    // Leave an empty head table for fault injection. Skip only the second
    // head so the first must roll back together with schema creation.
    fixture
        .execute_batch(
            "DROP TABLE lifecycle_events;
             DROP TRIGGER event_streams_no_delete;
             DELETE FROM event_streams;
             UPDATE metadata SET value='pilot-2' WHERE key='version';
             CREATE TRIGGER skip_head BEFORE INSERT ON event_streams
             WHEN EXISTS(SELECT 1 FROM event_streams)
             BEGIN SELECT RAISE(IGNORE); END;",
        )
        .unwrap();
    assert!(matches!(Core::open_existing(&path), Err(Code::Internal)));
    let unchanged: bool = fixture
        .query_row(
            "SELECT value='pilot-2' AND NOT EXISTS(SELECT 1 FROM event_streams)
                AND NOT EXISTS(SELECT 1 FROM sqlite_schema WHERE name='lifecycle_events')
             FROM metadata WHERE key='version'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert!(unchanged);
    fixture.execute_batch("DROP TRIGGER skip_head").unwrap();
    let mut upgraded = Core::open_existing(&path).unwrap();
    for id in runs {
        let page = upgraded.read_run_events(id, 0, 10).unwrap();
        assert_eq!(page["history_complete"], false);
        assert_eq!(page["high_water"], 0);
    }
}

#[test]
fn lifecycle_events_page_atomically_and_remain_append_only() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::initialize_demo(&path).unwrap();
    let request = Request::demo("req:event-journal", "grant:event-journal");
    core.issue_demo_grant(&request.grant_id, 100, 30, 1)
        .unwrap();
    core.prepare_local_run("run:event-journal").unwrap();

    let sql = Connection::open(&path).unwrap();
    sql.execute_batch(
        "CREATE TRIGGER reject_lifecycle_transition BEFORE INSERT ON lifecycle_events
         WHEN NEW.event_type='invocation.state_changed'
         BEGIN SELECT RAISE(ABORT,'injected journal write failure'); END;",
    )
    .unwrap();
    assert_eq!(
        core.invoke_local(
            &request,
            "run:event-journal",
            DEMO_INSTANCE,
            "key:event-journal",
            101,
        ),
        Err(Code::Internal)
    );
    assert_eq!(core.status().unwrap()["consumed_calls"], 0);
    let before_retry = core.read_run_events("run:event-journal", 0, 10).unwrap();
    assert_eq!(before_retry["events"].as_array().unwrap().len(), 1);
    assert_eq!(before_retry["high_water"], 1);
    assert_eq!(
        Core::read_run_status(&path, "run:event-journal").unwrap()["run_status"],
        "queued"
    );
    sql.execute_batch("DROP TRIGGER reject_lifecycle_transition;")
        .unwrap();

    // The success row, binding, quota and authorization audit are already
    // staged when the last invocation event encounters this bad head.
    let before = core.status().unwrap();
    sql.execute_batch(
        "CREATE TRIGGER corrupt_head AFTER UPDATE OF status ON invocations
         WHEN NEW.status='succeeded'
         BEGIN UPDATE event_streams SET last_sequence=last_sequence+1; END;",
    )
    .unwrap();
    assert_eq!(
        core.invoke_local(
            &request,
            "run:event-journal",
            DEMO_INSTANCE,
            "key:event-journal",
            102,
        ),
        Err(Code::Internal)
    );
    assert_eq!(core.status().unwrap(), before);
    assert_eq!(
        core.read_run_events("run:event-journal", 0, 10).unwrap(),
        before_retry
    );
    let empty: bool = sql
        .query_row(
            "SELECT NOT EXISTS(SELECT 1 FROM invocations)
                AND NOT EXISTS(SELECT 1 FROM local_invocation_bindings)",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert!(empty);
    sql.execute_batch("DROP TRIGGER corrupt_head").unwrap();

    let receipt = core
        .invoke_local(
            &request,
            "run:event-journal",
            DEMO_INSTANCE,
            "key:event-journal",
            102,
        )
        .unwrap();
    assert!(!receipt.replayed);
    let first = core.read_run_events("run:event-journal", 0, 3).unwrap();
    assert_eq!(first["history_complete"], true);
    assert_eq!(first["high_water"], 7);
    assert_eq!(first["events"].as_array().unwrap().len(), 3);
    assert_eq!(first["events"][0]["event_type"], "run.created");
    assert_eq!(first["events"][1]["event_type"], "run.state_changed");
    assert_eq!(first["events"][2]["event_type"], "invocation.created");
    assert_eq!(first["events"][0]["sequence"], 1);
    assert_eq!(first["events"][2]["correlation_id"], request.id);
    assert_eq!(first["next_cursor"], 3);
    for event in first["events"].as_array().unwrap() {
        assert_eq!(event["kind"], "event");
        assert_eq!(event["schema_version"], "0.1");
        assert!(event["id"].as_str().unwrap().starts_with("event:"));
        assert!(event["source_id"].as_str().unwrap().starts_with("run:"));
        assert!(event["occurred_at"].as_str().unwrap().ends_with('Z'));
    }
    let second = core.read_run_events("run:event-journal", 3, 100).unwrap();
    assert_eq!(second["events"].as_array().unwrap().len(), 4);
    assert!(second["next_cursor"].is_null());
    assert_eq!(
        second["events"][2]["event_type"],
        "invocation.state_changed"
    );
    assert_eq!(second["events"][2]["payload"]["to"], "succeeded");
    assert_eq!(second["events"][3]["event_type"], "run.state_changed");

    assert!(
        core.invoke_local(
            &request,
            "run:event-journal",
            DEMO_INSTANCE,
            "key:event-journal",
            103,
        )
        .unwrap()
        .replayed
    );
    assert_eq!(
        core.read_run_events("run:event-journal", 0, 100).unwrap()["high_water"],
        7,
        "a replay must not append duplicate lifecycle events"
    );
    assert_eq!(
        core.read_run_events("run:event-journal", 8, 1),
        Err(Code::InvalidArgument)
    );
    assert!(sql
        .execute(
            "UPDATE lifecycle_events SET payload_json='{}' WHERE sequence=1",
            [],
        )
        .is_err());
    assert!(sql
        .execute(
            "DELETE FROM event_streams WHERE source_id=?1",
            [first["source_id"].as_str().unwrap()],
        )
        .is_err());

    let inconsistent_id = format!("event:{}", "0".repeat(64));
    sql.execute_batch("DROP TRIGGER lifecycle_events_no_update;")
        .unwrap();
    // SQLite permits a fractional value in an INTEGER column. This leaves
    // count/min/max unchanged and lies entirely before the requested page.
    assert_eq!(
        sql.execute(
            "UPDATE lifecycle_events SET sequence=2.5 WHERE sequence=2",
            []
        )
        .unwrap(),
        1
    );
    assert_eq!(
        core.read_run_events("run:event-journal", 3, 1),
        Err(Code::Internal)
    );
    sql.execute(
        "UPDATE lifecycle_events SET sequence=2 WHERE sequence=2.5",
        [],
    )
    .unwrap();
    let multibyte_payload = format!(r#"{{"value":"{}"}}"#, "😀".repeat(600));
    assert!(multibyte_payload.len() > 2048);
    let multibyte_character_count: i64 = sql
        .query_row("SELECT length(?1)", [&multibyte_payload], |row| row.get(0))
        .unwrap();
    assert!(multibyte_character_count < 2048);
    assert!(
        sql.execute(
            "UPDATE lifecycle_events SET payload_json=?1 WHERE sequence=1",
            [&multibyte_payload],
        )
        .is_err(),
        "SQLite must enforce the UTF-8 byte limit, not the character count"
    );
    sql.execute_batch("PRAGMA ignore_check_constraints=ON;")
        .unwrap();
    let invalid_timestamp = format!("{}Z", "x".repeat(19));
    sql.execute(
        "UPDATE lifecycle_events SET occurred_at=?1 WHERE sequence=1",
        [&invalid_timestamp],
    )
    .unwrap();
    assert_eq!(
        core.read_run_events("run:event-journal", 0, 10),
        Err(Code::Internal),
        "event reads must reject malformed RFC3339 timestamps"
    );
    sql.execute(
        "UPDATE lifecycle_events SET occurred_at=?1 WHERE sequence=1",
        [first["events"][0]["occurred_at"].as_str().unwrap()],
    )
    .unwrap();
    sql.execute(
        "UPDATE lifecycle_events SET id=?1 WHERE sequence=1",
        [&inconsistent_id],
    )
    .unwrap();
    assert_eq!(
        core.read_run_events("run:event-journal", 0, 10),
        Err(Code::Internal),
        "event reads must reject IDs that do not match their source and sequence"
    );
    sql.execute(
        "UPDATE lifecycle_events SET id=?1 WHERE sequence=1",
        [first["events"][0]["id"].as_str().unwrap()],
    )
    .unwrap();
    let oversized_payload = format!(r#"{{"value":"{}"}}"#, "x".repeat(2048));
    assert!(oversized_payload.len() > 2048);
    sql.execute(
        "UPDATE lifecycle_events SET payload_json=?1 WHERE sequence=1",
        [&oversized_payload],
    )
    .unwrap();
    assert_eq!(
        core.read_run_events("run:event-journal", 0, 10),
        Err(Code::Internal),
        "event reads must reject stored payloads over the write-side byte limit"
    );
}

#[test]
fn journal_origin_is_checked_outside_the_requested_page_and_before_snapshot_publication() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let path = scratch.db();
    let run = "run:origin";
    let mut core = Core::initialize_demo(&path).unwrap();
    core.prepare_local_run(run).unwrap();
    core.cancel_local_run(run, 500).unwrap();
    assert_eq!(core.read_run_events(run, 1, 1).unwrap()["high_water"], 2);
    drop(core);
    let baseline = scratch.0.join("baseline.sqlite");
    Core::create_snapshot(&path, &baseline).unwrap();

    for (name, cursor, mutation) in [
        (
            "missing",
            1,
            "UPDATE lifecycle_events SET event_type='run.state_changed' WHERE sequence=1",
        ),
        (
            "duplicate",
            0,
            "UPDATE lifecycle_events SET event_type='run.created' WHERE sequence=2",
        ),
        (
            "misplaced",
            1,
            "UPDATE lifecycle_events SET event_type=CASE sequence
             WHEN 1 THEN 'run.state_changed' ELSE 'run.created' END",
        ),
    ] {
        let active = scratch.0.join(format!("{name}.db"));
        let snapshot = scratch.0.join(format!("{name}.sqlite"));
        std::fs::copy(&path, &active).unwrap();
        std::fs::copy(&baseline, &snapshot).unwrap();
        for file in [&active, &snapshot] {
            let fixture = Connection::open(file).unwrap();
            fixture
                .execute_batch("DROP TRIGGER lifecycle_events_no_update")
                .unwrap();
            fixture.execute(mutation, []).unwrap();
            let integrity: String = fixture
                .query_row("PRAGMA integrity_check", [], |row| row.get(0))
                .unwrap();
            assert_eq!(integrity, "ok");
        }
        assert_eq!(
            Core::read_run_events_at(&active, run, cursor, 1),
            Err(Code::Internal),
            "{name} creation event"
        );
        assert_eq!(Core::inspect_snapshot(&snapshot), Err(Code::Internal));
        assert_eq!(
            Core::compare_snapshots(&baseline, &snapshot),
            Err(Code::Internal)
        );
        let output = scratch.0.join(format!("{name}-export.sqlite"));
        assert_eq!(Core::create_snapshot(&active, &output), Err(Code::Internal));
        assert!(!output.exists());
    }
}

#[test]
fn pilot_two_migration_marks_existing_event_history_incomplete() {
    use rusqlite::Connection;

    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::initialize_demo(&path).unwrap();
    core.prepare_local_run("run:before-journal").unwrap();
    core.prepare_local_run("run:migrated-invoke").unwrap();
    core.issue_demo_grant("grant:migrated", 490, 30, 1).unwrap();
    drop(core);

    let legacy = Connection::open(&path).unwrap();
    legacy
        .execute_batch(
            "PRAGMA foreign_keys=OFF;
         DROP TABLE lifecycle_events;
         DROP TABLE event_streams;
         UPDATE metadata SET value='pilot-2' WHERE key='version';",
        )
        .unwrap();
    drop(legacy);

    let before = std::fs::read(&path).unwrap();
    assert_eq!(
        Core::read_run_events_at(&path, "run:before-journal", 0, 0),
        Err(Code::InvalidArgument)
    );
    assert_eq!(
        Core::read_run_events_at(&path, "run:before-journal", 0, 10),
        Err(Code::VersionMismatch)
    );
    assert_eq!(std::fs::read(&path).unwrap(), before);
    let legacy_snapshot = scratch.0.join("pilot-two.sqlite");
    let snapshot = Core::create_snapshot(&path, &legacy_snapshot).unwrap();
    assert_eq!(snapshot["format"], "pilot-snapshot-1");
    assert_eq!(snapshot["source_format"], "pilot-2");
    assert_eq!(Core::inspect_snapshot(&legacy_snapshot).unwrap(), snapshot);

    let mut upgraded = Core::open_existing(&path).unwrap();
    let before_new_event = upgraded
        .read_run_events("run:before-journal", 0, 10)
        .unwrap();
    assert_eq!(before_new_event["history_complete"], false);
    assert_eq!(before_new_event["high_water"], 0);
    assert!(before_new_event["events"].as_array().unwrap().is_empty());
    let empty_stream = scratch.0.join("before-first-transition.sqlite");
    Core::create_snapshot(&path, &empty_stream).unwrap();

    let request = Request::demo("inv:migrated", "grant:migrated");
    for replay in [false, true] {
        let receipt = upgraded
            .invoke_local(
                &request,
                "run:migrated-invoke",
                DEMO_INSTANCE,
                "key:migrated",
                500,
            )
            .unwrap();
        assert_eq!(receipt.replayed, replay);
    }
    let invoked = upgraded
        .read_run_events("run:migrated-invoke", 0, 10)
        .unwrap();
    assert_eq!(invoked["history_complete"], false);
    assert_eq!(invoked["high_water"], 6);
    assert_eq!(invoked["events"][0]["event_type"], "run.state_changed");
    assert_eq!(upgraded.status().unwrap()["consumed_calls"], 1);

    upgraded
        .cancel_local_run("run:before-journal", 500)
        .unwrap();
    let after_new_event = upgraded
        .read_run_events("run:before-journal", 0, 10)
        .unwrap();
    assert_eq!(after_new_event["history_complete"], false);
    assert_eq!(after_new_event["high_water"], 1);
    assert_eq!(after_new_event["events"][0]["sequence"], 1);
    assert_eq!(
        after_new_event["events"][0]["event_type"],
        "run.state_changed"
    );

    let upgraded_snapshot = scratch.0.join("pilot-three.sqlite");
    drop(upgraded);
    Core::create_snapshot(&path, &upgraded_snapshot).unwrap();
    assert_eq!(
        Core::compare_snapshots(&empty_stream, &upgraded_snapshot).unwrap()["continuous"],
        true
    );
    let comparison = Core::compare_snapshots(&legacy_snapshot, &upgraded_snapshot).unwrap();
    assert_eq!(comparison["continuous"], false);
    assert_eq!(comparison["checks"]["lifecycle_history_coverage"], false);

    // A transition after migration cannot stand in for a missing creation.
    for file in [&path, &upgraded_snapshot] {
        Connection::open(file)
            .unwrap()
            .execute_batch(
                "DROP TRIGGER event_streams_monotonic;
                 UPDATE event_streams SET history_complete=1;",
            )
            .unwrap();
    }
    assert_eq!(
        Core::read_run_events_at(&path, "run:before-journal", 1, 10),
        Err(Code::Internal)
    );
    assert_eq!(
        Core::inspect_snapshot(&upgraded_snapshot),
        Err(Code::Internal)
    );
}

#[test]
fn cancellation_and_dispatch_commit_only_one_terminal_outcome() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let run = "run:cancel-race";
    let req = Request::demo("req:cancel-race", "grant:cancel-race");
    let mut operator = Core::open(&path).unwrap();
    operator.bootstrap_demo().unwrap();
    operator
        .issue_demo_grant(&req.grant_id, 100, 30, 1)
        .unwrap();
    operator.prepare_local_run(run).unwrap();
    let mut daemon = Core::open(&path).unwrap();
    let start = std::sync::Barrier::new(2);

    let (canceled, invoked) = std::thread::scope(|scope| {
        let cancel = scope.spawn(|| {
            start.wait();
            operator.cancel_local_run(run, 101)
        });
        start.wait();
        let invoked = daemon.invoke_local(&req, run, DEMO_INSTANCE, "key:cancel-race", 101);
        (cancel.join().unwrap(), invoked)
    });

    let snapshot = Core::read_run_status(&path, run).unwrap();
    let status = Core::read_status(&path).unwrap();
    match (canceled, invoked) {
        (Ok(()), Err(Code::Conflict)) => {
            assert_eq!(snapshot["run_status"], "canceled");
            assert!(snapshot["invocation_id"].is_null());
            assert_eq!(status["consumed_calls"], 0);
            assert_eq!(status["completed_invocations"], 0);
        }
        (Err(Code::Conflict), Ok(receipt)) => {
            assert_eq!(snapshot["run_status"], "succeeded");
            assert_eq!(snapshot["invocation_id"], receipt.invocation_id);
            assert_eq!(status["consumed_calls"], 1);
            assert_eq!(status["completed_invocations"], 1);
        }
        outcomes => panic!("unexpected cancellation and invocation outcomes: {outcomes:?}"),
    }
}

#[test]
fn local_mock_rejects_changed_bindings_and_legacy_replays() {
    let mut core = initialized();
    core.issue_demo_grant("grant:one", 100, 30, 3).unwrap();
    core.issue_demo_grant("grant:two", 100, 30, 3).unwrap();
    core.prepare_local_run("run:one").unwrap();
    core.prepare_local_run("run:two").unwrap();
    let original = Request::demo("req:one", "grant:one");
    core.invoke_local(&original, "run:one", DEMO_INSTANCE, "key:one", 101)
        .unwrap();

    for (request, run, instance, key) in [
        (original.clone(), "run:two", DEMO_INSTANCE, "key:one"),
        (original.clone(), "run:one", "instance:different", "key:one"),
        (original.clone(), "run:one", DEMO_INSTANCE, "key:two"),
        (
            Request::demo("req:one", "grant:two"),
            "run:one",
            DEMO_INSTANCE,
            "key:one",
        ),
        (
            Request::demo("req:two", "grant:one"),
            "run:two",
            DEMO_INSTANCE,
            "key:one",
        ),
        (
            Request::demo("req:two", "grant:one"),
            "run:one",
            DEMO_INSTANCE,
            "key:two",
        ),
    ] {
        assert_eq!(
            core.invoke_local(&request, run, instance, key, 102),
            Err(Code::Conflict)
        );
    }
    assert_eq!(core.invoke_demo(&original, 102), Err(Code::Conflict));
    assert_eq!(core.status().unwrap()["consumed_calls"], 1);
    assert_eq!(core.status().unwrap()["completed_invocations"], 1);
    let legacy = Request::demo("req:legacy", "grant:one");
    core.invoke_demo(&legacy, 102).unwrap();
    assert_eq!(
        core.invoke_local(&legacy, "run:two", DEMO_INSTANCE, "key:two", 103),
        Err(Code::Conflict)
    );
    assert_eq!(core.status().unwrap()["consumed_calls"], 2);
}

#[test]
fn existing_pilot_database_keeps_its_receipts_when_local_schema_is_added() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let legacy = Request::demo("req:legacy", "grant:legacy");
    let mut core = Core::open(&path).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant(&legacy.grant_id, 100, 30, 2).unwrap();
    core.invoke_demo(&legacy, 101).unwrap();
    drop(core);

    let old_schema = rusqlite::Connection::open(&path).unwrap();
    old_schema
        .execute_batch("DROP TABLE local_invocation_bindings;")
        .unwrap();
    drop(old_schema);
    assert_eq!(Core::read_status(&path).unwrap()["consumed_calls"], 1);

    let mut core = Core::open_existing(&path).unwrap();
    assert!(core.invoke_demo(&legacy, 102).unwrap().replayed);
    core.prepare_local_run("run:local").unwrap();
    let request = Request::demo("req:local", &legacy.grant_id);
    core.invoke_local(&request, "run:local", DEMO_INSTANCE, "key:local", 102)
        .unwrap();
    assert_eq!(core.status().unwrap()["completed_invocations"], 2);
}

#[test]
fn failed_demo_initialization_rolls_back_schema_and_fixtures() {
    let scratch = Scratch::new();
    let path = scratch.db();
    drop(Core::open(&path).unwrap());
    let sql = rusqlite::Connection::open(&path).unwrap();
    sql.execute_batch(
        "DROP TABLE local_invocation_bindings;
         CREATE TRIGGER test_reject_demo_task BEFORE INSERT ON tasks
         BEGIN SELECT RAISE(ABORT, 'task write failed'); END;",
    )
    .unwrap();

    assert!(matches!(Core::initialize_demo(&path), Err(Code::Internal)));
    let (binding_table, principals): (bool, i64) = sql
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE name='local_invocation_bindings'),
                    (SELECT count(*) FROM principals)",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .unwrap();
    assert_eq!((binding_table, principals), (false, 0));

    sql.execute_batch("DROP TRIGGER test_reject_demo_task;")
        .unwrap();
    let mut core = Core::initialize_demo(&path).unwrap();
    core.issue_demo_grant("grant:init", 100, 30, 1).unwrap();
    core.prepare_local_run("run:init").unwrap();
    let request = Request::demo("req:init", "grant:init");
    let receipt = core
        .invoke_local(&request, "run:init", DEMO_INSTANCE, "key:init", 101)
        .unwrap();
    assert!(receipt.result.simulated);
    core.revoke_demo_grant("grant:init", 102).unwrap();
    drop(core);
    let mut core = Core::initialize_demo(&path).unwrap();
    assert_eq!(core.status().unwrap()["completed_invocations"], 1);
    assert_eq!(
        core.invoke_local(&request, "run:init", DEMO_INSTANCE, "key:init", 103),
        Err(Code::Revoked)
    );
}

#[test]
fn failed_local_commit_leaves_run_queued_and_key_unbound() {
    let scratch = Scratch::new();
    let path = scratch.db();
    let mut core = Core::open(&path).unwrap();
    core.bootstrap_demo().unwrap();
    core.issue_demo_grant("grant:rollback", 100, 30, 1).unwrap();
    core.prepare_local_run("run:rollback").unwrap();
    let request = Request::demo("req:rollback", "grant:rollback");

    let sql = rusqlite::Connection::open(&path).unwrap();
    sql.execute_batch(
        "CREATE TRIGGER fail_local_audit BEFORE INSERT ON audit
         WHEN NEW.action='invocation.complete'
         BEGIN SELECT RAISE(ABORT, 'injected completion failure'); END;",
    )
    .unwrap();
    assert_eq!(
        core.invoke_local(&request, "run:rollback", DEMO_INSTANCE, "key:rollback", 101),
        Err(Code::Internal)
    );
    let status = core.status().unwrap();
    assert_eq!(status["consumed_calls"], 0);
    assert_eq!(status["completed_invocations"], 0);
    let snapshot: (String, i64) = sql
        .query_row(
            "SELECT status,(SELECT count(*) FROM local_invocation_bindings)
             FROM runs WHERE id='run:rollback'",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .unwrap();
    assert_eq!(snapshot, ("queued".to_owned(), 0));

    sql.execute_batch("DROP TRIGGER fail_local_audit").unwrap();
    let receipt = core
        .invoke_local(&request, "run:rollback", DEMO_INSTANCE, "key:rollback", 102)
        .unwrap();
    assert!(!receipt.replayed);
    let digest: String = sql
        .query_row(
            "SELECT arguments_digest FROM local_invocation_bindings
             WHERE idempotency_key='key:rollback'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert_eq!(
        digest,
        "sha256:cb6a19ae1b5080adb958954fbce7908d1261ce7a8774d84c0d9511fe7f9559d7"
    );
}
