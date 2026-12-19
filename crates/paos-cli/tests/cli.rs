use serde_json::Value;
use std::fs::{self, File};
use std::path::{Path, PathBuf};
use std::process::Command;

struct Cleanup(PathBuf);

impl Drop for Cleanup {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn task_center_help_matches_the_build() {
    let output = Command::new(env!("CARGO_BIN_EXE_paos"))
        .arg("--help")
        .output()
        .unwrap();
    assert!(output.status.success());
    let help = String::from_utf8(output.stdout).unwrap();
    let optional = if cfg!(feature = "task-center-html") {
        "task-center [after-run-id | --after-plan plan-id] | "
    } else {
        ""
    };
    assert!(help.contains(&format!(
        "run-events <run-id> <limit> [after-seq] | {optional}cancel-run"
    )));
    assert_eq!(
        help.contains("task-center"),
        cfg!(feature = "task-center-html")
    );
}

#[cfg(not(feature = "task-center-html"))]
#[test]
fn disabled_task_center_rejects_requests_before_database_access() {
    let dir = std::env::temp_dir().join(format!("paos-cli-no-html-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let _cleanup = Cleanup(dir.clone());
    let missing = dir.join("missing.db");
    let existing = dir.join("existing.db");
    fs::write(&existing, b"untouched").unwrap();
    for path in [&missing, &existing] {
        for args in [
            &["task-center"][..],
            &["task-center", "run:one"],
            &["task-center", "--after-plan", "plan:one"],
            &["task-center", "--after-plan"],
        ] {
            let output = Command::new(env!("CARGO_BIN_EXE_paos"))
                .arg(path)
                .args(args)
                .output()
                .unwrap();
            assert_eq!(output.status.code(), Some(1));
            assert!(output.stdout.is_empty());
            let error: Value = serde_json::from_slice(&output.stderr).unwrap();
            assert_eq!(error["error"], "INVALID_ARGUMENT");
        }
    }
    assert_eq!(fs::read(&existing).unwrap(), b"untouched");
    assert_eq!(fs::read_dir(&dir).unwrap().count(), 1);
}

#[test]
fn a_local_plan_resumes_using_committed_receipts_and_current_grants() {
    let dir = std::env::temp_dir().join(format!("paos-cli-plan-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let _cleanup = Cleanup(dir.clone());
    let database = dir.join("pilot.db");
    let manifest = dir.join("test plan.json");
    let manifest_path = manifest.to_str().unwrap();
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(&database)
            .args(args)
            .output()
            .unwrap()
    };
    let stdout = |args: &[&str], code| {
        let output = run(args);
        assert_eq!(output.status.code(), Some(code), "{args:?}: {output:?}");
        assert!(output.stderr.is_empty(), "{args:?}: {output:?}");
        serde_json::from_slice::<Value>(&output.stdout).unwrap()
    };
    stdout(&["init"], 0);
    stdout(&["grant", "grant:first", "120", "1"], 0);
    stdout(&["grant", "grant:last", "120", "1"], 0);
    let plan = serde_json::json!({
        "format": "paos-local-plan-1",
        "plan_id": "plan:office",
        "steps": [
            {"invocation_id": "inv:first", "grant_id": "grant:first"},
            {"invocation_id": "inv:middle", "grant_id": "grant:middle"},
            {"invocation_id": "inv:last", "grant_id": "grant:last"},
        ]
    });
    let mut invalid = plan.clone();
    invalid["steps"][2]["invocation_id"] = invalid["steps"][0]["invocation_id"].clone();
    fs::write(&manifest, invalid.to_string()).unwrap();
    for command in ["run-plan", "stage-plan"] {
        let bad = run(&[command, manifest_path]);
        assert_eq!(bad.status.code(), Some(1));
        assert_eq!(
            serde_json::from_slice::<Value>(&bad.stderr).unwrap()["error"],
            "INVALID_ARGUMENT"
        );
    }
    assert_eq!(stdout(&["status"], 0)["consumed_calls"], 0);
    for command in ["plan-status", "resume-plan"] {
        let unknown = run(&[command, "plan:office"]);
        assert_eq!(unknown.status.code(), Some(1));
        assert_eq!(
            serde_json::from_slice::<Value>(&unknown.stderr).unwrap()["error"],
            "NOT_FOUND"
        );
    }

    let mut anonymous = plan.clone();
    anonymous.as_object_mut().unwrap().remove("plan_id");
    fs::write(&manifest, anonymous.to_string()).unwrap();
    let unnamed = run(&["stage-plan", manifest_path]);
    assert_eq!(unnamed.status.code(), Some(1));
    assert_eq!(
        serde_json::from_slice::<Value>(&unnamed.stderr).unwrap()["error"],
        "INVALID_ARGUMENT"
    );
    fs::write(&manifest, plan.to_string()).unwrap();
    let baseline = stdout(&["status"], 0);
    for _ in 0..2 {
        let saved = stdout(&["stage-plan", manifest_path], 0);
        assert_eq!(saved["status"], "saved");
        assert_eq!(saved["plan_id"], "plan:office");
    }
    let state = stdout(&["status"], 0);
    assert_eq!(state["runs"], 0);
    assert_eq!(state["completed_invocations"], 0);
    assert_eq!(state["consumed_calls"], 0);
    assert_eq!(
        state["audit_records"],
        baseline["audit_records"].as_i64().unwrap() + 1
    );
    let prepared = stdout(&["plan-status", "plan:office"], 0);
    assert_eq!(prepared["steps"], plan["steps"]);
    assert_eq!(prepared["confirmed_steps"], 0);
    assert_eq!(prepared["next_step"], 1);
    let stopped = stdout(&["resume-plan", "plan:office"], 1);
    assert_eq!(stopped["plan_id"], "plan:office");
    let first = &stopped["completed"][0];
    assert_eq!(stopped["status"], "stopped");
    assert_eq!(first["invocation_id"], "inv:first");
    assert_eq!(first["replayed"], false);
    assert_eq!(stopped["completed"].as_array().unwrap().len(), 1);
    assert_eq!(stopped["failed"]["step"], 2);
    assert_eq!(stopped["failed"]["code"], "PERMISSION_DENIED");
    assert_eq!(stdout(&["status"], 0)["consumed_calls"], 1);
    let partial = stdout(&["plan-status", "plan:office"], 0);
    assert_eq!(partial["source"], "active");
    assert_eq!(partial["step_count"], 3);
    assert_eq!(partial["confirmed_steps"], 1);
    assert_eq!(partial["next_step"], 2);
    let before_edit = stdout(&["status"], 0);
    let mut changed = plan.clone();
    changed["steps"].as_array_mut().unwrap().swap(1, 2);
    fs::write(&manifest, changed.to_string()).unwrap();
    let conflict = run(&["run-plan", manifest_path]);
    assert_eq!(conflict.status.code(), Some(1));
    assert!(conflict.stdout.is_empty());
    assert_eq!(
        serde_json::from_slice::<Value>(&conflict.stderr).unwrap()["error"],
        "CONFLICT"
    );
    assert_eq!(stdout(&["status"], 0), before_edit);
    let snapshot = dir.join("partial.sqlite");
    stdout(&["snapshot", snapshot.to_str().unwrap()], 0);
    fs::write(&manifest, serde_json::to_string_pretty(&plan).unwrap()).unwrap();
    let reformatted = stdout(&["run-plan", manifest_path], 1);
    assert_eq!(reformatted["failed"], stopped["failed"]);
    fs::remove_file(&manifest).unwrap();
    let retry_without_grant = stdout(&["resume-plan", "plan:office"], 1);
    assert_eq!(retry_without_grant["failed"], stopped["failed"]);

    stdout(&["grant", "grant:middle", "120", "1"], 0);
    let resumed = stdout(&["resume-plan", "plan:office"], 0);
    assert_eq!(resumed["status"], "succeeded");
    assert_eq!(resumed["plan_id"], "plan:office");
    assert!(resumed["failed"].is_null());
    let receipts = resumed["completed"].as_array().unwrap();
    let mut replay = first.clone();
    replay["replayed"] = Value::Bool(true);
    assert_eq!(receipts[0], replay);
    assert_eq!(receipts[1]["invocation_id"], "inv:middle");
    assert_eq!(receipts[1]["replayed"], false);
    assert_eq!(receipts[2]["invocation_id"], "inv:last");
    assert_eq!(receipts[2]["replayed"], false);
    let status = stdout(&["status"], 0);
    assert_eq!(status["consumed_calls"], 3);
    assert_eq!(status["completed_invocations"], 3);
    let done = stdout(&["plan-status", "plan:office"], 0);
    assert_eq!(done["confirmed_steps"], 3);
    assert_eq!(done["canceled"], false);
    assert!(done["next_step"].is_null());
    let completed_cancel = run(&["cancel-plan", "plan:office"]);
    assert_eq!(completed_cancel.status.code(), Some(1));
    assert_eq!(
        serde_json::from_slice::<Value>(&completed_cancel.stderr).unwrap()["error"],
        "CONFLICT"
    );
    assert_eq!(partial["definition_sha256"], done["definition_sha256"]);
    let archived = Command::new(env!("CARGO_BIN_EXE_paos"))
        .arg(&snapshot)
        .args(["plan-status", "plan:office"])
        .output()
        .unwrap();
    assert!(archived.status.success());
    let mut archived: Value = serde_json::from_slice(&archived.stdout).unwrap();
    assert_eq!(archived["source"], "snapshot");
    archived["source"] = Value::String("active".into());
    assert_eq!(archived, partial);
    #[cfg(feature = "task-center-html")]
    {
        let report = Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(&snapshot)
            .args(["task-center"])
            .output()
            .unwrap();
        assert!(report.status.success());
        let html = String::from_utf8(report.stdout).unwrap();
        let (_, data) = html
            .split_once("<script id=\"paos-data\" type=\"application/json\">")
            .unwrap();
        let export: Value = serde_json::from_str(data.split_once("</script>").unwrap().0).unwrap();
        assert_eq!(export["source"], "snapshot");
        assert_eq!(export["plans"][0]["plan_id"], "plan:office");
        assert_eq!(export["plans"][0]["confirmed_steps"], 1);
        assert_eq!(export["plans"][0]["next_step"], 2);
    }
    let snapshot_bytes = fs::read(&snapshot).unwrap();
    let blocked_snapshot = Command::new(env!("CARGO_BIN_EXE_paos"))
        .arg(&snapshot)
        .args(["resume-plan", "plan:office"])
        .output()
        .unwrap();
    assert_eq!(blocked_snapshot.status.code(), Some(1));
    assert_eq!(
        serde_json::from_slice::<Value>(&blocked_snapshot.stderr).unwrap()["error"],
        "VERSION_MISMATCH"
    );
    assert_eq!(fs::read(&snapshot).unwrap(), snapshot_bytes);

    stdout(&["revoke", "grant:first"], 0);
    let revoked = stdout(&["resume-plan", "plan:office"], 1);
    assert!(revoked["completed"].as_array().unwrap().is_empty());
    assert_eq!(revoked["failed"]["step"], 1);
    assert_eq!(revoked["failed"]["code"], "REVOKED");
    assert_eq!(stdout(&["status"], 0)["consumed_calls"], 3);
    assert_eq!(stdout(&["plan-status", "plan:office"], 0), done);
}

#[test]
fn canceled_plan_persists_and_cannot_dispatch_remaining_steps() {
    let dir = std::env::temp_dir().join(format!("paos-cli-cancel-plan-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let _cleanup = Cleanup(dir.clone());
    let db = dir.join("pilot.db");
    let manifest = dir.join("plan.json");
    fs::write(
        &manifest,
        r#"{"format":"paos-local-plan-1","plan_id":"plan:cancel",
        "steps":[{"invocation_id":"inv:first","grant_id":"grant:first"},
                 {"invocation_id":"inv:pending","grant_id":"grant:pending"}]}"#,
    )
    .unwrap();
    let call = |path: &Path, args: &[&str], wanted| {
        let output = Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(path)
            .args(args)
            .output()
            .unwrap();
        assert_eq!(output.status.code(), Some(wanted), "{args:?}: {output:?}");
        assert!(output.stderr.is_empty(), "{args:?}: {output:?}");
        serde_json::from_slice::<Value>(&output.stdout).unwrap()
    };
    call(&db, &["init"], 0);
    call(&db, &["grant", "grant:first", "120", "1"], 0);
    let file = manifest.to_str().unwrap();
    let stopped = call(&db, &["run-plan", file], 1);
    assert_eq!(stopped["failed"]["step"], 2);
    let before = dir.join("before.sqlite");
    let after = dir.join("after.sqlite");
    call(&db, &["snapshot", before.to_str().unwrap()], 0);
    let baseline = call(&db, &["plan-status", "plan:cancel"], 0);
    let mut stale = paos_core::Core::open_existing(&db).unwrap();
    let cached = stale.load_local_plan("plan:cancel").unwrap();
    for _ in 0..2 {
        assert_eq!(
            call(&db, &["cancel-plan", "plan:cancel"], 0)["status"],
            "canceled"
        );
    }
    call(&db, &["grant", "grant:pending", "120", "1"], 0);
    let second = &cached[1];
    let request = paos_types::Request::demo(&second.invocation_id, &second.grant_id);
    assert!(matches!(
        stale.invoke_local_plan_step_now("plan:cancel", 1, &request),
        Err(paos_types::Code::Conflict)
    ));
    drop(stale);
    for result in [
        call(&db, &["resume-plan", "plan:cancel"], 1),
        call(&db, &["run-plan", file], 1),
    ] {
        assert_eq!(result["failed"]["code"], "CONFLICT");
        assert!(result["completed"].as_array().unwrap().is_empty());
    }
    assert_eq!(call(&db, &["status"], 0)["consumed_calls"], 1);
    let status = call(&db, &["plan-status", "plan:cancel"], 0);
    assert_eq!(status["confirmed_steps"], 1);
    assert_eq!(status["canceled"], true);
    assert!(status["next_step"].is_null());
    assert_eq!(status["definition_sha256"], baseline["definition_sha256"]);
    let audit = call(&db, &["audit", "0", "20"], 0);
    assert_eq!(
        audit["events"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|event| event["action"] == "plan.cancel")
            .count(),
        1
    );
    call(&db, &["snapshot", after.to_str().unwrap()], 0);
    assert_eq!(
        call(&after, &["plan-status", "plan:cancel"], 0)["canceled"],
        true
    );
    assert_eq!(
        call(&before, &["snapshot-compare", after.to_str().unwrap()], 0)["checks"]["local_plans"],
        true
    );
    assert_eq!(
        call(&after, &["snapshot-compare", before.to_str().unwrap()], 1)["checks"]["local_plans"],
        false
    );
}

#[test]
fn staged_utc_start_survives_restart_cancellation_and_snapshots() {
    let dir = std::env::temp_dir().join(format!("paos-cli-scheduled-plan-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let _cleanup = Cleanup(dir.clone());
    let database = dir.join("pilot.db");
    let manifest = dir.join("timed.json");
    let snapshot = dir.join("timed.sqlite");
    let file = manifest.to_str().unwrap();
    let saved = snapshot.to_str().unwrap();
    let call = |path: &Path, args: &[&str], code: i32, stderr: bool| {
        let output = Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(path)
            .args(args)
            .output()
            .unwrap();
        assert_eq!(output.status.code(), Some(code), "{args:?}: {output:?}");
        serde_json::from_slice::<Value>(if stderr {
            &output.stderr
        } else {
            &output.stdout
        })
        .unwrap()
    };
    call(&database, &["init"], 0, false);
    call(&database, &["grant", "grant:timed", "120", "1"], 0, false);
    let due = 4_102_444_800_i64;
    let mut plan = serde_json::json!({
        "format": "paos-local-plan-1",
        "plan_id": "plan:timed",
        "not_before_utc": due,
        "steps": [{"invocation_id":"inv:timed", "grant_id":"grant:timed"}],
    });
    fs::write(&manifest, plan.to_string()).unwrap();
    call(&database, &["stage-plan", file], 0, false);
    let baseline = call(&database, &["status"], 0, false);
    let early = call(&database, &["resume-plan", "plan:timed"], 1, false);
    assert_eq!(early["failed"]["code"], "UNAVAILABLE");
    assert_eq!(call(&database, &["status"], 0, false), baseline);
    plan["not_before_utc"] = Value::from(due - 1);
    fs::write(&manifest, plan.to_string()).unwrap();
    assert_eq!(
        call(&database, &["run-plan", file], 1, true)["error"],
        "CONFLICT"
    );
    assert_eq!(call(&database, &["status"], 0, false), baseline);
    let staged = call(&database, &["plan-status", "plan:timed"], 0, false);
    assert_eq!(staged["not_before_utc"], due);
    assert_eq!(staged["confirmed_steps"], 0);
    call(&database, &["cancel-plan", "plan:timed"], 0, false);
    call(&database, &["snapshot", saved], 0, false);
    let archived = call(&snapshot, &["plan-status", "plan:timed"], 0, false);
    assert_eq!(archived["not_before_utc"], due);
    assert_eq!(archived["canceled"], true);
    assert_eq!(archived["definition_sha256"], staged["definition_sha256"]);
}

#[test]
fn due_dispatch_pages_by_utc_and_id_and_continues_past_denied_plans() {
    let dir = std::env::temp_dir().join(format!("paos-cli-due-plan-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let _cleanup = Cleanup(dir.clone());
    let db = dir.join("pilot.db");
    let file = dir.join("plan.json");
    let call = |args: &[&str], code| {
        let output = Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(&db)
            .args(args)
            .output()
            .unwrap();
        assert_eq!(output.status.code(), Some(code), "{args:?}: {output:?}");
        assert!(output.stderr.is_empty(), "{args:?}: {output:?}");
        serde_json::from_slice::<Value>(&output.stdout).unwrap()
    };
    call(&["init"], 0);
    for (id, due) in [
        ("plan:z-blocked", Some(0_i64)),
        ("plan:a-ready", Some(1)),
        ("plan:b-ready", Some(1)),
        ("plan:canceled", Some(0)),
        ("plan:future", Some(4_102_444_800)),
        ("plan:manual", None),
        ("plan:old", Some(0)),
    ] {
        let suffix = id.strip_prefix("plan:").unwrap();
        let grant = format!("grant:{suffix}");
        fs::write(
            &file,
            serde_json::json!({
                "format": "paos-local-plan-1", "plan_id": id, "not_before_utc": due,
                "steps": [{"invocation_id": format!("inv:{suffix}"), "grant_id": grant}],
            })
            .to_string(),
        )
        .unwrap();
        call(&["stage-plan", file.to_str().unwrap()], 0);
        if suffix != "z-blocked" {
            call(&["grant", &grant, "120", "1"], 0);
        }
    }
    call(&["cancel-plan", "plan:canceled"], 0);
    call(&["resume-plan", "plan:old"], 0);
    let first = call(&["run-due", "2"], 1);
    assert_eq!(first["status"], "stopped");
    assert_eq!(first["plans"][0]["plan_id"], "plan:z-blocked");
    assert_eq!(first["plans"][0]["failed"]["code"], "PERMISSION_DENIED");
    assert_eq!(first["plans"][1]["plan_id"], "plan:a-ready");
    assert_eq!(first["plans"][1]["status"], "succeeded");
    assert_eq!(
        first["next_cursor"],
        serde_json::json!({"plan_id":"plan:a-ready","not_before_utc":1})
    );
    let second = call(&["run-due", "2", "1", "plan:a-ready"], 0);
    assert_eq!(second["plans"].as_array().unwrap().len(), 1);
    assert_eq!(second["plans"][0]["plan_id"], "plan:b-ready");
    assert_eq!(second["plans"][0]["status"], "succeeded");
    assert!(second["next_cursor"].is_null());
    assert_eq!(call(&["status"], 0)["consumed_calls"], 3);

    let retry = call(&["run-due", "25"], 1);
    assert_eq!(retry["plans"].as_array().unwrap().len(), 1);
    assert_eq!(retry["plans"][0]["plan_id"], "plan:z-blocked");
    call(&["grant", "grant:z-blocked", "120", "1"], 0);
    assert_eq!(
        call(&["run-due", "25"], 0)["plans"][0]["status"],
        "succeeded"
    );
    let state = call(&["status"], 0);
    assert_eq!(state["completed_invocations"], 4);
    assert_eq!(state["consumed_calls"], 4);
    assert_eq!(call(&["run-due", "25"], 0)["plans"], serde_json::json!([]));
    for id in ["plan:future", "plan:manual", "plan:canceled"] {
        assert_eq!(call(&["plan-status", id], 0)["confirmed_steps"], 0);
    }
}

#[test]
fn snapshot_is_inspectable_and_cannot_activate_saved_grants() {
    let dir = std::env::temp_dir().join(format!("paos-cli-snapshot-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let _cleanup = Cleanup(dir.clone());
    let db = dir.join("pilot.db");
    let snapshot = dir.join("pilot snapshot.sqlite");
    let path = snapshot.to_str().unwrap();
    let reserved = dir.join("already-present");
    fs::write(&reserved, "original").unwrap();
    let run = |db: &Path, args: &[&str], expected| {
        let output = Command::new(env!("CARGO_BIN_EXE_paos"))
            .arg(db)
            .args(args)
            .output()
            .unwrap();
        assert_eq!(output.status.code(), Some(expected), "{args:?}: {output:?}");
        let bytes = if expected == 0 {
            &output.stdout
        } else {
            &output.stderr
        };
        serde_json::from_slice::<Value>(bytes).unwrap()
    };
    run(&db, &["init"], 0);
    // An ordinary database reaches the upgrade handler and stays unchanged.
    let before = fs::read(&db).unwrap();
    assert_eq!(run(&db, &["storage-upgrade"], 1)["error"], "UNSUPPORTED");
    assert_eq!(
        run(&db, &["storage-upgrade", "extra"], 1)["error"],
        "INVALID_ARGUMENT"
    );
    assert_eq!(fs::read(&db).unwrap(), before);
    run(&db, &["grant", "grant:before-snapshot", "120", "2"], 0);
    run(&db, &["invoke", "grant:before-snapshot", "req:recorded"], 0);
    let original = run(&db, &["status"], 0);
    assert_eq!(original["consumed_calls"], 1);

    let summary = run(&db, &["snapshot", path], 0);
    assert_eq!(summary["format"], "pilot-snapshot-2");
    assert_eq!(summary["source_format"], "pilot-3");
    assert_eq!(summary["integrity"], "ok");
    assert_eq!(summary["audit_watermark"], 3);
    assert_eq!(summary["status"], original);
    assert_eq!(run(&snapshot, &["snapshot-info"], 0), summary);
    assert_eq!(run(&db, &["snapshot-info"], 1)["error"], "VERSION_MISMATCH");
    let archived_export = run(&snapshot, &["audit-export"], 0);
    assert_eq!(archived_export["format"], "paos-local-audit-export-1");
    assert_eq!(archived_export["source"], "snapshot");
    assert_eq!(archived_export["event_count"], 3);
    assert_eq!(
        archived_export["events"][2]["action"],
        "invocation.complete"
    );

    run(&db, &["revoke", "grant:before-snapshot"], 0);
    let live_export = run(&db, &["audit-export"], 0);
    assert_eq!(live_export["source"], "active");
    assert_eq!(live_export["event_count"], 4);
    let live = run(&db, &["run-history", "run:req:recorded", "1"], 0);
    assert_eq!(live["source"], "active");
    assert_eq!(live["invocation"]["grant_revoked"], true);
    assert_eq!(live["invocation"]["reading"]["temperature"], 25.3);
    assert_eq!(live["events"][0]["action"], "invocation.authorize");
    assert_eq!(live["next_cursor"], 2);
    let lifecycle = run(&db, &["run-events", "run:req:recorded", "2"], 0);
    assert_eq!(lifecycle["history_complete"], true);
    assert_eq!(lifecycle["high_water"], 7);
    assert_eq!(lifecycle["events"].as_array().unwrap().len(), 2);
    assert_eq!(lifecycle["events"][0]["event_type"], "run.created");
    assert_eq!(lifecycle["events"][1]["sequence"], 2);
    assert_eq!(lifecycle["next_cursor"], 2);
    let lifecycle_tail = run(&db, &["run-events", "run:req:recorded", "10", "2"], 0);
    assert_eq!(lifecycle_tail["events"].as_array().unwrap().len(), 5);
    assert!(lifecycle_tail["next_cursor"].is_null());
    let archived = run(&snapshot, &["run-history", "run:req:recorded", "1", "2"], 0);
    assert_eq!(archived["source"], "snapshot");
    assert_eq!(archived["invocation"]["grant_revoked"], false);
    assert_eq!(
        archived["invocation"]["reading"],
        live["invocation"]["reading"]
    );
    assert_eq!(archived["events"][0]["action"], "invocation.complete");
    assert!(archived["next_cursor"].is_null());
    assert_eq!(
        run(&snapshot, &["run-history", "run:missed", "1"], 1)["error"],
        "NOT_FOUND"
    );
    assert_eq!(
        run(
            &snapshot,
            &["run-history", "run:req:recorded", "1", "-1"],
            1
        )["error"],
        "INVALID_ARGUMENT"
    );
    let newer = dir.join("newer.sqlite");
    let newer_path = newer.to_str().unwrap();
    run(&db, &["snapshot", newer_path], 0);
    let forward = run(&snapshot, &["snapshot-compare", newer_path], 0);
    assert_eq!(forward["continuous"], true);
    assert_eq!(forward["candidate_audit_watermark"], 4);
    let backwards = Command::new(env!("CARGO_BIN_EXE_paos"))
        .arg(&newer)
        .args(["snapshot-compare", path])
        .output()
        .unwrap();
    assert_eq!(backwards.status.code(), Some(1));
    assert!(backwards.stderr.is_empty());
    let divergence: Value = serde_json::from_slice(&backwards.stdout).unwrap();
    assert_eq!(divergence["continuous"], false);
    assert_eq!(divergence["checks"]["audit_prefix"], false);
    assert_eq!(divergence["checks"]["grant_quota_and_revocation"], false);
    assert_eq!(
        run(&snapshot, &["snapshot-compare", db.to_str().unwrap()], 1)["error"],
        "VERSION_MISMATCH"
    );
    for args in [
        &["status"][..],
        &["invoke", "grant:before-snapshot", "req:unspent"][..],
        &["init"][..],
    ] {
        assert_eq!(run(&snapshot, args, 1)["error"], "VERSION_MISMATCH");
    }
    assert_eq!(run(&db, &["snapshot", path], 1)["error"], "CONFLICT");
    assert_eq!(
        run(&db, &["snapshot", reserved.to_str().unwrap()], 1)["error"],
        "CONFLICT"
    );
    assert_eq!(fs::read_to_string(reserved).unwrap(), "original");
    let sidecar = dir.join("unrelated.sqlite-WAL");
    assert_eq!(
        run(&db, &["snapshot", sidecar.to_str().unwrap()], 1)["error"],
        "INVALID_ARGUMENT"
    );
    assert!(!sidecar.exists());
    assert_eq!(run(&snapshot, &["snapshot-info"], 0), summary);
    let missing_parent = dir.join("missing").join("snapshot.sqlite");
    assert_eq!(
        run(&db, &["snapshot", missing_parent.to_str().unwrap()], 1)["error"],
        "NOT_FOUND"
    );
    assert!(!missing_parent.exists());
    assert!(!fs::read_dir(&dir).unwrap().any(|entry| {
        entry
            .unwrap()
            .file_name()
            .to_string_lossy()
            .starts_with(".paos-snapshot-")
    }));
}

#[test]
fn cli_separate_process_smoke() {
    let dir = std::env::temp_dir().join(format!("paos-cli-smoke-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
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
    let missing_export_db = run(&["audit-export"]);
    assert!(!missing_export_db.status.success());
    let error: Value = serde_json::from_slice(&missing_export_db.stderr).unwrap();
    assert_eq!(error["error"], "NOT_FOUND");
    let missing_discover_db = run(&["discover"]);
    assert!(!missing_discover_db.status.success());
    let error: Value = serde_json::from_slice(&missing_discover_db.stderr).unwrap();
    assert_eq!(error["error"], "NOT_FOUND");
    assert!(!db.exists());
    let empty_db = dir.join("empty.db");
    File::create(&empty_db).unwrap();
    let invalid = run_on(&empty_db, &["audit", "bad-cursor", "1"]);
    assert!(!invalid.status.success());
    let error: Value = serde_json::from_slice(&invalid.stderr).unwrap();
    assert_eq!(error["error"], "INVALID_ARGUMENT");
    for args in [
        &["audit", "0", "1"][..],
        &["discover"][..],
        &["status"][..],
        &["runs", "1"][..],
        &["run-status", "run:cli"][..],
        &["grant", "grant:cli", "60", "1"][..],
        &["invoke", "grant:cli", "req:cli"][..],
        &["revoke", "grant:cli"][..],
        &["cancel-run", "run:cli"][..],
    ] {
        let output = run_on(&empty_db, args);
        assert_eq!(output.status.code(), Some(1), "{args:?}");
        let error: Value = serde_json::from_slice(&output.stderr).unwrap();
        assert_eq!(error["error"], "VERSION_MISMATCH", "{args:?}");
        assert_eq!(fs::metadata(&empty_db).unwrap().len(), 0, "{args:?}");
    }
    assert!(run_on(&empty_db, &["init"]).status.success());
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
    let (reader, writer) = std::io::pipe().unwrap();
    drop(reader);
    let lost_revocation = Command::new(env!("CARGO_BIN_EXE_paos"))
        .arg(&db)
        .args(["revoke", "grant:cli"])
        .stdout(writer)
        .output()
        .unwrap();
    assert_eq!(lost_revocation.status.code(), Some(1));
    let error: Value = serde_json::from_slice(&lost_revocation.stderr).unwrap();
    assert_eq!(error["error"], "UNAVAILABLE");
    let denied = run(&["invoke", "grant:cli", "req:cli"]);
    assert!(!denied.status.success());
    let val: Value = serde_json::from_slice(&denied.stderr).unwrap();
    assert_eq!(val["error"].as_str(), Some("REVOKED"));
    let retry = run(&["revoke", "grant:cli"]);
    assert!(retry.status.success());
    let receipt: Value = serde_json::from_slice(&retry.stdout).unwrap();
    assert_eq!(receipt["grant_id"], "grant:cli");
    assert_eq!(receipt["status"], "revoked");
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

    let export_output = run(&["audit-export"]);
    assert!(
        export_output.status.success(),
        "{}",
        String::from_utf8_lossy(&export_output.stderr)
    );
    let export: Value = serde_json::from_slice(&export_output.stdout).unwrap();
    assert_eq!(export["format"], "paos-local-audit-export-1");
    assert_eq!(export["mode"], "LOCAL_SIMULATION_ONLY");
    assert_eq!(export["source"], "active");
    assert_eq!(export["event_count"], 7);
    let mut expected = first_page.clone();
    expected.extend(next_page.clone());
    assert_eq!(export["events"].as_array().unwrap(), &expected);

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
    assert_invalid_audit(&["audit-export", "unexpected"]);
}

#[test]
fn committed_reply_can_be_replayed_after_stdout_write_failure() {
    let dir = std::env::temp_dir().join(format!("paos-lost-reply-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let _cleanup = Cleanup(dir.clone());
    let db = dir.join("pilot.db");
    let command = || {
        let mut child = Command::new(env!("CARGO_BIN_EXE_paos"));
        child.arg(&db);
        child
    };
    let run_json = |args: &[&str]| {
        let output = command().args(args).output().unwrap();
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        serde_json::from_slice::<Value>(&output.stdout).unwrap()
    };

    run_json(&["init"]);
    run_json(&["grant", "grant:lost-reply", "120", "1"]);
    let invocation_id = format!("req:{}", "x".repeat(92));
    let run_id = format!("run:{invocation_id}");
    let request = ["invoke", "grant:lost-reply", &invocation_id];

    // Close the reader before starting the child so writing fails on both
    // Windows and Unix, without a race to close a running process's pipe.
    let (reader, writer) = std::io::pipe().unwrap();
    drop(reader);
    let failure = command().args(request).stdout(writer).output().unwrap();
    assert_eq!(
        failure.status.code(),
        Some(1),
        "{}",
        String::from_utf8_lossy(&failure.stderr)
    );
    let error: Value = serde_json::from_slice(&failure.stderr).unwrap();
    assert_eq!(error["error"], "UNAVAILABLE");
    assert_eq!(error["mode"], "LOCAL_SIMULATION_ONLY");
    let committed = run_json(&["status"]);
    assert_eq!(committed["completed_invocations"], 1);
    assert_eq!(committed["consumed_calls"], 1);
    assert_eq!(
        run_json(&["run-status", &run_id]),
        serde_json::json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "run_id": run_id,
            "run_status": "succeeded",
            "invocation_id": invocation_id,
            "invocation_status": "succeeded",
        })
    );
    assert_eq!(
        run_json(&["runs", "1"]),
        serde_json::json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "runs": [{"run_id": run_id, "run_status": "succeeded"}],
            "next_cursor": null,
        })
    );
    assert_eq!(
        run_json(&["runs", "1", &run_id])["runs"],
        serde_json::json!([])
    );
    assert_eq!(run_json(&["status"]), committed);
    let missing = command()
        .args(["run-status", "run:absent"])
        .output()
        .unwrap();
    assert_eq!(missing.status.code(), Some(1));
    let error: Value = serde_json::from_slice(&missing.stderr).unwrap();
    assert_eq!(error["error"], "NOT_FOUND");

    let replay = run_json(&request);
    assert_eq!(replay["invocation_id"], invocation_id);
    assert_eq!(replay["replayed"], true);
    assert_eq!(replay["result"]["simulated"], true);
    let status = run_json(&["status"]);
    assert_eq!(status["consumed_calls"], 1);
    assert_eq!(status["completed_invocations"], 1);
    assert_eq!(status["runs"], 1);

    let audit = run_json(&["audit", "0", "10"]);
    let events = audit["events"].as_array().unwrap();
    let actions: Vec<_> = events
        .iter()
        .map(|event| event["action"].as_str().unwrap())
        .collect();
    assert_eq!(
        actions,
        [
            "grant.issue",
            "invocation.authorize",
            "invocation.complete",
            "invocation.replay"
        ]
    );
    assert_eq!(events[2]["request_id"], invocation_id);
    assert_eq!(events[3]["request_id"], invocation_id);
    assert!(events[2]["seq"].as_u64().unwrap() < events[3]["seq"].as_u64().unwrap());
}
