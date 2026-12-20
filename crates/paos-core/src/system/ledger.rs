//! Per-actor integer micro-USD budgets for the trusted local runtime.
//! 本地受信运行时按主体管理整数微美元预算。授权、写账和事件共用外层事务。

use super::{emit, ensure, id, tasks, Error, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde::Deserialize;
use serde_json::{json, Value};

pub(super) const SCHEMA: &str = "
CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    actor TEXT NOT NULL REFERENCES principals(id),
    cap INTEGER NOT NULL CHECK(cap >= 0)
) STRICT;
CREATE TABLE holds (
    invocation TEXT PRIMARY KEY,
    account TEXT NOT NULL REFERENCES accounts(id),
    task TEXT NOT NULL,
    idx INTEGER NOT NULL,
    binding TEXT NOT NULL CHECK(length(binding) = 64 AND binding NOT GLOB '*[^a-fA-F0-9]*'),
    ceiling INTEGER NOT NULL CHECK(ceiling >= 0),
    state TEXT NOT NULL CHECK(state IN ('RESERVED','STARTED','CANCELLED','SETTLED')),
    actual INTEGER CHECK(
        (state='SETTLED' AND actual IS NOT NULL AND actual BETWEEN 0 AND ceiling)
        OR (state<>'SETTLED' AND actual IS NULL)
    ),
    FOREIGN KEY(task, idx) REFERENCES steps(task, idx)
) STRICT;
CREATE INDEX holds_by_account ON holds(account);
CREATE INDEX holds_by_step ON holds(task,idx);
";

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Command {
    Account {
        id: String,
        actor: String,
        limit: i64,
    },
    Balance {
        account: String,
    },
    Hold {
        account: String,
        invocation: String,
    },
    Reserve {
        account: String,
        task: String,
        index: i64,
        invocation: String,
        binding: String,
        ceiling: i64,
    },
    StartHold(Key),
    CancelHold(Key),
    Settle {
        account: String,
        task: String,
        index: i64,
        invocation: String,
        binding: String,
        actual: i64,
    },
}

// An invocation ID cannot be reassigned, even after cancellation.
// 取消后也不能变更调用归属或复用调用标识。
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Key {
    account: String,
    task: String,
    index: i64,
    invocation: String,
    binding: String,
}

impl Key {
    fn validate(&self) -> Result<()> {
        id(&self.account)?;
        id(&self.task)?;
        id(&self.invocation)?;
        ensure(
            self.index >= 0
                && self.binding.len() == 64
                && self.binding.bytes().all(|b| b.is_ascii_hexdigit()),
        )
    }

    fn authorize(&self, db: &Connection) -> Result<()> {
        tasks::check(db, &self.task, self.index)?;
        let same: bool = db.query_row(
            "SELECT EXISTS (SELECT 1 FROM accounts a JOIN tasks t ON a.actor=t.actor
             WHERE a.id=?1 AND t.id=?2)",
            params![self.account, self.task],
            |row| row.get(0),
        )?;
        if !same {
            return Err(Error::Denied);
        }
        Ok(())
    }

    fn reserve(&self, db: &Connection, ceiling: i64) -> Result<()> {
        self.validate()?;
        ensure(ceiling >= 0)?;
        self.authorize(db)?;
        if ceiling > remaining(db, &self.account)? {
            return Err(Error::Exhausted);
        }
        let inserted = db.execute(
            "INSERT INTO holds(invocation,account,task,idx,binding,ceiling,state)
             VALUES(?1,?2,?3,?4,?5,?6,'RESERVED') ON CONFLICT(invocation) DO NOTHING",
            params![
                self.invocation,
                self.account,
                self.task,
                self.index,
                self.binding,
                ceiling
            ],
        )?;
        if inserted != 1 {
            return Err(Error::Conflict);
        }
        emit(db, "reserved", &self.invocation)
    }

    fn advance(&self, db: &Connection, change: Change) -> Result<()> {
        self.validate()?;
        let (source, target, actual, event) = match change {
            Change::Start => {
                self.authorize(db)?;
                ("RESERVED", "STARTED", None, "hold_started")
            }
            // Revocation prevents new work but cannot undo an outstanding liability.
            // 撤权阻止新派发，已产生的费用仍须对账。
            Change::Cancel => ("RESERVED", "CANCELLED", None, "hold_cancelled"),
            Change::Settle(value) => {
                ensure(value >= 0)?;
                ("STARTED", "SETTLED", Some(value), "settled")
            }
        };
        remaining(db, &self.account)?;
        let key = params![
            self.invocation,
            self.account,
            self.task,
            self.index,
            self.binding
        ];
        let (state, ceiling, recorded): (String, i64, Option<i64>) = db
            .query_row(
                "SELECT state,ceiling,actual FROM holds
             WHERE invocation=?1 AND account=?2 AND task=?3 AND idx=?4 AND binding=?5",
                key,
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
            )
            .optional()?
            .ok_or(Error::Missing)?;
        if state == "SETTLED" && recorded.is_some() && recorded == actual {
            return Ok(());
        }
        if state != source || actual.is_some_and(|value| value > ceiling) {
            return Err(Error::Conflict);
        }
        let updated = db.execute(
            "UPDATE holds SET state=?1,actual=?2 WHERE invocation=?3 AND state=?4",
            params![target, actual, self.invocation, source],
        )?;
        if updated != 1 {
            return Err(Error::Conflict);
        }
        emit(db, event, &self.invocation)
    }
}

enum Change {
    Start,
    Cancel,
    Settle(i64),
}

// Use one source of truth. SQLite's integer SUM fails on overflow.
// 余额仅从逐笔记录复算。SQLite 整数 SUM 遇到溢出会直接报错。
fn remaining(db: &Connection, account: &str) -> Result<i64> {
    id(account)?;
    let cap: i64 = db
        .query_row("SELECT cap FROM accounts WHERE id=?1", [account], |row| {
            row.get(0)
        })
        .optional()?
        .ok_or(Error::Missing)?;
    let used: i64 = db.query_row(
        "SELECT COALESCE(SUM(CASE state WHEN 'SETTLED' THEN actual ELSE ceiling END),0)
         FROM holds WHERE account=?1 AND state<>'CANCELLED'",
        [account],
        |row| row.get(0),
    )?;
    if !(0..=cap).contains(&used) {
        return Err(Error::Corrupt);
    }
    Ok(cap - used)
}

/// A step can finish only when none of its holds are outstanding.
/// 步骤结束需要每笔预留已结算或已取消，包括零费用调用。
pub(super) fn clear(db: &Connection, task: &str, index: i64) -> Result<()> {
    let pending: bool = db.query_row(
        "SELECT EXISTS (SELECT 1 FROM holds WHERE task=?1 AND idx=?2
         AND state NOT IN ('CANCELLED','SETTLED'))",
        params![task, index],
        |row| row.get(0),
    )?;
    if pending {
        return Err(Error::Conflict);
    }
    Ok(())
}

pub(super) fn apply(db: &Connection, cmd: Command) -> Result<Value> {
    match cmd {
        Command::Account {
            id: account,
            actor,
            limit,
        } => {
            id(&account)?;
            id(&actor)?;
            ensure(limit >= 0)?;
            let inserted = db.execute(
                "INSERT INTO accounts(id,actor,cap)
                 SELECT ?1,id,?3 FROM principals WHERE id=?2 AND kind='user' AND active=1
                 ON CONFLICT(id) DO NOTHING",
                params![account, actor, limit],
            )?;
            if inserted != 1 {
                return Err(Error::Denied);
            }
            emit(db, "account_created", &account)?;
        }
        Command::Balance { account } => return Ok(json!({"remaining": remaining(db, &account)?})),
        Command::Hold {
            account,
            invocation,
        } => {
            id(&invocation)?;
            remaining(db, &account)?;
            return db.query_row(
                "SELECT task,idx,binding,ceiling,state,actual FROM holds WHERE account=?1 AND invocation=?2",
                params![account, invocation],
                |row| Ok(json!({
                    "task":row.get::<_,String>(0)?, "index":row.get::<_,i64>(1)?,
                    "binding":row.get::<_,String>(2)?, "ceiling":row.get::<_,i64>(3)?,
                    "state":row.get::<_,String>(4)?, "actual":row.get::<_,Option<i64>>(5)?,
                })),
            ).optional()?.ok_or(Error::Missing);
        }
        Command::Reserve {
            account,
            task,
            index,
            invocation,
            binding,
            ceiling,
        } => {
            Key {
                account,
                task,
                index,
                invocation,
                binding,
            }
            .reserve(db, ceiling)?;
        }
        Command::StartHold(key) => key.advance(db, Change::Start)?,
        Command::CancelHold(key) => key.advance(db, Change::Cancel)?,
        Command::Settle {
            account,
            task,
            index,
            invocation,
            binding,
            actual,
        } => {
            Key {
                account,
                task,
                index,
                invocation,
                binding,
            }
            .advance(db, Change::Settle(actual))?;
        }
    }
    Ok(json!({}))
}

#[cfg(test)]
mod tests {
    use super::super::System;
    use super::*;

    fn call(system: &mut System, request: Value) -> Result<Value> {
        system.execute_json(&request.to_string())
    }

    fn setup(limit: i64) -> System {
        let mut system = System::memory().unwrap();
        for request in [
            json!({"op":"enroll","id":"u","kind":"user"}),
            json!({"op":"enroll","id":"d","kind":"device"}),
            json!({"op":"register","id":"s","device":"d","capability":"classify"}),
            json!({"op":"start_service","id":"s"}),
            json!({"op":"grant","id":"g","actor":"u","service":"s","task":"t"}),
            json!({"op":"submit","id":"t","actor":"u","priority":1,
                   "steps":[{"service":"s","grant":"g"}]}),
            json!({"op":"account","id":"a","limit":limit,"actor":"u"}),
            json!({"op":"claim","id":"t"}),
        ] {
            call(&mut system, request).unwrap();
        }
        system
    }

    fn key(op: &str, invocation: &str) -> Value {
        json!({"op":op,"account":"a","task":"t","index":0,"invocation":invocation,
               "binding":"a".repeat(64)})
    }

    fn reserve(invocation: &str, ceiling: i64) -> Value {
        let mut cmd = key("reserve", invocation);
        cmd["ceiling"] = json!(ceiling);
        cmd
    }

    fn settle(invocation: &str, actual: i64) -> Value {
        let mut cmd = key("settle", invocation);
        cmd["actual"] = json!(actual);
        cmd
    }

    fn remaining(system: &mut System) -> Value {
        call(system, json!({"op":"balance","account":"a"})).unwrap()["remaining"].clone()
    }

    fn finish() -> Value {
        json!({"op":"finish","id":"t","index":0,"result":"receipt"})
    }

    #[test]
    fn settlement_and_replay_have_one_charge_and_one_receipt() {
        let mut s = setup(1000);
        call(&mut s, reserve("i", 320)).unwrap();
        assert_eq!(remaining(&mut s), 680);
        assert!(call(&mut s, finish()).is_err());
        assert!(call(&mut s, settle("i", 50)).is_err());
        call(&mut s, key("start_hold", "i")).unwrap();
        assert!(call(&mut s, key("start_hold", "i")).is_err());
        assert!(call(&mut s, key("cancel_hold", "i")).is_err());
        assert!(call(&mut s, settle("i", 321)).is_err());
        assert!(call(&mut s, settle("i", -1)).is_err());
        assert!(call(&mut s, finish()).is_err());
        assert_eq!(remaining(&mut s), 680);
        call(&mut s, settle("i", 50)).unwrap();
        call(&mut s, finish()).unwrap();
        let before = call(&mut s, json!({"op":"status"})).unwrap();
        call(&mut s, settle("i", 50)).unwrap();
        assert_eq!(call(&mut s, json!({"op":"status"})).unwrap(), before);
        assert!(call(&mut s, settle("i", 51)).is_err());
        assert_eq!(remaining(&mut s), 950);
        let record = call(&mut s, json!({"op":"hold","account":"a","invocation":"i"})).unwrap();
        assert_eq!(
            record,
            json!({"task":"t","index":0,"state":"SETTLED","binding":"a".repeat(64),
                                  "ceiling":320,"actual":50})
        );
    }

    #[test]
    fn after_revocation_only_outstanding_obligations_may_change() {
        let mut s = setup(100);
        call(&mut s, reserve("early", 70)).unwrap();
        call(&mut s, key("start_hold", "early")).unwrap();
        call(&mut s, reserve("late", 30)).unwrap();
        call(&mut s, json!({"op":"revoke","id":"g"})).unwrap();
        assert_eq!(remaining(&mut s), 0);
        assert!(call(&mut s, key("start_hold", "late")).is_err());
        call(&mut s, key("cancel_hold", "late")).unwrap();
        assert_eq!(remaining(&mut s), 30);
        assert!(call(&mut s, reserve("new", 1)).is_err());
        assert!(call(&mut s, key("cancel_hold", "early")).is_err());
        call(&mut s, settle("early", 35)).unwrap();
        assert_eq!(remaining(&mut s), 65);
        assert!(call(&mut s, finish()).is_err());
    }

    #[test]
    fn account_boundaries_and_permanent_invocation_ids() {
        let mut s = setup(10);
        call(&mut s, json!({"op":"enroll","id":"other","kind":"user"})).unwrap();
        for actor in ["other", "u"] {
            call(
                &mut s,
                json!({"op":"account","id":actor,"limit":100,"actor":actor}),
            )
            .unwrap();
        }
        let mut request = reserve("i", 10);
        request["account"] = json!("other");
        assert!(call(&mut s, request.clone()).is_err());
        call(&mut s, reserve("i", 10)).unwrap();
        assert!(call(
            &mut s,
            json!({"op":"account","id":"a","actor":"u","limit":999})
        )
        .is_err());
        assert!(call(
            &mut s,
            json!({"op":"account","id":"new","actor":"d","limit":999})
        )
        .is_err());
        for (field, invalid) in [
            ("account", json!("u")),
            ("task", json!("different")),
            ("index", json!(1)),
            ("binding", json!("A".repeat(64))),
        ] {
            let mut cancel = key("cancel_hold", "i");
            cancel[field] = invalid;
            assert!(call(&mut s, cancel).is_err());
        }
        assert_eq!(remaining(&mut s), 0);
        call(&mut s, key("cancel_hold", "i")).unwrap();
        request["account"] = json!("u");
        assert!(call(&mut s, request).is_err());
        assert!(call(&mut s, reserve("i", 1)).is_err());
        assert!(call(&mut s, key("start_hold", "i")).is_err());
        assert_eq!(remaining(&mut s), 10);
    }

    #[test]
    fn no_overcommit_or_rounding_at_integer_bounds() {
        let mut s = setup(i64::MAX);
        for (field, wrong) in [
            ("binding", json!("z".repeat(64))),
            ("binding", json!("a".repeat(63))),
            ("ceiling", json!(u64::MAX)),
            ("ceiling", json!(-1)),
            ("ceiling", json!(true)),
            ("ceiling", json!(1.0)),
            ("invocation", json!("")),
            ("index", json!(1)),
            ("extra", json!("no")),
        ] {
            let mut req = reserve("i", 1);
            req[field] = wrong;
            assert!(call(&mut s, req).is_err());
        }
        call(&mut s, reserve("i", i64::MAX)).unwrap();
        assert_eq!(remaining(&mut s), 0);
        assert!(call(&mut s, reserve("j", 1)).is_err());
        call(&mut s, key("start_hold", "i")).unwrap();
        call(&mut s, settle("i", i64::MAX - 1)).unwrap();
        call(&mut s, reserve("j", 1)).unwrap();
        assert_eq!(remaining(&mut s), 0);
        call(&mut s, key("cancel_hold", "j")).unwrap();
        assert_eq!(remaining(&mut s), 1);
        call(&mut s, reserve("free", 0)).unwrap();
        assert!(call(&mut s, finish()).is_err());
        call(&mut s, key("cancel_hold", "free")).unwrap();
        call(&mut s, finish()).unwrap();
    }
}
