use super::{
    audit_event, check_pilot_version, db, valid_pilot_run_id, Core, DB_BUSY_TIMEOUT, DB_VERSION,
};
use paos_types::{valid_id, Code, Result, ACTOR, DOMAIN, ISSUER, TASK};
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, Row, TransactionBehavior};
use serde::Deserialize;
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

/// Check structural invariants during an in-progress write.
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

// Only committed states use this projection, including the state before a
// write. During a transition run state can legitimately lead its journal.
pub(super) const RUN_OWNERS: &str = "
    SELECT r.domain_id,r.id,r.status,i.id,
           i.run_id IS NULL OR (i.id IS NOT NULL AND i.domain_id=r.domain_id
                                AND i.task_id=r.task_id AND i.actor_id=?1 AND i.status='succeeded'),
           b.invocation_id IS NOT NULL, b.domain_id=i.domain_id AND b.actor_id=i.actor_id,
           b.instance_id,b.arguments_digest,b.idempotency_key
    FROM runs r LEFT JOIN invocations i ON i.run_id=r.id
    LEFT JOIN local_invocation_bindings b ON b.invocation_id=i.id";

pub(super) struct RunOwner {
    domain: String,
    id: String,
    status: String,
    invocation: Option<String>,
    consistent: bool,
    daemon: bool,
    binding_valid: bool,
}

impl RunOwner {
    pub(super) fn from_row(row: &Row<'_>) -> rusqlite::Result<Self> {
        let daemon = row.get::<_, bool>(5)?;
        let binding_valid = !daemon
            || (row.get::<_, bool>(6)?
                && row.get::<_, String>(7)? == super::DEMO_INSTANCE
                && row.get::<_, String>(8)? == super::demo_arguments_digest()
                && valid_id(&row.get::<_, String>(9)?));
        Ok(Self {
            domain: row.get(0)?,
            id: row.get(1)?,
            status: row.get(2)?,
            invocation: row.get(3)?,
            consistent: row.get(4)?,
            daemon,
            binding_valid,
        })
    }

    fn source(&self) -> String {
        super::lifecycle_event_reference("run", &format!("{}\0{}", self.domain, self.id))
    }
}

// Parse the original text, not a Value that has already collapsed duplicate
// JSON keys. These are exactly the four payload shapes emitted by pilot-3.
#[derive(Deserialize)]
#[serde(untagged, deny_unknown_fields)]
enum Body {
    Created {
        status: String,
    },
    Changed {
        from: String,
        to: String,
    },
    Call {
        invocation_id: String,
        status: String,
    },
    Progress {
        invocation_id: String,
        from: String,
        to: String,
    },
}

fn matches_event(owner: &RunOwner, step: i64, kind: &str, correlation: &str, raw: &str) -> bool {
    let Ok(body) = serde_json::from_str::<Body>(raw) else {
        return false;
    };
    let run_ref = || super::lifecycle_correlation_reference(&owner.id);
    let call = owner.invocation.as_deref();
    let call_matches =
        || call.is_some_and(|id| correlation == super::lifecycle_correlation_reference(id));
    match (step, kind, body) {
        (1, "run.created", Body::Created { status }) => {
            status == "queued"
                && (correlation == run_ref()
                    || (owner.id.strip_prefix("run:") == call && call_matches()))
        }
        (2, "run.state_changed", Body::Changed { from, to }) => {
            from == "queued"
                && match to.as_str() {
                    "canceled" => call.is_none() && correlation == run_ref(),
                    "running" => call_matches(),
                    _ => false,
                }
        }
        (
            3,
            "invocation.created",
            Body::Call {
                invocation_id,
                status,
            },
        ) => status == "pending" && Some(invocation_id.as_str()) == call && call_matches(),
        (
            4..=6,
            "invocation.state_changed",
            Body::Progress {
                invocation_id,
                from,
                to,
            },
        ) => {
            Some(invocation_id.as_str()) == call
                && call_matches()
                && matches!(
                    (step, from.as_str(), to.as_str()),
                    (4, "pending", "authorized")
                        | (5, "authorized", "dispatching")
                        | (6, "dispatching", "succeeded")
                )
        }
        (7, "run.state_changed", Body::Changed { from, to }) => {
            from == "running" && to == "succeeded" && call_matches()
        }
        _ => false,
    }
}

pub(super) struct CheckedEvents {
    pub(super) matches_run: bool,
    pub(super) matches_events: bool,
    pub(super) matches_binding: bool,
    high_water: i64,
    complete: bool,
    page: Vec<Value>,
}

// One indexed traversal per run. Snapshots pass a zero page size and retain
// no events. Active readers validate skipped rows and the suffix as well.
pub(super) fn committed_events(
    conn: &Connection,
    owner: &RunOwner,
    after: i64,
    limit: usize,
) -> Result<Option<CheckedEvents>> {
    let source = owner.source();
    let mut query = db(conn.prepare_cached(
        "SELECT s.last_sequence,s.history_complete,e.id,e.sequence,e.event_type,
                e.occurred_at,e.correlation_id,e.payload_json
         FROM event_streams s LEFT JOIN lifecycle_events e
           ON e.domain_id=s.domain_id AND e.source_id=s.source_id
         WHERE s.domain_id=?1 AND s.source_id=?2 ORDER BY e.sequence",
    ))?;
    let mut rows = db(query.query(params![owner.domain, source]))?;
    let Some(first) = db(rows.next())? else {
        return Ok(None);
    };
    let high_water: i64 = db(first.get(0))?;
    let complete = match db(first.get::<_, i64>(1))? {
        0 => false,
        1 => true,
        _ => return Err(Code::Internal),
    };
    // One invocation per run. In this pilot, even a successful invocation
    // has just seven events, or six if the run predated journaling.
    let max_events = if complete { 7 } else { 6 };
    if !(0..=max_events).contains(&high_water) {
        return Err(Code::Internal);
    }
    let mut row = first;
    let mut seen = 0_i64;
    let mut page = Vec::with_capacity(limit);
    let mut matches_events = true;
    // A direct call creates its own run or predates the journal entirely.
    // Only the daemon can invoke a run prepared before migration, even if
    // its ID happens to match the one a direct call would derive.
    let mut matches_binding = owner.binding_valid
        && (owner.daemon
            || owner.invocation.as_deref().is_none_or(|id| {
                (complete || high_water == 0) && owner.id.strip_prefix("run:") == Some(id)
            }));
    while let Some(seq) = db(row.get::<_, Option<i64>>(3))? {
        if seen == high_water {
            return Err(Code::Internal);
        }
        seen += 1;
        // Borrow the row while validating. In particular, check the payload
        // size before allocating a copy of an untrusted text field.
        let field = |column: usize| {
            db(row.get_ref(column))?
                .as_str()
                .map_err(|_| Code::Internal)
        };
        let id = field(2)?;
        let kind = field(4)?;
        let time = field(5)?;
        let correlation = field(6)?;
        let raw = field(7)?;
        let step = seq
            .checked_add(i64::from(!complete))
            .ok_or(Code::Internal)?;
        if seq != seen
            || id != super::lifecycle_event_id(&owner.domain, &source, seq)
            || (kind == "run.created") != (step == 1)
            || (!complete && seq == 1 && kind != "run.state_changed")
        {
            return Err(Code::Internal);
        }
        let payload = super::validate_lifecycle_event_fields(kind, time, correlation, raw)?;
        matches_events &= matches_event(owner, step, kind, correlation, raw);
        if step == 1 {
            if let Some(invocation) = &owner.invocation {
                let origin = if owner.daemon { &owner.id } else { invocation };
                matches_binding &= correlation == super::lifecycle_correlation_reference(origin);
            }
        }
        if seq > after && page.len() < limit {
            page.push(json!({
                "kind":"event", "schema_version":"0.1", "id":id, "domain_id":owner.domain,
                "source_id":source, "event_type":kind, "sequence":seq, "occurred_at":time,
                "correlation_id":correlation, "payload":payload,
            }));
        }
        let Some(next) = db(rows.next())? else { break };
        row = next;
    }
    if high_water != seen || (complete && seen == 0) {
        return Err(Code::Internal);
    }
    // A pre-journal run can migrate in any existing state with no recorded
    // events. Once it changes, only the creation record is absent.
    let matches_run = owner.consistent
        && valid_pilot_run_id(&owner.id)
        && owner.invocation.as_deref().is_none_or(valid_id)
        && if !complete && seen == 0 {
            // In particular, an empty journal must not separate a migrated
            // success from its persisted invocation.
            (owner.status == "succeeded") == owner.invocation.is_some()
        } else {
            matches!(
                (
                    owner.status.as_str(),
                    owner.invocation.is_some(),
                    seen + i64::from(!complete)
                ),
                ("queued", false, 1) | ("canceled", false, 2) | ("succeeded", true, 7)
            )
        };
    Ok(Some(CheckedEvents {
        matches_run,
        matches_events,
        matches_binding,
        high_water,
        complete,
        page,
    }))
}

fn checked_run_events(
    conn: &Connection,
    run_id: &str,
    after: i64,
    limit: usize,
) -> Result<(String, CheckedEvents)> {
    let owner = db(conn
        .query_row(
            &format!("{RUN_OWNERS} WHERE r.id=?2 AND r.domain_id=?3 AND r.task_id=?4"),
            params![ACTOR, run_id, DOMAIN, TASK],
            RunOwner::from_row,
        )
        .optional())?
    .ok_or(Code::NotFound)?;
    let checked = committed_events(conn, &owner, after, limit)?.ok_or(Code::Internal)?;
    if !checked.matches_run || !checked.matches_events || !checked.matches_binding {
        return Err(Code::Internal);
    }
    Ok((owner.source(), checked))
}

// The caller has already found the run or a receipt referring to it. Check
// the committed prefix before changing state, never during a transition.
pub(super) fn require_committed_run(conn: &Connection, run_id: &str) -> Result<()> {
    checked_run_events(conn, run_id, 0, 0)
        .map(|_| ())
        .map_err(|_| Code::Internal)
}

// Older read-only databases have no lifecycle journal. Never infer the
// version from a missing table since an active database could be damaged.
pub(super) fn journal_required(conn: &Connection) -> Result<bool> {
    let version: String = db(conn.query_row(
        "SELECT value FROM metadata WHERE key='version'",
        [],
        |row| row.get(0),
    ))?;
    match version.as_str() {
        DB_VERSION | super::snapshot::SNAPSHOT_VERSION => Ok(true),
        super::LEGACY_DB_VERSION
        | super::PREVIOUS_DB_VERSION
        | super::snapshot::LEGACY_SNAPSHOT_VERSION => Ok(false),
        _ => Err(Code::VersionMismatch),
    }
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
            .map(super::decode_demo_reading)
            .transpose()?;
        if (self.status == "succeeded") != reading.is_some() {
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
        let (source_id, checked) =
            checked_run_events(&tx, run_id, after_sequence, usize::from(limit))?;
        let high_water = checked.high_water;
        let history_complete = checked.complete;
        if after_sequence > high_water {
            return Err(Code::InvalidArgument);
        }
        let events = checked.page;
        let next_cursor = events.last().and_then(|event| {
            (event["sequence"].as_i64()? < high_water).then(|| event["sequence"].clone())
        });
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
        Ok(_) => {
            // A legacy label must not silence evidence that a migration has
            // already populated the journal. The migration writer rejects it too.
            if !journal_required(conn)? {
                for table in ["event_streams", "lifecycle_events"] {
                    if super::snapshot::has_table(conn, table)?
                        && db(conn.query_row(
                            &format!("SELECT EXISTS(SELECT 1 FROM {table})"),
                            [],
                            |row| row.get::<_, bool>(0),
                        ))?
                    {
                        return Err(Code::Internal);
                    }
                }
            }
            Ok("active")
        }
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
    if journal_required(conn)? {
        require_committed_run(conn, run_id)?;
    }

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
