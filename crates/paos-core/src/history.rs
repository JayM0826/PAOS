use super::{
    audit_event, check_pilot_version, db, valid_pilot_run_id, Core, DB_BUSY_TIMEOUT, DB_VERSION,
};
use paos_types::{valid_id, Code, Reading, Result, ACTOR, DOMAIN, ISSUER, TASK};
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use serde_json::{json, Value};
use std::path::Path;

// A migrated run has no creation event. If it later changes state, that
// transition starts its incomplete stream. Check the entire stream even when
// the requested page skips the first event or ends before a duplicate.
pub(super) const INVALID_STREAM: &str = "
    typeof(s.last_sequence)<>'integer'
    OR typeof(s.history_complete)<>'integer'
    OR s.history_complete NOT IN (0,1)
    OR count(e.sequence) <> s.last_sequence
    OR count(e.sequence) FILTER (WHERE typeof(e.sequence)<>'integer') > 0
    OR coalesce(min(e.sequence),1) <> 1
    OR coalesce(max(e.sequence),0) <> s.last_sequence
    OR count(*) FILTER (WHERE e.event_type='run.created') <> s.history_complete
    OR (s.last_sequence>0 AND max(e.event_type) FILTER (WHERE e.sequence=1) <>
        CASE WHEN s.history_complete=1 THEN 'run.created' ELSE 'run.state_changed' END)";

/// Look up an existing stream in the caller's read or write transaction.
/// A missing or inconsistent head must never be interpreted as sequence zero.
pub(super) fn checked_stream_head(conn: &Connection, source_id: &str) -> Result<(i64, bool)> {
    db(conn.query_row(
        &format!(
            "SELECT s.last_sequence,s.history_complete FROM event_streams s
             LEFT JOIN lifecycle_events e
               ON e.domain_id=s.domain_id AND e.source_id=s.source_id
             WHERE s.domain_id=?1 AND s.source_id=?2
             GROUP BY s.domain_id,s.source_id,s.last_sequence,s.history_complete
             HAVING NOT ({INVALID_STREAM})"
        ),
        params![DOMAIN, source_id],
        |row| Ok((row.get(0)?, row.get(1)?)),
    ))
}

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
    /// Read the append-only lifecycle stream for one locally stored run.
    pub fn read_run_events(
        &mut self,
        run_id: &str,
        after_sequence: i64,
        limit: u16,
    ) -> Result<Value> {
        Self::validate_event_query(run_id, after_sequence, limit)?;
        Self::query_run_events(&mut self.conn, run_id, after_sequence, limit)
    }

    /// Inspect the journal without starting a writer or upgrading an older database.
    pub fn read_run_events_at(
        path: impl AsRef<Path>,
        run_id: &str,
        after_sequence: i64,
        limit: u16,
    ) -> Result<Value> {
        Self::validate_event_query(run_id, after_sequence, limit)?;
        let mut conn = super::open_pilot_read_only(path)?;
        Self::query_run_events(&mut conn, run_id, after_sequence, limit)
    }

    fn validate_event_query(run_id: &str, after_sequence: i64, limit: u16) -> Result<()> {
        if !valid_pilot_run_id(run_id) || after_sequence < 0 || !(1..=100).contains(&limit) {
            return Err(Code::InvalidArgument);
        }
        Ok(())
    }

    fn query_run_events(
        conn: &mut Connection,
        run_id: &str,
        after_sequence: i64,
        limit: u16,
    ) -> Result<Value> {
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        check_pilot_version(&tx, false, DB_VERSION)?;
        let version: String = db(tx.query_row(
            "SELECT value FROM metadata WHERE key='version'",
            [],
            |row| row.get(0),
        ))?;
        if version != DB_VERSION {
            return Err(Code::VersionMismatch);
        }
        let exists: bool = db(tx.query_row(
            "SELECT EXISTS(SELECT 1 FROM runs WHERE id=?1 AND domain_id=?2 AND task_id=?3)",
            params![run_id, DOMAIN, TASK],
            |row| row.get(0),
        ))?;
        if !exists {
            return Err(Code::NotFound);
        }
        let has_journal: bool = db(tx.query_row(
            "SELECT EXISTS(SELECT 1 FROM sqlite_schema WHERE type='table' AND name='lifecycle_events')",
            [],
            |row| row.get(0),
        ))?;
        if !has_journal {
            return Err(Code::Internal);
        }
        let source_id = super::lifecycle_event_reference("run", &format!("{DOMAIN}\0{run_id}"));
        let (high_water, history_complete) = checked_stream_head(&tx, &source_id)?;
        if after_sequence > high_water {
            return Err(Code::InvalidArgument);
        }
        let mut rows = {
            let mut statement = db(tx.prepare(
                "SELECT id,domain_id,source_id,sequence,event_type,occurred_at,correlation_id,payload_json
                 FROM lifecycle_events WHERE domain_id=?1 AND source_id=?2 AND sequence>?3
                 ORDER BY sequence LIMIT ?4",
            ))?;
            let rows = db(statement.query_map(
                params![DOMAIN, source_id, after_sequence, i64::from(limit) + 1],
                |row| {
                    Ok((
                        row.get::<_, String>(0)?,
                        row.get::<_, String>(1)?,
                        row.get::<_, String>(2)?,
                        row.get::<_, i64>(3)?,
                        row.get::<_, String>(4)?,
                        row.get::<_, String>(5)?,
                        row.get::<_, String>(6)?,
                        row.get::<_, String>(7)?,
                    ))
                },
            ))?;
            db(rows.collect::<rusqlite::Result<Vec<_>>>())?
        };
        let page_len = usize::from(limit);
        let has_more = rows.len() > page_len;
        rows.truncate(page_len);
        let mut expected = after_sequence.checked_add(1).ok_or(Code::InvalidArgument)?;
        let mut events = Vec::with_capacity(rows.len());
        for (
            id,
            domain_id,
            source_id,
            sequence,
            event_type,
            occurred_at,
            correlation_id,
            payload_json,
        ) in rows
        {
            if sequence != expected
                || domain_id != DOMAIN
                || source_id
                    != super::lifecycle_event_reference("run", &format!("{DOMAIN}\0{run_id}"))
                || id != super::lifecycle_event_id(&domain_id, &source_id, sequence)
            {
                return Err(Code::Internal);
            }
            expected = expected.checked_add(1).ok_or(Code::Internal)?;
            let payload = super::validate_lifecycle_event_fields(
                &event_type,
                &occurred_at,
                &correlation_id,
                &payload_json,
            )?;
            events.push(json!({
                "kind":"event",
                "schema_version":"0.1",
                "id":id,
                "domain_id":domain_id,
                "source_id":source_id,
                "event_type":event_type,
                "sequence":sequence,
                "occurred_at":occurred_at,
                "correlation_id":correlation_id,
                "payload":payload,
            }));
        }
        if after_sequence < high_water && events.is_empty() {
            return Err(Code::Internal);
        }
        let next_cursor = if has_more {
            events.last().map(|event| event["sequence"].clone())
        } else {
            None
        };
        db(tx.commit())?;
        Ok(json!({
            "mode":"LOCAL_SIMULATION_ONLY",
            "source":"active",
            "run_id":run_id,
            "source_id":source_id,
            "history_complete":history_complete,
            "high_water":high_water,
            "events":events,
            "next_cursor":next_cursor,
        }))
    }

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
    let requested_path = path.as_ref();
    let store = super::storage::Store::open(requested_path)?;
    store.validate_environment()?;
    let database_path = if store.is_protected() {
        store.path()
    } else {
        requested_path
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
            super::snapshot::snapshot_format(conn)?;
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
