//! One ordered execution per task. A claim is a durable dispatch barrier.
//! 每个任务只执行一轮，领取步骤时先持久记录，结果不明时不再派发。

use super::{emit, ensure, id, ledger, registry, Error, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::HashSet;

pub(super) const SCHEMA: &str = r#"
CREATE TABLE tasks (
    seq INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    actor TEXT NOT NULL REFERENCES principals(id),
    priority INTEGER NOT NULL CHECK(priority BETWEEN 0 AND 9),
    state TEXT NOT NULL CHECK(state IN ('READY','RUNNING','DONE','CANCELLED','UNKNOWN')),
    total INTEGER NOT NULL CHECK(total BETWEEN 1 AND 64),
    next INTEGER NOT NULL DEFAULT 0 CHECK(next BETWEEN 0 AND total),
    result TEXT CHECK(length(CAST(result AS BLOB)) <= 1024),
    CHECK((state='DONE') = (next=total)),
    CHECK((state='DONE') = (result IS NOT NULL))
) STRICT;
CREATE INDEX task_queue ON tasks(state,priority DESC,seq);
CREATE TABLE steps (
    task TEXT NOT NULL REFERENCES tasks(id),
    idx INTEGER NOT NULL CHECK(idx BETWEEN 0 AND 63),
    service TEXT NOT NULL REFERENCES services(id),
    grant_id TEXT NOT NULL UNIQUE REFERENCES grants(id),
    result TEXT CHECK(length(CAST(result AS BLOB)) <= 1024),
    PRIMARY KEY(task,idx)
) STRICT;
"#;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Step {
    service: String,
    grant: String,
}

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Command {
    Submit {
        id: String,
        actor: String,
        priority: i64,
        steps: Vec<Step>,
    },
    Claim {
        id: String,
    },
    Check {
        id: String,
        index: i64,
    },
    Finish {
        id: String,
        index: i64,
        result: String,
    },
    Cancel {
        id: String,
    },
    Interrupt {
        id: String,
        #[serde(default, deserialize_with = "explicit_index")]
        index: Option<i64>,
    },
    Inspect {
        id: String,
        #[serde(default)]
        receipts: bool,
    },
}

// An explicit null must not silently disable the stale index guard.
// 指定 null 不得绕过步骤序号校验。
fn explicit_index<'de, D: serde::Deserializer<'de>>(
    d: D,
) -> std::result::Result<Option<i64>, D::Error> {
    i64::deserialize(d).map(Some)
}

fn changed(rows: usize) -> Result<()> {
    if rows != 1 {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn submit(db: &Connection, task: &str, actor: &str, priority: i64, steps: &[Step]) -> Result<()> {
    id(task)?;
    id(actor)?;
    ensure((0..=9).contains(&priority) && (1..=64).contains(&steps.len()))?;
    if db.query_row(
        "SELECT EXISTS(SELECT 1 FROM tasks WHERE id=?1)",
        [task],
        |r| r.get(0),
    )? {
        return Err(Error::Conflict);
    }
    if db.query_row(
        "SELECT count(*) FROM tasks WHERE state IN ('READY','RUNNING')",
        [],
        |r| r.get::<_, i64>(0),
    )? >= 1024
    {
        return Err(Error::Exhausted);
    }
    let mut seen = HashSet::new();
    for step in steps {
        id(&step.service)?;
        id(&step.grant)?;
        ensure(seen.insert(&step.grant))?;
        registry::authorize(db, &step.grant, actor, task, &step.service)?;
    }
    changed(db.execute(
        "INSERT INTO tasks(id,actor,state,priority,total) VALUES(?1,?2,'READY',?3,?4)",
        params![task, actor, priority, steps.len() as i64],
    )?)?;
    let mut insert =
        db.prepare("INSERT INTO steps(task,idx,service,grant_id) VALUES(?1,?2,?3,?4)")?;
    for (index, step) in steps.iter().enumerate() {
        changed(insert.execute(params![task, index as i64, step.service, step.grant])?)?;
    }
    emit(db, "task.submitted", task)
}

// A revoked task stays inspectable and cancellable. It cannot starve other work.
// 撤权后的任务仍可查询或取消，不能阻塞队列中的其他任务。
pub(super) fn next_ready(db: &Connection) -> Result<Option<String>> {
    Ok(db
        .query_row(
            "SELECT t.id FROM tasks t
         JOIN steps s ON s.task=t.id AND s.idx=t.next
         JOIN live_grants g ON g.id=s.grant_id AND g.actor=t.actor
                           AND g.task=t.id AND g.service=s.service
         WHERE t.state='READY' AND s.result IS NULL
         ORDER BY t.priority DESC,t.seq LIMIT 1",
            [],
            |r| r.get(0),
        )
        .optional()?)
}

fn current(
    db: &Connection,
    task: &str,
    state: &str,
    expected: Option<i64>,
) -> Result<(i64, String)> {
    id(task)?;
    let (index, service, grant, actor) = db
        .query_row(
            "SELECT t.next,s.service,s.grant_id,t.actor FROM tasks t
         JOIN steps s ON s.task=t.id AND s.idx=t.next
         WHERE t.id=?1 AND t.state=?2 AND s.result IS NULL",
            params![task, state],
            |r| {
                Ok((
                    r.get::<_, i64>(0)?,
                    r.get::<_, String>(1)?,
                    r.get::<_, String>(2)?,
                    r.get::<_, String>(3)?,
                ))
            },
        )
        .optional()?
        .ok_or(Error::Denied)?;
    if expected.is_some_and(|n| n != index) {
        return Err(Error::Denied);
    }
    registry::authorize(db, &grant, &actor, task, &service)?;
    Ok((index, service))
}

pub(super) fn check(db: &Connection, task: &str, index: i64) -> Result<()> {
    current(db, task, "RUNNING", Some(index)).map(|_| ())
}

fn claim(db: &Connection, task: &str) -> Result<Value> {
    let (index, service) = current(db, task, "READY", None)?;
    if next_ready(db)?.as_deref() != Some(task) {
        return Err(Error::Conflict);
    }
    changed(db.execute(
        "UPDATE tasks SET state='RUNNING' WHERE id=?1 AND state='READY' AND next=?2",
        params![task, index],
    )?)?;
    emit(db, "step.claimed", task)?;
    Ok(json!({"index":index,"service":service}))
}

fn finish(db: &Connection, task: &str, index: i64, result: &str) -> Result<()> {
    ensure(result.len() <= 1024)?;
    check(db, task, index)?;
    ledger::clear(db, task, index)?;
    changed(db.execute(
        "UPDATE steps SET result=?3 WHERE task=?1 AND idx=?2 AND result IS NULL",
        params![task, index, result],
    )?)?;
    let done: bool = db.query_row("SELECT next+1=total FROM tasks WHERE id=?1", [task], |r| {
        r.get(0)
    })?;
    changed(db.execute(
        "UPDATE tasks SET state=?3, next=next+1, result=?4 WHERE id=?1 AND state='RUNNING' AND next=?2",
        params![task, index, if done { "DONE" } else { "READY" }, done.then_some(result)],
    )?)?;
    emit(db, "step.finished", task)?;
    if done {
        registry::revoke_task(db, task)?;
        emit(db, "task.completed", task)?;
    }
    Ok(())
}

fn terminate(db: &Connection, task: &str, interrupt: bool, index: Option<i64>) -> Result<()> {
    id(task)?;
    // Only undispatched work may be cancelled. Never erase a disputed hold.
    // 只能取消尚未派发的步骤，中断时保留未决额度。
    let (before, after, event) = if interrupt {
        ("RUNNING", "UNKNOWN", "task.interrupted")
    } else {
        ("READY", "CANCELLED", "task.cancelled")
    };
    changed(db.execute(
        "UPDATE tasks SET state=?3 WHERE id=?1 AND state=?2 AND (?4 IS NULL OR next=?4)",
        params![task, before, after, index],
    )?)?;
    registry::revoke_task(db, task)?;
    emit(db, event, task)
}

fn inspect(db: &Connection, task: &str, receipts: bool) -> Result<Value> {
    id(task)?;
    let (state, next, total, result) = db
        .query_row(
            "SELECT state,next,total,result FROM tasks WHERE id=?1",
            [task],
            |r| {
                Ok((
                    r.get::<_, String>(0)?,
                    r.get::<_, i64>(1)?,
                    r.get::<_, i64>(2)?,
                    r.get::<_, Option<String>>(3)?,
                ))
            },
        )
        .optional()?
        .ok_or(Error::Missing)?;
    let mut report = json!({"state":state,"next":next,"result":result});
    // A summary must never claim success if the individual receipts disagree.
    // 即使只请求摘要，也必须检查完整步骤及最终回执是否一致。
    let mut stmt = db.prepare("SELECT idx,service,result FROM steps WHERE task=?1 ORDER BY idx")?;
    let mut rows = stmt.query([task])?;
    let mut steps = Vec::new();
    let mut count = 0;
    while let Some(row) = rows.next()? {
        let index = row.get::<_, i64>(0)?;
        let service = row.get::<_, String>(1)?;
        let value = row.get::<_, Option<String>>(2)?;
        if index != count
            || value.is_some() != (index < next)
            || (index + 1 == total && value != result)
        {
            return Err(Error::Corrupt);
        }
        if receipts {
            steps.push(json!({"index":index,"service":service,"result":value}));
        }
        count += 1;
    }
    if count != total {
        return Err(Error::Corrupt);
    }
    if receipts {
        report["steps"] = Value::Array(steps);
    }
    Ok(report)
}

pub(super) fn apply(db: &Connection, cmd: Command) -> Result<Value> {
    match cmd {
        Command::Submit {
            id,
            actor,
            priority,
            steps,
        } => submit(db, &id, &actor, priority, &steps)?,
        Command::Claim { id } => return claim(db, &id),
        Command::Check { id, index } => check(db, &id, index)?,
        Command::Finish { id, index, result } => finish(db, &id, index, &result)?,
        Command::Cancel { id } => terminate(db, &id, false, None)?,
        Command::Interrupt { id, index } => terminate(db, &id, true, index)?,
        Command::Inspect { id, receipts } => return inspect(db, &id, receipts),
    }
    Ok(json!({}))
}

#[cfg(test)]
mod tests {
    use super::super::System;
    use super::*;

    fn call(s: &mut System, data: Value) -> Result<Value> {
        s.execute_json(&data.to_string())
    }

    fn base() -> System {
        let mut s = System::memory().unwrap();
        for input in [
            json!({"op":"enroll","id":"a","kind":"user"}),
            json!({"op":"enroll","id":"d","kind":"device"}),
            json!({"op":"register","id":"r","device":"d","capability":"mem.read"}),
            json!({"op":"register","id":"c","device":"d","capability":"compare"}),
            json!({"op":"start_service","id":"r"}),
            json!({"op":"start_service","id":"c"}),
        ] {
            call(&mut s, input).unwrap();
        }
        s
    }

    fn plan(s: &mut System, task: &str, priority: i64, services: &[&str]) -> Value {
        let mut steps = Vec::new();
        for (i, service) in services.iter().enumerate() {
            let grant = format!("permit.{task}.{i}");
            call(
                s,
                json!({"op":"grant","id":grant,"actor":"a","service":service,"task":task}),
            )
            .unwrap();
            steps.push(json!({"service":service,"grant":grant}));
        }
        json!({"op":"submit","id":task,"actor":"a","priority":priority,"steps":steps})
    }

    fn ready(s: &mut System, task: &str, priority: i64, services: &[&str]) {
        let request = plan(s, task, priority, services);
        call(s, request).unwrap();
    }

    #[test]
    fn ordered_steps_receipts_and_terminal_revocation() {
        let mut s = base();
        let request = plan(&mut s, "t", 0, &["r", "c"]);
        call(&mut s, request.clone()).unwrap();
        let claim = json!({"op":"claim","id":"t"});
        let check = json!({"op":"check","id":"t","index":0});
        let finish = json!({"op":"finish","id":"t","index":0,"result":"first"});
        assert!(call(&mut s, check.clone()).is_err());
        assert_eq!(
            call(&mut s, claim.clone()).unwrap(),
            json!({"service":"r","index":0})
        );
        call(&mut s, check.clone()).unwrap();
        assert!(call(&mut s, claim.clone()).is_err());
        call(&mut s, finish.clone()).unwrap();
        assert_eq!(
            call(&mut s, json!({"op":"inspect","id":"t"})).unwrap(),
            json!({"state":"READY","next":1,"result":null})
        );
        assert_eq!(
            call(&mut s, claim.clone()).unwrap(),
            json!({"service":"c","index":1})
        );
        for stale in [
            check,
            finish,
            json!({"op":"interrupt","id":"t","index":0}),
            json!({"op":"interrupt","id":"t","index":null}),
        ] {
            assert!(call(&mut s, stale).is_err());
        }
        call(
            &mut s,
            json!({"op":"finish","id":"t","index":1,"result":"last"}),
        )
        .unwrap();
        assert_eq!(
            call(&mut s, json!({"op":"inspect","id":"t","receipts":true})).unwrap(),
            json!({"state":"DONE","next":2,"result":"last","steps":[
                {"index":0,"service":"r","result":"first"},
                {"index":1,"service":"c","result":"last"}
            ]})
        );
        for failure in [
            request,
            claim,
            json!({"op":"check","id":"t","index":1}),
            json!({"op":"interrupt","id":"t"}),
        ] {
            assert!(call(&mut s, failure).is_err());
        }
        assert!(registry::authorize(&s.db, "permit.t.0", "a", "t", "r").is_err());
        assert!(registry::authorize(&s.db, "permit.t.1", "a", "t", "c").is_err());
    }

    #[test]
    fn priority_fifo_skips_revoked_work() {
        let mut s = base();
        for (task, priority) in [("low", 1), ("blocked", 9), ("z", 8), ("a", 8)] {
            ready(&mut s, task, priority, &["r"]);
        }
        call(&mut s, json!({"op":"revoke","id":"permit.blocked.0"})).unwrap();
        assert!(call(&mut s, json!({"op":"claim","id":"blocked"})).is_err());
        assert!(call(&mut s, json!({"op":"claim","id":"low"})).is_err());
        for id in ["z", "a", "low"] {
            assert_eq!(s.claim_next().unwrap().unwrap().0, id);
        }
        assert!(s.claim_next().unwrap().is_none());
        call(&mut s, json!({"op":"cancel","id":"blocked"})).unwrap();
        assert_eq!(
            inspect(&s.db, "blocked", false).unwrap()["state"],
            "CANCELLED"
        );
    }

    #[test]
    fn revoke_inflight_never_retries_or_reports_success() {
        let mut s = base();
        ready(&mut s, "t", 4, &["r", "c"]);
        s.claim_next().unwrap().unwrap();
        call(&mut s, json!({"op":"revoke","id":"permit.t.0"})).unwrap();
        for request in [
            json!({"op":"cancel","id":"t"}),
            json!({"op":"check","id":"t","index":0}),
            json!({"op":"finish","id":"t","index":0,"result":"late"}),
        ] {
            assert!(call(&mut s, request).is_err());
        }
        call(&mut s, json!({"op":"interrupt","id":"t","index":0})).unwrap();
        assert_eq!(
            inspect(&s.db, "t", false).unwrap(),
            json!({"state":"UNKNOWN","next":0,"result":null})
        );
        assert!(s.claim_next().unwrap().is_none());
        assert!(registry::authorize(&s.db, "permit.t.1", "a", "t", "c").is_err());
    }

    #[test]
    fn task_and_step_bounds() {
        let mut s = base();
        let good = plan(&mut s, "t", 9, &["r"]);
        for (key, bad) in [
            ("priority", json!(10)),
            ("priority", json!(-1)),
            ("priority", json!(true)),
            ("priority", json!(1.0)),
            ("steps", json!([])),
            ("steps", json!(vec![good["steps"][0].clone(); 65])),
            ("steps", json!([good["steps"][0], good["steps"][0]])),
            ("steps", json!([{"service":"c","grant":"permit.t.0"}])),
            (
                "steps",
                json!([{"service":"r","grant":"permit.t.0","actor":"a"}]),
            ),
            ("actor", json!("d")),
            ("id", json!("foreign")),
        ] {
            let mut request = good.clone();
            request[key] = bad;
            assert!(call(&mut s, request).is_err());
        }
        call(&mut s, good).unwrap();
        s.claim_next().unwrap().unwrap();
        assert!(call(
            &mut s,
            json!({"op":"finish","id":"t","index":0,"result":"汉".repeat(342)})
        )
        .is_err());
        call(
            &mut s,
            json!({"op":"finish","id":"t","index":0,"result":"x".repeat(1024)}),
        )
        .unwrap();
    }

    #[test]
    fn missing_event_rolls_back_receipt_and_revocation() {
        let mut s = base();
        ready(&mut s, "t", 9, &["r"]);
        s.claim_next().unwrap().unwrap();
        s.db.execute_batch(
            "CREATE TRIGGER skip_event BEFORE INSERT ON events WHEN NEW.kind='task.completed'
             BEGIN SELECT RAISE(IGNORE); END;",
        )
        .unwrap();
        let finish = json!({"op":"finish","id":"t","index":0,"result":"ok"});
        assert!(call(&mut s, finish.clone()).is_err());
        check(&s.db, "t", 0).unwrap();
        assert!(inspect(&s.db, "t", true).unwrap()["steps"][0]["result"].is_null());
        s.db.execute_batch("DROP TRIGGER skip_event").unwrap();
        call(&mut s, finish).unwrap();
        s.db.execute("UPDATE steps SET result='different'", [])
            .unwrap();
        assert_eq!(inspect(&s.db, "t", true), Err(Error::Corrupt));
        assert_eq!(inspect(&s.db, "t", false), Err(Error::Corrupt));
    }

    #[test]
    fn skipped_revocation_rolls_back_completed_step() {
        let mut s = base();
        ready(&mut s, "t", 1, &["r"]);
        s.claim_next().unwrap().unwrap();
        s.db.execute_batch(
            "CREATE TRIGGER skip_revoke BEFORE UPDATE OF active ON grants
             BEGIN SELECT RAISE(IGNORE); END;",
        )
        .unwrap();
        let finish = json!({"op":"finish","id":"t","index":0,"result":"ok"});
        assert!(call(&mut s, finish.clone()).is_err());
        check(&s.db, "t", 0).unwrap();
        assert_eq!(inspect(&s.db, "t", false).unwrap()["state"], "RUNNING");
        s.db.execute_batch("DROP TRIGGER skip_revoke").unwrap();
        call(&mut s, finish).unwrap();
        assert!(registry::authorize(&s.db, "permit.t.0", "a", "t", "r").is_err());
    }
}
