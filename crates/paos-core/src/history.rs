use super::{
    audit_event, check_pilot_version, db, snapshot::SNAPSHOT_VERSION, valid_pilot_run_id, Core,
    DB_BUSY_TIMEOUT, DB_VERSION,
};
use paos_types::{Code, Reading, Result, ACTOR, DOMAIN, ISSUER, TASK};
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
        let mut conn = db(Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_ONLY,
        ))?;
        db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let source = match check_pilot_version(&tx, false, DB_VERSION) {
            Ok(_) => "active",
            Err(Code::VersionMismatch) => {
                check_pilot_version(&tx, false, SNAPSHOT_VERSION)?;
                "snapshot"
            }
            Err(code) => return Err(code),
        };

        let (status, invocation) = db(tx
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
            let mut statement = db(tx.prepare(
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
        db(tx.commit())?;
        Ok(json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "source": source,
            "run_id": run_id,
            "run_status": status,
            "invocation": invocation,
            "events": events,
            "next_cursor": next_cursor,
        }))
    }
}
