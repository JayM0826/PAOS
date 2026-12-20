//! Explicit recovery on a quiescent domain. / 显式恢复已停止派发的静默域。
use super::{emit, Error, Result};
use rusqlite::Connection;
use serde_json::{json, Value};

// Stream IDs before changing the source table. Check both counts and the
// postcondition so a silently skipped update cannot commit its audit trail.
// 先逐条记录标识，再更新源表。核对行数并复查，避免静默跳行后仍提交审计记录。
fn transition(db: &Connection, select: &str, event: &str, update: &str) -> Result<usize> {
    let mut subjects = db.prepare(select)?;
    let mut count = 0;
    for subject in subjects.query_map([], |r| r.get::<_, String>(0))? {
        emit(db, event, &subject?)?;
        count += 1;
    }
    if db.execute(update, [])? != count || subjects.exists([])? {
        return Err(Error::Corrupt);
    }
    Ok(count)
}

/// The operator stops workers first. The caller owns one immediate transaction.
/// 操作者先停工，调用方负责整个恢复过程的单个立即事务。
pub(super) fn recover(db: &Connection) -> Result<Value> {
    if db.is_autocommit() {
        return Err(Error::Corrupt);
    }
    // Include unsubmitted grants and count each grant only once, even when
    // both its task and its service are interrupted. Keep all holds intact.
    // 含尚未提交任务的授权。任务和服务同时中断时授权只计一次，保留全部预留。
    let revoked = transition(
        db,
        "SELECT id FROM grants WHERE active=1 ORDER BY id",
        "revoke",
        "UPDATE grants SET active=0 WHERE active=1",
    )?;
    let interrupted = transition(
        db,
        "SELECT id FROM tasks WHERE state='RUNNING' ORDER BY seq",
        "task.interrupted",
        "UPDATE tasks SET state='UNKNOWN' WHERE state='RUNNING'",
    )?;
    let stopped = transition(
        db,
        "SELECT id FROM services WHERE state='RUNNING' ORDER BY id",
        "stop_service",
        "UPDATE services SET state='STOPPED' WHERE state='RUNNING'",
    )?;
    Ok(json!({"interrupted":interrupted,"revoked":revoked,"stopped":stopped}))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::system::System;

    const RECOVER: &str = r#"{"op":"recover_interrupted"}"#;
    const FINISH: &str = r#"{"op":"finish","id":"t","index":0,"result":"done"}"#;

    fn call(s: &mut System, command: Value) -> Value {
        s.execute_json(&command.to_string()).unwrap()
    }

    fn setup(s: &mut System) {
        for cmd in [
            json!({"op":"enroll","id":"u","kind":"user"}),
            json!({"op":"enroll","id":"d","kind":"device"}),
            json!({"op":"register","id":"r","device":"d","capability":"stats.median"}),
            json!({"op":"start_service","id":"r"}),
        ] {
            call(s, cmd);
        }
    }

    fn submit(s: &mut System, id: &str) {
        call(
            s,
            json!({"op":"grant","id":id,"actor":"u","service":"r","task":id}),
        );
        call(
            s,
            json!({"op":"submit","id":id,"actor":"u","priority":1,
                       "steps":[{"service":"r","grant":id}]}),
        );
    }

    fn running() -> System {
        let mut s = System::memory().unwrap();
        setup(&mut s);
        submit(&mut s, "t");
        call(&mut s, json!({"op":"claim","id":"t"}));
        s
    }

    #[test]
    fn audit_once_and_never_reenable_old_work() {
        let mut s = running();
        s.execute_json(FINISH).unwrap();
        for id in ["a", "b", "q"] {
            submit(&mut s, id);
        }
        for id in ["a", "b"] {
            call(&mut s, json!({"op":"claim","id":id}));
        }
        call(&mut s, json!({"op":"revoke","id":"b"}));
        call(
            &mut s,
            json!({"op":"grant","id":"x","actor":"u","service":"r","task":"future"}),
        );
        for id in ["failed", "idle"] {
            call(
                &mut s,
                json!({"op":"register","id":id,"device":"d","capability":"read"}),
            );
            call(&mut s, json!({"op":"start_service","id":id}));
        }
        call(&mut s, json!({"op":"fail_service","id":"failed"}));
        let before = call(&mut s, json!({"op":"status"}));
        assert_eq!(
            s.execute_json(RECOVER).unwrap(),
            json!({"interrupted":2,"revoked":3,"stopped":2})
        );
        assert_eq!(
            s.execute_json(RECOVER).unwrap(),
            json!({"interrupted":0,"revoked":0,"stopped":0})
        );
        let page = call(
            &mut s,
            json!({"op":"events","after":before["events"],"limit":100}),
        );
        let audit: Vec<_> = page["events"]
            .as_array()
            .unwrap()
            .iter()
            .map(|e| (e["kind"].as_str().unwrap(), e["subject"].as_str().unwrap()))
            .collect();
        assert_eq!(
            audit,
            [
                ("revoke", "a"),
                ("revoke", "q"),
                ("revoke", "x"),
                ("task.interrupted", "a"),
                ("task.interrupted", "b"),
                ("stop_service", "idle"),
                ("stop_service", "r")
            ]
        );
        let services = call(&mut s, json!({"op":"list_services"}));
        assert_eq!(services["services"][0]["state"], "FAILED");
        assert_eq!(services["services"][1]["state"], "STOPPED");
        assert_eq!(services["services"][2]["state"], "STOPPED");
        call(&mut s, json!({"op":"start_service","id":"r"}));
        assert_eq!(s.claim_next().unwrap(), None);
        for (id, state) in [("a", "UNKNOWN"), ("b", "UNKNOWN"), ("q", "READY")] {
            assert_eq!(
                call(&mut s, json!({"op":"inspect","id":id}))["state"],
                state
            );
        }
        assert_eq!(
            call(&mut s, json!({"op":"inspect","id":"t"}))["result"],
            "done"
        );
        let stale = json!({"op":"submit","id":"future","actor":"u","priority":1,
            "steps":[{"service":"r","grant":"x"}]});
        assert_eq!(s.execute_json(&stale.to_string()), Err(Error::Denied));
        call(&mut s, json!({"op":"cancel","id":"q"}));
        submit(&mut s, "fresh");
        assert_eq!(s.claim_next().unwrap().unwrap().0, "fresh");
    }

    #[test]
    fn disputed_holds_require_separate_reconciliation() {
        let mut s = running();
        call(
            &mut s,
            json!({"op":"account","id":"acct","actor":"u","limit":100}),
        );
        let key = |op: &str, invocation: &str| {
            json!({"op":op,"account":"acct","task":"t","index":0,
                "invocation":invocation,"binding":"a".repeat(64)})
        };
        let balance = json!({"op":"balance","account":"acct"});
        for invocation in ["pending", "sent"] {
            let mut reserve = key("reserve", invocation);
            reserve["ceiling"] = json!(40);
            call(&mut s, reserve);
        }
        call(&mut s, key("start_hold", "sent"));
        s.execute_json(RECOVER).unwrap();
        assert_eq!(call(&mut s, balance.clone())["remaining"], 20);
        for (id, state) in [("pending", "RESERVED"), ("sent", "STARTED")] {
            assert_eq!(
                call(
                    &mut s,
                    json!({"op":"hold","account":"acct","invocation":id})
                )["state"],
                state
            );
        }
        assert_eq!(
            s.execute_json(&key("start_hold", "pending").to_string()),
            Err(Error::Denied)
        );
        call(&mut s, key("cancel_hold", "pending"));
        let mut settle = key("settle", "sent");
        settle["actual"] = json!(15);
        call(&mut s, settle);
        assert_eq!(call(&mut s, balance)["remaining"], 85);
        assert_eq!(s.execute_json(FINISH), Err(Error::Denied));
    }

    #[test]
    fn missed_audit_or_update_rolls_back_every_transition() {
        for fault in [
            "INSERT ON events WHEN NEW.kind='stop_service'",
            "UPDATE OF active ON grants",
            "UPDATE OF state ON tasks",
            "UPDATE OF state ON services",
        ] {
            let mut s = running();
            let before = call(&mut s, json!({"op":"status"}));
            s.db.execute_batch(&format!(
                "CREATE TRIGGER skip BEFORE {fault} BEGIN SELECT RAISE(IGNORE); END;"
            ))
            .unwrap();
            assert!(s.execute_json(RECOVER).is_err());
            assert_eq!(call(&mut s, json!({"op":"status"})), before);
            call(&mut s, json!({"op":"check","id":"t","index":0}));
            s.db.execute_batch("DROP TRIGGER skip").unwrap();
            assert_eq!(
                s.execute_json(RECOVER).unwrap(),
                json!({"interrupted":1,"revoked":1,"stopped":1})
            );
        }
    }

    #[test]
    fn retain_enrollment_and_completed_steps_without_replaying_the_tail() {
        let mut s = System::memory().unwrap();
        setup(&mut s);
        for (id, fingerprint) in [("u", "a".repeat(64)), ("d", "b".repeat(64))] {
            call(
                &mut s,
                json!({"op":"bind_identity","id":id,"fingerprint":fingerprint}),
            );
        }
        for id in ["first", "second"] {
            call(
                &mut s,
                json!({"op":"trusted_grant","id":id,"actor":"u","service":"r","task":"t",
                "user_epoch":1,"user_fingerprint":"a".repeat(64),
                "device_epoch":1,"device_fingerprint":"b".repeat(64)}),
            );
        }
        call(
            &mut s,
            json!({"op":"submit","id":"t","actor":"u","priority":1,"steps":[
            {"service":"r","grant":"first"},{"service":"r","grant":"second"}]}),
        );
        s.claim_next().unwrap().unwrap();
        s.execute_json(FINISH).unwrap();
        s.claim_next().unwrap().unwrap();
        assert_eq!(
            s.execute_json(RECOVER).unwrap(),
            json!({"interrupted":1,"revoked":2,"stopped":1})
        );
        let receipt = call(&mut s, json!({"op":"inspect","id":"t","receipts":true}));
        assert_eq!(receipt["state"], "UNKNOWN");
        assert_eq!(receipt["steps"][0]["result"], "done");
        assert!(receipt["steps"][1]["result"].is_null());
        for (id, fingerprint) in [("u", "a".repeat(64)), ("d", "b".repeat(64))] {
            call(
                &mut s,
                json!({"op":"verify_identity","id":id,"epoch":1,"fingerprint":fingerprint}),
            );
        }
        call(&mut s, json!({"op":"start_service","id":"r"}));
        assert_eq!(
            s.execute_json(r#"{"op":"finish","id":"t","index":1,"result":"late"}"#),
            Err(Error::Denied)
        );
    }

    #[test]
    fn old_worker_finish_and_restart_serialize_across_connections() {
        use std::{fs, os::unix::fs::DirBuilderExt, sync::Barrier, thread};

        let dir = std::env::temp_dir()
            .canonicalize()
            .unwrap()
            .join(format!("paos-restart-{}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&dir).unwrap();
        let path = dir.join("core.db");
        let mut worker = System::create(&path).unwrap();
        setup(&mut worker);
        submit(&mut worker, "t");
        worker.claim_next().unwrap().unwrap();
        let mut operator = System::open(&path, false).unwrap();
        assert_eq!(
            operator.execute_json(r#"{"op":"recover_interrupted","force":true}"#),
            Err(Error::Invalid)
        );
        let gate = Barrier::new(2);
        let (finish, result) = thread::scope(|scope| {
            let reply = scope.spawn(|| {
                gate.wait();
                worker.execute_json(FINISH)
            });
            gate.wait();
            let result = operator.execute_json(RECOVER).unwrap();
            (reply.join().unwrap(), result)
        });
        drop(worker);
        drop(operator);
        let mut read = System::open(&path, true).unwrap();
        assert_eq!(read.execute_json(RECOVER), Err(Error::Denied));
        let receipt = call(&mut read, json!({"op":"inspect","id":"t","receipts":true}));
        if finish.is_ok() {
            assert_eq!(result, json!({"interrupted":0,"revoked":0,"stopped":1}));
            assert_eq!(receipt["state"], "DONE");
            assert_eq!(receipt["steps"][0]["result"], "done");
        } else {
            assert_eq!(finish, Err(Error::Denied));
            assert_eq!(result, json!({"interrupted":1,"revoked":1,"stopped":1}));
            assert_eq!(receipt["state"], "UNKNOWN");
            assert!(receipt["steps"][0]["result"].is_null());
        }
        drop(read);
        fs::remove_file(path).unwrap();
        fs::remove_dir(dir).unwrap();
    }
}
