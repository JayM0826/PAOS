//! Trusted operator registry. A service ID fixes one device and capability for life.
//! A running entry is eligible for dispatch, not evidence that a process is healthy.
//! 受信操作者登记表。服务 ID 终身绑定设备与能力。可派发状态不证明进程健康。

use super::{emit, id, identity, Error, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde::Deserialize;
use serde_json::{json, Value};

// Keep retired identities and uninstalled deployments for historical receipts.
// 退役身份和已卸载实例保留为历史回执依据，不能重新绑定旧 ID。
pub(super) const SCHEMA: &str = "
CREATE TABLE principals(
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind IN ('user','device')),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
) STRICT;
CREATE TABLE services(
    id TEXT PRIMARY KEY,
    device TEXT NOT NULL REFERENCES principals(id),
    capability TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'STOPPED'
        CHECK(state IN ('STOPPED','RUNNING','FAILED','UNINSTALLED'))
) STRICT;
CREATE TABLE grants(
    id TEXT PRIMARY KEY,
    actor TEXT NOT NULL REFERENCES principals(id),
    service TEXT NOT NULL REFERENCES services(id),
    task TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
) STRICT;
CREATE INDEX services_device ON services(device);
CREATE INDEX grants_task ON grants(task);
CREATE INDEX grants_service ON grants(service);
CREATE INDEX grants_actor ON grants(actor);

CREATE VIEW live_grants AS
    SELECT g.id,g.actor,g.task,g.service FROM grants g
    JOIN principals u ON u.id=g.actor AND u.kind='user' AND u.active=1
    JOIN services s ON s.id=g.service AND s.state='RUNNING'
    JOIN principals d ON d.id=s.device AND d.kind='device' AND d.active=1
    WHERE g.active=1;
";

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Command {
    Enroll {
        id: String,
        kind: String,
    },
    Retire {
        id: String,
    },
    Register {
        id: String,
        device: String,
        capability: String,
    },
    StartService {
        id: String,
    },
    StopService {
        id: String,
    },
    FailService {
        id: String,
    },
    RecoverService {
        id: String,
    },
    Uninstall {
        id: String,
    },
    Grant {
        id: String,
        actor: String,
        service: String,
        task: String,
    },
    TrustedGrant {
        id: String,
        actor: String,
        service: String,
        task: String,
        user_epoch: i64,
        user_fingerprint: String,
        device_epoch: i64,
        device_fingerprint: String,
    },
    Revoke {
        id: String,
    },
    ListServices {
        #[serde(default)]
        after: String,
        #[serde(default = "page_size")]
        limit: i64,
    },
}

fn page_size() -> i64 {
    100
}

pub(super) fn authorize(
    db: &Connection,
    grant: &str,
    actor: &str,
    task: &str,
    service: &str,
) -> Result<()> {
    for key in [grant, actor, task, service] {
        id(key)?;
    }
    let allowed: bool = db.query_row(
        "SELECT EXISTS(SELECT 1 FROM live_grants WHERE id=? AND actor=? AND task=? AND service=?)",
        params![grant, actor, task, service],
        |row| row.get(0),
    )?;
    if !allowed {
        return Err(Error::Denied);
    }
    Ok(())
}

// A trigger can silently skip one row. Keep the transition and all its
// invalidations atomic. Predicates are constants; only the bound key is input.
// 触发器可能静默跳行。状态转换与全部撤权必须原子提交。条件固定，只绑定输入值。
fn revoke_matching(db: &Connection, predicate: &'static str, key: &str) -> Result<usize> {
    let scope = format!("WHERE active=1 AND ({predicate})");
    let changed = db.execute(&format!("UPDATE grants SET active=0 {scope}"), [key])?;
    if db.query_row(
        &format!("SELECT EXISTS(SELECT 1 FROM grants {scope})"),
        [key],
        |r| r.get::<_, bool>(0),
    )? {
        return Err(Error::Corrupt);
    }
    Ok(changed)
}

/// Called in the transaction that closes a task. / 与任务结束共用事务。
pub(super) fn revoke_task(db: &Connection, task: &str) -> Result<()> {
    id(task)?;
    if revoke_matching(db, "task=?1", task)? > 0 {
        emit(db, "revoke_task", task)?;
    }
    Ok(())
}

pub(super) fn revoke_principal(db: &Connection, principal: &str) -> Result<()> {
    revoke_matching(
        db,
        "actor=?1 OR service IN (SELECT id FROM services WHERE device=?1)",
        principal,
    )?;
    Ok(())
}

pub(super) fn stop_services(db: &Connection, principal: &str) -> Result<()> {
    db.execute(
        "UPDATE services SET state='STOPPED' WHERE device=? AND state IN ('RUNNING','FAILED')",
        [principal],
    )?;
    if db.query_row(
        "SELECT EXISTS(SELECT 1 FROM services WHERE device=? AND state IN ('RUNNING','FAILED'))",
        [principal],
        |r| r.get::<_, bool>(0),
    )? {
        return Err(Error::Corrupt);
    }
    Ok(())
}

pub(super) fn changed(count: usize) -> Result<()> {
    match count {
        1 => Ok(()),
        0 => Err(Error::Conflict),
        _ => Err(Error::Corrupt),
    }
}

fn lifecycle(db: &Connection, service: &str, op: &str, from: &str, to: &str) -> Result<()> {
    id(service)?;
    changed(db.execute(
        "UPDATE services SET state=?1 WHERE id=?2
         AND (state=?3 OR (?1='UNINSTALLED' AND state='FAILED'))
         AND (?1!='RUNNING' OR EXISTS(
             SELECT 1 FROM principals WHERE id=services.device AND kind='device' AND active=1
             AND NOT EXISTS(SELECT 1 FROM identities WHERE principal=services.device AND suspended=1)
         ))",
        params![to, service, from],
    )?)?;
    if to != "RUNNING" {
        // Restart and recovery cannot resurrect a stale grant.
        // 重启和故障恢复均不能使旧授权重新生效。
        revoke_matching(db, "service=?1", service)?;
    }
    emit(db, op, service)
}

fn list_services(db: &Connection, after: &str, limit: i64) -> Result<Value> {
    // A nonempty cursor is the last service ID on the preceding page.
    // 非空游标为上一页最后一个服务 ID。
    if !after.is_empty() {
        id(after)?;
    }
    super::ensure((1..=page_size()).contains(&limit))?;
    let mut statement = db.prepare(
        "SELECT id,device,capability,state FROM services WHERE id>?1 ORDER BY id LIMIT ?2",
    )?;
    let rows = statement.query_map(params![after, limit], |row| {
        Ok(json!({
            "id": row.get::<_, String>(0)?,
            "device": row.get::<_, String>(1)?,
            "capability": row.get::<_, String>(2)?,
            "state": row.get::<_, String>(3)?,
        }))
    })?;
    Ok(json!({"services": rows.collect::<rusqlite::Result<Vec<_>>>()?}))
}

struct Observations<'a> {
    user: (i64, &'a str),
    device: (i64, &'a str),
}

// Both paths resolve the deployed device in the same transaction as issuance.
// 两种授权都在签发事务内查询服务真实所属设备。
fn issue(
    db: &Connection,
    grant: &str,
    actor: &str,
    service: &str,
    task: &str,
    observed: Option<Observations<'_>>,
) -> Result<()> {
    for key in [grant, actor, service, task] {
        id(key)?;
    }
    let device: String = db
        .query_row(
            "SELECT s.device FROM services s JOIN principals d ON s.device=d.id
         WHERE s.id=? AND s.state='RUNNING' AND d.kind='device' AND d.active=1",
            [service],
            |r| r.get(0),
        )
        .optional()?
        .ok_or(Error::Denied)?;
    let event = if let Some(Observations {
        user: (ue, uf),
        device: (de, df),
    }) = observed
    {
        identity::verify(db, actor, ue, uf)?;
        identity::verify(db, &device, de, df)?;
        "trusted_grant"
    } else {
        if db.query_row(
            "SELECT EXISTS(SELECT 1 FROM identities WHERE principal IN (?,?))",
            [actor, &device],
            |r| r.get::<_, bool>(0),
        )? {
            return Err(Error::Denied);
        }
        "grant"
    };
    // Grants precede submission. / 已存在的任务不再接受任何新授权。
    if db.execute(
        "INSERT INTO grants(id,actor,service,task)
         SELECT ?1,?2,?3,?4 WHERE NOT EXISTS(SELECT 1 FROM tasks WHERE id=?4)
         AND EXISTS(SELECT 1 FROM principals WHERE id=?2 AND kind='user' AND active=1)
         ON CONFLICT(id) DO NOTHING",
        params![grant, actor, service, task],
    )? != 1
    {
        return Err(Error::Denied);
    }
    emit(db, event, grant)
}

pub(super) fn apply(db: &Connection, cmd: Command) -> Result<Value> {
    use Command::*;
    match cmd {
        Enroll {
            id: principal,
            kind,
        } => {
            id(&principal)?;
            if !matches!(kind.as_str(), "user" | "device") {
                return Err(Error::Invalid);
            }
            changed(db.execute(
                "INSERT INTO principals(id,kind) VALUES (?,?) ON CONFLICT(id) DO NOTHING",
                params![principal, kind],
            )?)?;
            emit(db, "enroll", &principal)?;
        }
        Retire { id: principal } => {
            id(&principal)?;
            changed(db.execute(
                "UPDATE principals SET active=0 WHERE id=? AND active=1",
                [&principal],
            )?)?;
            stop_services(db, &principal)?;
            revoke_principal(db, &principal)?;
            emit(db, "retire", &principal)?;
        }
        Register {
            id: service,
            device,
            capability,
        } => {
            for key in [&service, &device, &capability] {
                id(key)?;
            }
            changed(db.execute(
                "INSERT INTO services(id,device,capability)
                 SELECT ?1,id,?3 FROM principals WHERE id=?2 AND kind='device' AND active=1
                 AND NOT EXISTS(SELECT 1 FROM identities WHERE principal=?2 AND suspended=1)
                 ON CONFLICT(id) DO NOTHING",
                params![service, device, capability],
            )?)?;
            emit(db, "register", &service)?;
        }
        StartService { id } => lifecycle(db, &id, "start_service", "STOPPED", "RUNNING")?,
        StopService { id } => lifecycle(db, &id, "stop_service", "RUNNING", "STOPPED")?,
        FailService { id } => lifecycle(db, &id, "fail_service", "RUNNING", "FAILED")?,
        RecoverService { id } => lifecycle(db, &id, "recover_service", "FAILED", "RUNNING")?,
        Uninstall { id } => lifecycle(db, &id, "uninstall", "STOPPED", "UNINSTALLED")?,
        Grant {
            id: grant,
            actor,
            service,
            task,
        } => issue(db, &grant, &actor, &service, &task, None)?,
        TrustedGrant {
            id,
            actor,
            service,
            task,
            user_epoch,
            user_fingerprint,
            device_epoch,
            device_fingerprint,
        } => issue(
            db,
            &id,
            &actor,
            &service,
            &task,
            Some(Observations {
                user: (user_epoch, &user_fingerprint),
                device: (device_epoch, &device_fingerprint),
            }),
        )?,
        Revoke { id: grant } => {
            id(&grant)?;
            changed(db.execute(
                "UPDATE grants SET active=0 WHERE id=? AND active=1",
                [&grant],
            )?)?;
            emit(db, "revoke", &grant)?;
        }
        ListServices { after, limit } => return list_services(db, &after, limit),
    }
    Ok(json!({}))
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;
    use crate::system::System;
    use std::fs::{self, DirBuilder};
    use std::os::unix::fs::DirBuilderExt;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicU64, Ordering};

    struct TestDir(PathBuf);
    impl Drop for TestDir {
        fn drop(&mut self) {
            let _ = fs::remove_file(self.0.join("core.db"));
            let _ = fs::remove_dir(&self.0);
        }
    }

    fn installed() -> (TestDir, System) {
        static SEQ: AtomicU64 = AtomicU64::new(0);
        let path = std::env::temp_dir().canonicalize().unwrap().join(format!(
            "paos-registry-{}-{}",
            std::process::id(),
            SEQ.fetch_add(1, Ordering::Relaxed)
        ));
        DirBuilder::new().mode(0o700).create(&path).unwrap();
        let dir = TestDir(path);
        let mut sys = System::create(&dir.0.join("core.db")).unwrap();
        for cmd in [
            json!({"op":"enroll", "id":"operator", "kind":"user"}),
            json!({"op":"enroll", "id":"server", "kind":"device"}),
            register("worker"),
        ] {
            run(&mut sys, cmd);
        }
        (dir, sys)
    }

    fn run(sys: &mut System, cmd: Value) {
        assert_eq!(sys.execute_json(&cmd.to_string()).unwrap(), json!({}));
    }

    fn reject(sys: &mut System, cmd: Value) {
        let before = sys.execute_json(r#"{"op":"status"}"#).unwrap();
        assert!(sys.execute_json(&cmd.to_string()).is_err(), "{cmd}");
        assert_eq!(sys.execute_json(r#"{"op":"status"}"#).unwrap(), before);
    }

    fn register(name: &str) -> Value {
        json!({"op":"register","id":name,"device":"server","capability":"mem.available.v1"})
    }

    fn grant(name: &str) -> Value {
        json!({"op":"grant","id":name,"actor":"operator","task":"t1","service":"worker"})
    }

    fn action(op: &str) -> Value {
        json!({"op":op,"id":"worker"})
    }

    fn submit(grant: &str) -> Value {
        json!({"op":"submit","id":"t1","priority":3,"actor":"operator",
            "steps":[{"service":"worker","grant":grant}]})
    }

    fn bind(principal: &str, digit: &str) -> Value {
        json!({"op":"bind_identity","id":principal,"fingerprint":digit.repeat(64)})
    }

    fn trusted(name: &str) -> Value {
        json!({"op":"trusted_grant","id":name,"actor":"operator","task":"t1","service":"worker",
            "user_epoch":1,"user_fingerprint":"a".repeat(64),
            "device_epoch":1,"device_fingerprint":"b".repeat(64)})
    }

    fn bound() -> (TestDir, System) {
        let (dir, mut sys) = installed();
        run(&mut sys, bind("operator", "a"));
        run(&mut sys, bind("server", "b"));
        run(&mut sys, action("start_service"));
        (dir, sys)
    }

    #[test]
    fn identity_first_binding_prevents_downgrade_from_either_side() {
        for (principal, digit) in [("operator", "a"), ("server", "b")] {
            let (_dir, mut sys) = installed();
            run(&mut sys, action("start_service"));
            run(&mut sys, grant("old"));
            run(&mut sys, bind(principal, digit));
            reject(&mut sys, submit("old"));
            reject(&mut sys, grant("legacy"));
            reject(&mut sys, trusted("partial"));
        }
    }

    #[test]
    fn identity_role_and_service_are_resolved_before_issuance() {
        let (_dir, mut sys) = bound();
        run(
            &mut sys,
            json!({"op":"enroll","id":"other","kind":"device"}),
        );
        run(&mut sys, bind("other", "c"));
        for (field, value) in [
            ("user_epoch", json!(0)),
            ("device_epoch", json!(2)),
            ("user_fingerprint", json!("b".repeat(64))),
            ("device_fingerprint", json!("c".repeat(64))),
            ("device", json!("other")),
            ("user_epoch", json!("1")),
            ("device_epoch", json!(null)),
        ] {
            let mut cmd = trusted("g");
            cmd[field] = value;
            reject(&mut sys, cmd);
        }
        let mut wrong_role = trusted("g");
        wrong_role["actor"] = json!("other");
        wrong_role["user_fingerprint"] = json!("c".repeat(64));
        reject(&mut sys, wrong_role);
        run(&mut sys, trusted("g"));
        reject(&mut sys, trusted("g"));
        run(&mut sys, submit("g"));
        reject(&mut sys, trusted("late"));
        sys.execute_json(r#"{"op":"claim","id":"t1"}"#).unwrap();
        run(
            &mut sys,
            json!({"op":"rotate_identity","id":"operator","epoch":1,"fingerprint":"d".repeat(64)}),
        );
        reject(&mut sys, json!({"op":"check","id":"t1","index":0}));
        reject(
            &mut sys,
            json!({"op":"finish","id":"t1","index":0,"result":"stale"}),
        );
    }

    #[test]
    fn identity_suspension_needs_fresh_epochs_and_service_start() {
        let (_dir, mut sys) = bound();
        run(&mut sys, trusted("old"));
        run(
            &mut sys,
            json!({"op":"suspend_identity","id":"server","epoch":1}),
        );
        assert_eq!(
            sys.execute_json(r#"{"op":"identity","id":"server"}"#)
                .unwrap(),
            json!({"kind":"device","state":"SUSPENDED","epoch":2})
        );
        reject(&mut sys, action("start_service"));
        reject(&mut sys, register("blocked"));
        reject(
            &mut sys,
            json!({"op":"verify_identity","id":"server","epoch":2,"fingerprint":"b".repeat(64)}),
        );
        reject(
            &mut sys,
            json!({"op":"resume_identity","id":"server","epoch":1}),
        );
        reject(
            &mut sys,
            json!({"op":"suspend_identity","id":"server","epoch":2}),
        );
        run(
            &mut sys,
            json!({"op":"resume_identity","id":"server","epoch":2}),
        );
        let mut fresh = trusted("fresh");
        fresh["device_epoch"] = json!(3);
        reject(&mut sys, fresh.clone());
        run(&mut sys, action("start_service"));
        reject(&mut sys, submit("old"));
        reject(&mut sys, trusted("stale"));
        run(&mut sys, fresh.clone());
        run(
            &mut sys,
            json!({"op":"suspend_identity","id":"operator","epoch":1}),
        );
        fresh["id"] = json!("next");
        fresh["user_epoch"] = json!(2);
        reject(&mut sys, fresh.clone());
        run(
            &mut sys,
            json!({"op":"resume_identity","id":"operator","epoch":2}),
        );
        reject(&mut sys, submit("fresh"));
        fresh["user_epoch"] = json!(3);
        run(&mut sys, fresh);
        run(&mut sys, submit("next"));
    }

    #[test]
    fn identity_history_survives_rotation_retirement_and_read_only_reopen() {
        let (dir, mut sys) = installed();
        for bad in [
            "a".repeat(63),
            "a".repeat(65),
            "g".repeat(64),
            "A".repeat(64),
            "\0".repeat(64),
        ] {
            reject(
                &mut sys,
                json!({"op":"bind_identity","id":"operator","fingerprint":bad}),
            );
        }
        run(&mut sys, bind("operator", "a"));
        reject(&mut sys, bind("server", "a"));
        reject(&mut sys, bind("operator", "b"));
        let mut rotate =
            json!({"op":"rotate_identity","id":"operator","epoch":2,"fingerprint":"b".repeat(64)});
        reject(&mut sys, rotate.clone());
        rotate["epoch"] = json!(1);
        run(&mut sys, rotate);
        drop(sys);
        let file = dir.0.join("core.db");
        let mut reader = System::open(&file, true).unwrap();
        let verify =
            json!({"op":"verify_identity","id":"operator","epoch":2,"fingerprint":"b".repeat(64)});
        run(&mut reader, verify.clone());
        reject(
            &mut reader,
            json!({"op":"verify_identity","id":"operator","epoch":2,"fingerprint":"a".repeat(64)}),
        );
        reject(&mut reader, json!({"op":"retire","id":"operator"}));
        drop(reader);
        let mut sys = System::open(&file, false).unwrap();
        reject(
            &mut sys,
            json!({"op":"rotate_identity","id":"operator","epoch":2,"fingerprint":"a".repeat(64)}),
        );
        run(&mut sys, json!({"op":"retire","id":"operator"}));
        reject(&mut sys, verify);
        reject(&mut sys, bind("server", "a"));
        reject(&mut sys, bind("server", "b"));
        reject(
            &mut sys,
            json!({"op":"rotate_identity","id":"operator","epoch":2,"fingerprint":"c".repeat(64)}),
        );
        assert_eq!(
            sys.execute_json(r#"{"op":"identity","id":"operator"}"#)
                .unwrap(),
            json!({"kind":"user","state":"RETIRED","epoch":2})
        );
        let events = sys
            .execute_json(r#"{"op":"events","after":0,"limit":100}"#)
            .unwrap()
            .to_string();
        assert!(!events.contains(&"a".repeat(64)) && !events.contains(&"b".repeat(64)));
    }

    #[test]
    fn identity_failed_revocation_rolls_back_service_epoch_and_reservation() {
        let (_dir, mut sys) = bound();
        run(&mut sys, trusted("live"));
        sys.db
            .execute_batch(
                "CREATE TRIGGER skipped BEFORE UPDATE OF active ON grants
            BEGIN SELECT RAISE(IGNORE); END;",
            )
            .unwrap();
        reject(
            &mut sys,
            json!({"op":"suspend_identity","id":"server","epoch":1}),
        );
        let rotate =
            json!({"op":"rotate_identity","id":"server","epoch":1,"fingerprint":"d".repeat(64)});
        reject(&mut sys, rotate.clone());
        run(
            &mut sys,
            json!({"op":"verify_identity","id":"server","epoch":1,"fingerprint":"b".repeat(64)}),
        );
        authorize(&sys.db, "live", "operator", "t1", "worker").unwrap();
        sys.db.execute_batch("DROP TRIGGER skipped").unwrap();
        run(&mut sys, rotate);
        reject(&mut sys, submit("live"));
    }

    #[test]
    fn invalid_members_and_ids_never_create_authority() {
        let (_dir, mut sys) = installed();
        reject(&mut sys, json!({"op":"enroll","kind":"admin","id":"root"}));
        reject(
            &mut sys,
            json!({"op":"enroll","kind":"device","id":"operator"}),
        );
        reject(&mut sys, json!({"op":"list_services","include":"all"}));
        reject(&mut sys, register("worker"));
        reject(&mut sys, register(&"a".repeat(97)));
        for device in ["operator", "missing"] {
            let mut cmd = register("other");
            cmd["device"] = json!(device);
            reject(&mut sys, cmd);
        }
        reject(&mut sys, grant("g"));
        run(&mut sys, action("start_service"));
        for (key, value) in [
            ("actor", "server"),
            ("service", "missing"),
            ("id", "a/b"),
            ("task", ""),
        ] {
            let mut cmd = grant("g");
            cmd[key] = json!(value);
            reject(&mut sys, cmd);
        }
    }

    #[test]
    fn listing_is_bounded_and_uses_an_exclusive_cursor() {
        let (_dir, mut sys) = installed();
        run(&mut sys, register("backup"));
        let first = sys
            .execute_json(r#"{"op":"list_services","limit":1}"#)
            .unwrap();
        assert_eq!(first["services"].as_array().unwrap().len(), 1);
        assert_eq!(first["services"][0]["id"], "backup");
        let rest = sys
            .execute_json(r#"{"op":"list_services","after":"backup"}"#)
            .unwrap();
        assert_eq!(rest["services"].as_array().unwrap().len(), 1);
        assert_eq!(rest["services"][0]["id"], "worker");
        for limit in [json!(0), json!(101), json!(null), json!("1")] {
            reject(&mut sys, json!({"op":"list_services","limit":limit}));
        }
        reject(&mut sys, json!({"op":"list_services","after":null}));
    }

    #[test]
    fn every_binding_is_checked_and_retired_grants_stay_dead() {
        let (dir, mut sys) = installed();
        run(&mut sys, action("start_service"));
        run(&mut sys, grant("g"));
        let db = Connection::open(dir.0.join("core.db")).unwrap();
        authorize(&db, "g", "operator", "t1", "worker").unwrap();
        for [grant, actor, task, service] in [
            ["x", "operator", "t1", "worker"],
            ["g", "other", "t1", "worker"],
            ["g", "operator", "t2", "worker"],
            ["g", "operator", "t1", "other"],
        ] {
            assert!(authorize(&db, grant, actor, task, service).is_err());
        }
        run(&mut sys, json!({"op":"revoke","id":"g"}));
        reject(&mut sys, grant("g"));
        reject(&mut sys, submit("g"));
        run(&mut sys, grant("new"));
        run(&mut sys, submit("new"));
        reject(&mut sys, grant("late"));
    }

    #[test]
    fn stop_or_failure_requires_new_authority_after_recovery() {
        for (stop, restart) in [
            ("stop_service", "start_service"),
            ("fail_service", "recover_service"),
        ] {
            let (dir, mut sys) = installed();
            run(&mut sys, action("start_service"));
            run(&mut sys, grant("g"));
            reject(&mut sys, action("uninstall"));
            run(&mut sys, action(stop));
            reject(&mut sys, grant("pending"));
            drop(sys);
            let mut reopened = System::open(&dir.0.join("core.db"), false).unwrap();
            run(&mut reopened, action(restart));
            reject(&mut reopened, submit("g"));
            run(&mut reopened, grant("new"));
            run(&mut reopened, submit("new"));
        }
    }

    #[test]
    fn skipped_revocation_rolls_back_the_whole_transition() {
        let (_dir, mut sys) = installed();
        run(&mut sys, action("start_service"));
        run(&mut sys, grant("g"));
        run(&mut sys, grant("h"));
        sys.db
            .execute_batch(
                "CREATE TRIGGER skipped BEFORE UPDATE OF active ON grants WHEN OLD.id='h'
             BEGIN SELECT RAISE(IGNORE); END;",
            )
            .unwrap();
        reject(&mut sys, action("fail_service"));
        reject(&mut sys, json!({"op":"retire","id":"server"}));
        run(&mut sys, submit("g"));
        reject(&mut sys, json!({"op":"cancel","id":"t1"}));
        for grant_id in ["g", "h"] {
            authorize(&sys.db, grant_id, "operator", "t1", "worker").unwrap();
        }
        sys.db.execute_batch("DROP TRIGGER skipped").unwrap();
        run(&mut sys, json!({"op":"cancel","id":"t1"}));
        for grant_id in ["g", "h"] {
            assert!(authorize(&sys.db, grant_id, "operator", "t1", "worker").is_err());
        }
    }

    #[test]
    fn retired_actor_or_device_blocks_reuse() {
        for principal in ["operator", "server"] {
            let (_dir, mut sys) = installed();
            run(&mut sys, action("start_service"));
            run(&mut sys, grant("g"));
            run(&mut sys, json!({"op":"retire","id":principal}));
            reject(
                &mut sys,
                json!({"op":"enroll","id":principal,"kind":"user"}),
            );
            reject(&mut sys, submit("g"));
            reject(&mut sys, grant("fresh"));
            if principal == "server" {
                reject(&mut sys, action("start_service"));
                reject(&mut sys, register("other"));
            }
        }
    }

    #[test]
    fn uninstall_preserves_read_only_history_and_forbids_rebinding() {
        let (dir, mut sys) = installed();
        reject(&mut sys, action("recover_service"));
        run(&mut sys, action("start_service"));
        run(&mut sys, action("fail_service"));
        run(&mut sys, action("uninstall"));
        reject(&mut sys, action("recover_service"));
        reject(&mut sys, action("start_service"));
        reject(&mut sys, register("worker"));
        run(&mut sys, register("new"));
        run(&mut sys, json!({"op":"uninstall","id":"new"}));
        let mut reader = System::open(&dir.0.join("core.db"), true).unwrap();
        let rows = reader.execute_json(r#"{"op":"list_services"}"#).unwrap();
        assert_eq!(
            rows,
            json!({"services":[
                {"id":"new","device":"server","capability":"mem.available.v1","state":"UNINSTALLED"},
                {"id":"worker","device":"server","capability":"mem.available.v1","state":"UNINSTALLED"}
            ]})
        );
    }
}
