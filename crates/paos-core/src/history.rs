use super::{
    audit_event, check_pilot_version, db, snapshot::SNAPSHOT_VERSION, valid_pilot_run_id, Core,
    DB_BUSY_TIMEOUT, DB_VERSION,
};
use paos_types::{valid_id, Code, Reading, Result, ACTOR, DOMAIN, ISSUER, TASK};
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use serde_json::{json, Value};
use std::path::Path;

struct Invocation {
    id: String,
    status: String,
    grant_id: String,
    revoked: bool,
    result_json: Option<String>,
}

impl Invocation {
    fn view(&self) -> Result<Value> {
        let reading = self
            .result_json
            .as_deref()
            .map(serde_json::from_str::<Reading>)
            .transpose()
            .map_err(|_| Code::Internal)?;
        if reading
            .as_ref()
            .is_some_and(|value| !value.simulated || value.unit != "celsius")
        {
            return Err(Code::Internal);
        }
        Ok(json!({
            "id": self.id,
            "status": self.status,
            "grant_id": self.grant_id,
            "grant_revoked": self.revoked,
            "reading": reading,
        }))
    }
}

impl Core {
    /// Read saved run history as the trusted local operator, without invoking anything.
    pub fn read_run_history(
        path: impl AsRef<Path>,
        run_id: &str,
        after_seq: i64,
        limit: u16,
    ) -> Result<Value> {
        if !valid_pilot_run_id(run_id) || after_seq < 0 || !(1..=100).contains(&limit) {
            return Err(Code::InvalidArgument);
        }
        let mut conn = history_reader(path)?;
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let source = history_source(&tx)?;
        let mut history = run_history(&tx, run_id, after_seq, limit)?;
        history["source"] = json!(source);
        history["mode"] = json!("LOCAL_SIMULATION_ONLY");
        db(tx.commit())?;
        Ok(history)
    }

    /// Capture one bounded page of run histories in a single read transaction.
    pub fn read_task_center(path: impl AsRef<Path>, after: Option<&str>) -> Result<Value> {
        Self::read_task_center_page(path, after, None)
    }

    /// Capture run histories and saved plan progress in one read transaction.
    pub fn read_task_center_page(
        path: impl AsRef<Path>,
        after_run: Option<&str>,
        after_plan: Option<&str>,
    ) -> Result<Value> {
        const RUN_LIMIT: u16 = 100;
        const EVENT_LIMIT: u16 = 20;
        if after_run.is_some_and(|id| !valid_pilot_run_id(id))
            || after_plan.is_some_and(|id| !valid_id(id))
        {
            return Err(Code::InvalidArgument);
        }
        let mut conn = history_reader(path)?;
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let source = history_source(&tx)?;
        let mut ids = {
            let mut statement = db(tx.prepare(
                "SELECT id FROM runs WHERE domain_id=?1 AND task_id=?2 AND id>?3
                 ORDER BY id LIMIT ?4",
            ))?;
            let rows = db(statement.query_map(
                params![
                    DOMAIN,
                    TASK,
                    after_run.unwrap_or(""),
                    i64::from(RUN_LIMIT) + 1
                ],
                |row| row.get::<_, String>(0),
            ))?;
            db(rows.collect::<rusqlite::Result<Vec<_>>>())?
        };
        let run_limit = usize::from(RUN_LIMIT);
        let next_cursor = (ids.len() > run_limit).then(|| ids[run_limit - 1].clone());
        ids.truncate(run_limit);
        let runs = ids
            .iter()
            .map(|id| run_history(&tx, id, 0, EVENT_LIMIT))
            .collect::<Result<Vec<_>>>()?;
        let (plans, next_plan_cursor) = super::plans::plan_page(&tx, after_plan)?;
        db(tx.commit())?;
        Ok(json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "source": source,
            "runs": runs,
            "next_cursor": next_cursor,
            "plans": plans,
            "next_plan_cursor": next_plan_cursor,
        }))
    }
}

pub(super) fn history_reader(path: impl AsRef<Path>) -> Result<Connection> {
    let store = super::storage::Store::open(path.as_ref())?;
    store.validate_environment()?;
    let database_path = if store.is_protected() {
        store.path()
    } else {
        path.as_ref()
    };
    let conn = db(Connection::open_with_flags(
        database_path,
        OpenFlags::SQLITE_OPEN_READ_ONLY,
    ))?;
    db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
    if store.is_protected() {
        db(conn.pragma_update(None, "temp_store", "FILE"))?;
    }
    Ok(conn)
}

pub(super) fn history_source(conn: &Connection) -> Result<&'static str> {
    match check_pilot_version(conn, false, DB_VERSION) {
        Ok(_) => Ok("active"),
        Err(Code::VersionMismatch) => {
            check_pilot_version(conn, false, SNAPSHOT_VERSION)?;
            Ok("snapshot")
        }
        Err(code) => Err(code),
    }
}

pub(super) fn audit_export_source(conn: &Connection) -> Result<&'static str> {
    let source = history_source(conn)?;
    if source == "snapshot" {
        super::snapshot::validate_snapshot_integrity(conn)?;
    }
    Ok(source)
}

fn run_history(conn: &Connection, run_id: &str, after_seq: i64, limit: u16) -> Result<Value> {
    let (status, invocation) = db(conn
        .query_row(
            "SELECT r.status,i.id,i.status,i.grant_id,g.revoked,i.result_json
                 FROM runs r
                 LEFT JOIN invocations i ON i.run_id=r.id AND i.domain_id=r.domain_id
                     AND i.task_id=r.task_id AND i.actor_id=?4
                 LEFT JOIN grants g ON g.id=i.grant_id AND g.domain_id=i.domain_id
                 WHERE r.id=?1 AND r.domain_id=?2 AND r.task_id=?3",
            params![run_id, DOMAIN, TASK, ACTOR],
            |row| {
                let invocation = match row.get::<_, Option<String>>(1)? {
                    Some(id) => Some(Invocation {
                        id,
                        status: row.get(2)?,
                        grant_id: row.get(3)?,
                        revoked: row.get(4)?,
                        result_json: row.get(5)?,
                    }),
                    None => None,
                };
                Ok((row.get::<_, String>(0)?, invocation))
            },
        )
        .optional())?
    .ok_or(Code::NotFound)?;

    // Denials record a caller-supplied request ID, which is insufficient
    // to attribute a rejected request to this specific persisted run.
    let mut events = {
        let mut statement = db(conn.prepare(
            "SELECT seq,timestamp,actor_id,domain_id,request_id,action,outcome
                 FROM audit WHERE seq>?1 AND domain_id=?2 AND (
                   (request_id=?3 AND actor_id=?4 AND action='run.cancel') OR
                   (request_id=?5 AND actor_id=?6 AND
                    action IN ('invocation.authorize','invocation.complete','invocation.replay'))
                 )
                 ORDER BY seq LIMIT ?7",
        ))?;
        let request_id = invocation.as_ref().map(|entry| entry.id.as_str());
        let rows = db(statement.query_map(
            params![
                after_seq,
                DOMAIN,
                run_id,
                ISSUER,
                request_id,
                ACTOR,
                i64::from(limit) + 1
            ],
            audit_event,
        ))?;
        db(rows.collect::<rusqlite::Result<Vec<_>>>())?
    };
    let limit = usize::from(limit);
    let next_cursor = (events.len() > limit).then(|| events[limit - 1]["seq"].clone());
    events.truncate(limit);
    let invocation = invocation.as_ref().map(Invocation::view).transpose()?;
    Ok(json!({
        "run_id": run_id,
        "run_status": status,
        "invocation": invocation,
        "events": events,
        "next_cursor": next_cursor,
    }))
}
