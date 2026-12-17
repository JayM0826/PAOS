use super::{db, open_pilot_read_only, status_counts, Core, DB_BUSY_TIMEOUT, DB_VERSION};
use paos_types::{transition, Code, Result};
use rusqlite::{
    types::FromSql, Connection, OpenFlags, OptionalExtension, Row, TransactionBehavior,
};
use serde_json::{json, Value};
use std::cmp::Ordering;
use std::fs::{self, DirBuilder, OpenOptions};
use std::io;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

pub(super) const SNAPSHOT_VERSION: &str = "pilot-snapshot-2";
pub(super) const LEGACY_SNAPSHOT_VERSION: &str = "pilot-snapshot-1";

struct StagingDirectory(PathBuf);

impl Drop for StagingDirectory {
    fn drop(&mut self) {
        for file in [
            "snapshot.sqlite-journal",
            "snapshot.sqlite",
            "snapshot.sqlite-wal",
            "snapshot.sqlite-shm",
        ] {
            let _ = fs::remove_file(self.0.join(file));
        }
        let _ = fs::remove_dir(&self.0);
    }
}

impl Core {
    /// Export a consistent pilot snapshot for local inspection.
    pub fn create_snapshot(
        source: impl AsRef<Path>,
        destination: impl AsRef<Path>,
    ) -> Result<Value> {
        Self::create_snapshot_with_before_copy(source, destination, || {})
    }

    fn create_snapshot_with_before_copy(
        source: impl AsRef<Path>,
        destination: impl AsRef<Path>,
        before_copy: impl FnOnce(),
    ) -> Result<Value> {
        let source = open_pilot_read_only(source)?;
        let destination = destination.as_ref();
        let name = destination.file_name().ok_or(Code::InvalidArgument)?;
        let filename = name
            .to_str()
            .ok_or(Code::InvalidArgument)?
            .to_ascii_lowercase();
        if ["-journal", "-wal", "-shm"]
            .iter()
            .any(|suffix| filename.ends_with(suffix))
        {
            return Err(Code::InvalidArgument);
        }
        let parent = destination
            .parent()
            .filter(|path| !path.as_os_str().is_empty())
            .unwrap_or(Path::new("."));
        let parent = std::env::current_dir().map_err(io_code)?.join(parent);
        let destination = parent.join(name);
        match fs::symlink_metadata(&destination) {
            Ok(_) => return Err(Code::Conflict),
            Err(error) if error.kind() == io::ErrorKind::NotFound => {}
            Err(error) => return Err(io_code(error)),
        }

        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| Code::Internal)?
            .as_nanos();
        let dir = parent.join(format!(".paos-snapshot-{}-{nonce}", std::process::id()));
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            DirBuilder::new()
                .mode(0o700)
                .create(&dir)
                .map_err(io_code)?;
        }
        #[cfg(not(unix))]
        DirBuilder::new().create(&dir).map_err(io_code)?;
        let stage = StagingDirectory(dir);
        let staged = stage.0.join("snapshot.sqlite");
        let filename = staged.to_str().ok_or(Code::InvalidArgument)?;
        before_copy();
        snapshot_db(source.execute("VACUUM INTO ?1", [filename]))?;
        drop(source);

        // Convert the private staging copy to its inspection format before
        // publishing it. Every normal Core opener rejects this version.
        let copy = snapshot_db(Connection::open_with_flags(
            &staged,
            OpenFlags::SQLITE_OPEN_READ_WRITE,
        ))?;
        finalize_snapshot_copy(&copy)?;
        drop(copy);
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&staged, fs::Permissions::from_mode(0o600)).map_err(io_code)?;
        }
        let summary = Self::inspect_snapshot(&staged)?;
        let file = OpenOptions::new()
            .write(true)
            .open(&staged)
            .map_err(io_code)?;
        file.sync_all().map_err(io_code)?;
        drop(file);

        // Creating the final hard link is atomic and never replaces a file
        // created by another process while the snapshot was in progress.
        fs::hard_link(&staged, &destination).map_err(io_code)?;
        sync_snapshot_parent(&destination)?;
        Ok(summary)
    }

    /// Read the format, SQLite integrity and committed counters without activation.
    pub fn inspect_snapshot(path: impl AsRef<Path>) -> Result<Value> {
        let mut conn = open_snapshot_reader(path)?;
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let format = validate_snapshot(&tx)?;
        if format == SNAPSHOT_VERSION && !run_stream_coverage(&tx)? {
            return Err(Code::Internal);
        }
        let source_format = db(tx
            .query_row(
                "SELECT value FROM metadata WHERE key='snapshot.source_format'",
                [],
                |row| row.get::<_, String>(0),
            )
            .optional())?
        .unwrap_or_else(|| "unknown-legacy-source".to_owned());
        let audit_watermark = audit_watermark(&tx)?;
        let status = status_counts(&tx)?;
        db(tx.commit())?;
        Ok(json!({
            "format": format,
            "source_format": source_format,
            "audit_watermark": audit_watermark,
            "integrity": "ok",
            "status": status,
        }))
    }

    /// Compare two inspection snapshots without advancing authority.
    pub fn compare_snapshots(
        baseline: impl AsRef<Path>,
        candidate: impl AsRef<Path>,
    ) -> Result<Value> {
        let mut baseline = open_snapshot_reader(baseline)?;
        let mut candidate = open_snapshot_reader(candidate)?;
        let prior = db(baseline.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let next = db(candidate.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let prior_format = validate_snapshot(&prior)?;
        let next_format = validate_snapshot(&next)?;
        let audit = retained_rows::<i64>(
            &prior, &next,
            "SELECT seq,timestamp,actor_id,domain_id,request_id,action,outcome FROM audit ORDER BY seq",
            RowCoverage::Prefix, same_row,
        )?;
        let domains = retained_rows::<String>(
            &prior,
            &next,
            "SELECT id,epoch,term FROM domains ORDER BY id",
            RowCoverage::Subset,
            nondecreasing_pair,
        )?;
        let grants = retained_rows::<String>(
            &prior,
            &next,
            "SELECT id,calls,revoked,domain_id,issuer_id,subject_id,audience_id,capability_id,
                    capability_version,task_id,epoch,term,not_before,expires_at,max_calls
             FROM grants ORDER BY id",
            RowCoverage::Subset,
            |before, after| Ok(nondecreasing_pair(before, after)? && same_fields(before, after, 3)?),
        )?;
        let tasks = retained_rows::<String>(
            &prior,
            &next,
            "SELECT id,domain_id,owner_id FROM tasks ORDER BY id",
            RowCoverage::Subset,
            same_row,
        )?;
        let runs = retained_rows::<String>(
            &prior,
            &next,
            "SELECT id,task_id,domain_id,status FROM runs ORDER BY id",
            RowCoverage::Subset,
            |before, after| {
                let from: String = before.get(3)?;
                let to: String = after.get(3)?;
                // Snapshots can span the pilot's atomic queued -> running -> terminal write.
                let advances = from == to
                    || transition("run", &from, &to).is_ok()
                    || (from == "queued" && transition("run", "running", &to).is_ok());
                Ok(advances
                    && before.get_ref(1)? == after.get_ref(1)?
                    && before.get_ref(2)? == after.get_ref(2)?)
            },
        )? && run_stream_coverage(&prior)?
            && run_stream_coverage(&next)?;
        let receipts = retained_rows::<String>(
            &prior,
            &next,
            "SELECT id,domain_id,run_id,task_id,actor_id,grant_id,capability_id,
                    capability_version,unit,result_json
             FROM invocations WHERE status='succeeded' ORDER BY id",
            RowCoverage::Subset,
            same_row,
        )?;
        let bindings = retained_optional_table(
            &prior,
            &next,
            "local_invocation_bindings",
            "SELECT invocation_id,domain_id,actor_id,idempotency_key,instance_id,arguments_digest
             FROM local_invocation_bindings ORDER BY invocation_id",
            same_row,
        )?;
        let plans = retained_optional_table(
            &prior,
            &next,
            "local_plans",
            "SELECT id,definition FROM local_plans ORDER BY id",
            |before, after| {
                Ok(super::plans::retain_plan(
                    before.get_ref(1)?.as_str()?,
                    after.get_ref(1)?.as_str()?,
                ))
            },
        )?;
        let event_streams = retained_optional_table(
            &prior,
            &next,
            "event_streams",
            "SELECT domain_id||char(0)||source_id,domain_id,source_id,last_sequence,history_complete
             FROM event_streams ORDER BY domain_id,source_id",
            |before, after| {
                Ok(before.get::<_, String>(1)? == after.get::<_, String>(1)?
                    && before.get::<_, String>(2)? == after.get::<_, String>(2)?
                    && after.get::<_, i64>(3)? >= before.get::<_, i64>(3)?
                    && before.get::<_, i64>(4)? == after.get::<_, i64>(4)?)
            },
        )?;
        let lifecycle_events = retained_optional_table(
            &prior,
            &next,
            "lifecycle_events",
            "SELECT id,domain_id,source_id,sequence,event_type,occurred_at,correlation_id,payload_json
             FROM lifecycle_events ORDER BY id",
            same_row,
        )?;
        // Snapshot v1 never recorded lifecycle events. If it already contained runs,
        // a v2 candidate can preserve run rows but cannot prove the missing event prefix.
        let prior_run_count: i64 =
            db(prior.query_row("SELECT count(*) FROM runs", [], |row| row.get(0)))?;
        let lifecycle_history_coverage = prior_format != LEGACY_SNAPSHOT_VERSION
            || next_format != SNAPSHOT_VERSION
            || prior_run_count == 0;
        let summary = json!({
            "format": SNAPSHOT_VERSION,
            "baseline_audit_watermark": audit_watermark(&prior)?,
            "candidate_audit_watermark": audit_watermark(&next)?,
            "continuous": audit && domains && grants && tasks && runs && receipts && bindings
                && plans && event_streams && lifecycle_events && lifecycle_history_coverage,
            "checks": {
                "audit_prefix": audit,
                "domain_epochs_and_terms": domains,
                "grant_quota_and_revocation": grants,
                "task_ownership": tasks,
                "run_lifecycle": runs,
                "completed_receipts": receipts,
                "replay_bindings": bindings,
                "local_plans": plans,
                "event_stream_heads": event_streams,
                "lifecycle_events": lifecycle_events,
                "lifecycle_history_coverage": lifecycle_history_coverage,
            },
        });
        db(prior.commit())?;
        db(next.commit())?;
        Ok(summary)
    }
}

fn finalize_snapshot_copy(copy: &Connection) -> Result<()> {
    snapshot_db(copy.pragma_update(None, "synchronous", "FULL"))?;
    // Read the format from the staged copy itself. The source may migrate
    // between an earlier version read and VACUUM INTO; deriving both labels
    // from this consistent copy keeps the snapshot format aligned with its
    // actual schema and contents.
    let source_format: String = snapshot_db(copy.query_row(
        "SELECT value FROM metadata WHERE key='version'",
        [],
        |row| row.get(0),
    ))?;
    let snapshot_format = if source_format == DB_VERSION {
        SNAPSHOT_VERSION
    } else {
        LEGACY_SNAPSHOT_VERSION
    };
    snapshot_db(copy.execute(
        "INSERT OR REPLACE INTO metadata(key,value) VALUES('snapshot.source_format',?1)",
        [&source_format],
    ))?;
    let changed = snapshot_db(copy.execute(
        "UPDATE metadata SET value=?1 WHERE key='version' AND value=?2",
        [snapshot_format, &source_format],
    ))?;
    if changed != 1 {
        return Err(Code::VersionMismatch);
    }
    snapshot_db(copy.execute("DELETE FROM metadata WHERE key LIKE 'storage.%'", []))?;
    snapshot_db(copy.pragma_update(None, "application_id", 0_i64))?;
    snapshot_db(copy.execute_batch("PRAGMA wal_checkpoint(TRUNCATE)"))?;
    Ok(())
}

fn open_snapshot_reader(path: impl AsRef<Path>) -> Result<Connection> {
    let conn = db(Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_ONLY,
    ))?;
    db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
    Ok(conn)
}

pub(super) fn snapshot_format(conn: &Connection) -> Result<&'static str> {
    let version: Option<String> = db(conn
        .query_row(
            "SELECT value FROM metadata WHERE key='version'",
            [],
            |row| row.get(0),
        )
        .optional())?;
    let source_format: Option<String> = db(conn
        .query_row(
            "SELECT value FROM metadata WHERE key='snapshot.source_format'",
            [],
            |row| row.get(0),
        )
        .optional())?;
    let format = match version.as_deref() {
        Some(SNAPSHOT_VERSION) if source_format.as_deref() == Some(DB_VERSION) => SNAPSHOT_VERSION,
        Some(LEGACY_SNAPSHOT_VERSION)
            if matches!(
                source_format.as_deref(),
                None | Some(super::LEGACY_DB_VERSION) | Some(super::PREVIOUS_DB_VERSION)
            ) =>
        {
            LEGACY_SNAPSHOT_VERSION
        }
        Some(SNAPSHOT_VERSION | LEGACY_SNAPSHOT_VERSION) => return Err(Code::Internal),
        _ => return Err(Code::VersionMismatch),
    };
    // Format labels define whether the journal tables exist, even for callers
    // that only use the snapshot format to select read-only data paths.
    let journal_required = format == SNAPSHOT_VERSION;
    let has_streams = has_table(conn, "event_streams")?;
    let has_events = has_table(conn, "lifecycle_events")?;
    if has_streams != journal_required || has_events != journal_required {
        return Err(Code::Internal);
    }
    Ok(format)
}

fn validate_snapshot(conn: &Connection) -> Result<&'static str> {
    let format = snapshot_format(conn)?;
    validate_snapshot_integrity(conn)?;
    validate_event_journal(conn, format == SNAPSHOT_VERSION)?;
    Ok(format)
}

pub(super) fn validate_snapshot_integrity(conn: &Connection) -> Result<()> {
    let integrity: String = db(conn.query_row("PRAGMA integrity_check(1)", [], |row| row.get(0)))?;
    if integrity != "ok" {
        return Err(Code::Internal);
    }
    Ok(())
}

fn validate_event_journal(conn: &Connection, required: bool) -> Result<()> {
    let streams = has_table(conn, "event_streams")?;
    let events = has_table(conn, "lifecycle_events")?;
    if streams != required || events != required {
        return Err(Code::Internal);
    }
    if !required {
        return Ok(());
    }
    let invalid_stream: bool = db(conn.query_row(
        "SELECT EXISTS(
            SELECT 1 FROM event_streams s
            LEFT JOIN lifecycle_events e
              ON e.domain_id=s.domain_id AND e.source_id=s.source_id
            GROUP BY s.domain_id,s.source_id,s.last_sequence,s.history_complete
            HAVING s.last_sequence <> coalesce(max(e.sequence),0)
                OR (count(e.id)>0 AND (min(e.sequence)<>1 OR count(e.id)<>max(e.sequence)))
                OR (s.history_complete=1 AND count(e.id)=0)
        ) OR EXISTS(
            SELECT 1 FROM lifecycle_events e
            LEFT JOIN event_streams s
              ON s.domain_id=e.domain_id AND s.source_id=e.source_id
            WHERE s.source_id IS NULL
        )",
        [],
        |row| row.get(0),
    ))?;
    if invalid_stream {
        return Err(Code::Internal);
    }
    {
        let mut statement = db(conn.prepare(
            "SELECT id,domain_id,source_id,sequence,event_type,occurred_at,correlation_id,payload_json
             FROM lifecycle_events ORDER BY domain_id,source_id,sequence",
        ))?;
        let rows = db(statement.query_map([], |row| {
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
        }))?;
        for row in rows {
            let (
                id,
                domain_id,
                source_id,
                sequence,
                event_type,
                occurred_at,
                correlation_id,
                payload_json,
            ) = db(row)?;
            if id != super::lifecycle_event_id(&domain_id, &source_id, sequence) {
                return Err(Code::Internal);
            }
            super::validate_lifecycle_event_fields(
                &event_type,
                &occurred_at,
                &correlation_id,
                &payload_json,
            )?;
        }
    }
    let foreign_key_violation: bool = db(conn.query_row(
        "SELECT EXISTS(SELECT 1 FROM pragma_foreign_key_check)",
        [],
        |row| row.get(0),
    ))?;
    if foreign_key_violation {
        return Err(Code::Internal);
    }
    Ok(())
}

fn run_stream_coverage(conn: &Connection) -> Result<bool> {
    if !has_table(conn, "event_streams")? {
        return Ok(true);
    }
    let mut statement = db(conn.prepare("SELECT domain_id,id FROM runs ORDER BY domain_id,id"))?;
    let runs = db(statement.query_map([], |row| {
        Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
    }))?;
    let runs = db(runs.collect::<rusqlite::Result<Vec<_>>>())?;
    let run_count = i64::try_from(runs.len()).map_err(|_| Code::Internal)?;
    let stream_count: i64 =
        db(conn.query_row("SELECT count(*) FROM event_streams", [], |row| row.get(0)))?;
    if run_count != stream_count {
        return Ok(false);
    }
    for (domain_id, run_id) in runs {
        let source_id = super::lifecycle_event_reference("run", &format!("{domain_id}\0{run_id}"));
        let stream_exists: bool = db(conn.query_row(
            "SELECT EXISTS(SELECT 1 FROM event_streams WHERE domain_id=?1 AND source_id=?2)",
            rusqlite::params![domain_id, source_id],
            |row| row.get(0),
        ))?;
        if !stream_exists {
            return Ok(false);
        }
    }
    Ok(true)
}

fn audit_watermark(conn: &Connection) -> Result<i64> {
    db(
        conn.query_row("SELECT coalesce(max(seq),0) FROM audit", [], |row| {
            row.get(0)
        }),
    )
}

pub(super) fn has_table(conn: &Connection, table: &str) -> Result<bool> {
    db(conn.query_row(
        "SELECT EXISTS(SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?1)",
        [table],
        |row| row.get(0),
    ))
}

fn retained_optional_table(
    prior: &Connection,
    next: &Connection,
    table: &str,
    select: &str,
    preserves: impl Fn(&Row<'_>, &Row<'_>) -> rusqlite::Result<bool>,
) -> Result<bool> {
    if !has_table(prior, table)? {
        return Ok(true);
    }
    if !has_table(next, table)? {
        let mut statement = db(prior.prepare(select))?;
        return Ok(db(db(statement.query([]))?.next())?.is_none());
    }
    retained_rows::<String>(prior, next, select, RowCoverage::Subset, preserves)
}

#[derive(Clone, Copy)]
enum RowCoverage {
    Prefix,
    Subset,
}

fn retained_rows<K: FromSql + Ord>(
    prior: &Connection,
    next: &Connection,
    query: &str,
    coverage: RowCoverage,
    preserves: impl Fn(&Row<'_>, &Row<'_>) -> rusqlite::Result<bool>,
) -> Result<bool> {
    let mut prior_statement = db(prior.prepare(query))?;
    let mut next_statement = db(next.prepare(query))?;
    let mut prior_rows = db(prior_statement.query([]))?;
    let mut next_rows = db(next_statement.query([]))?;
    while let Some(before) = db(prior_rows.next())? {
        let key: K = db(before.get(0))?;
        loop {
            let Some(after) = db(next_rows.next())? else {
                return Ok(false);
            };
            match db(after.get::<_, K>(0))?.cmp(&key) {
                Ordering::Less if matches!(coverage, RowCoverage::Subset) => continue,
                Ordering::Equal if db(preserves(before, after))? => break,
                _ => return Ok(false),
            }
        }
    }
    Ok(true)
}

fn same_fields(before: &Row<'_>, after: &Row<'_>, start: usize) -> rusqlite::Result<bool> {
    for index in start..before.as_ref().column_count() {
        if before.get_ref(index)? != after.get_ref(index)? {
            return Ok(false);
        }
    }
    Ok(true)
}

fn same_row(before: &Row<'_>, after: &Row<'_>) -> rusqlite::Result<bool> {
    same_fields(before, after, 1)
}

fn nondecreasing_pair(before: &Row<'_>, after: &Row<'_>) -> rusqlite::Result<bool> {
    Ok(after.get::<_, i64>(1)? >= before.get::<_, i64>(1)?
        && after.get::<_, i64>(2)? >= before.get::<_, i64>(2)?)
}

fn io_code(error: io::Error) -> Code {
    match error.kind() {
        io::ErrorKind::AlreadyExists => Code::Conflict,
        io::ErrorKind::NotFound => Code::NotFound,
        io::ErrorKind::PermissionDenied => Code::PermissionDenied,
        io::ErrorKind::StorageFull => Code::ResourceExhausted,
        io::ErrorKind::Unsupported => Code::Unsupported,
        _ => Code::Unavailable,
    }
}

#[cfg(unix)]
fn sync_snapshot_parent(path: &Path) -> Result<()> {
    let parent = path.parent().ok_or(Code::InvalidArgument)?;
    fs::File::open(parent)
        .and_then(|directory| directory.sync_all())
        .map_err(io_code)
}

#[cfg(not(unix))]
fn sync_snapshot_parent(_path: &Path) -> Result<()> {
    Ok(())
}

fn snapshot_db<T>(value: rusqlite::Result<T>) -> Result<T> {
    use rusqlite::ErrorCode;
    value.map_err(|error| match error {
        rusqlite::Error::SqliteFailure(error, _) => match error.code {
            ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked => Code::Unavailable,
            ErrorCode::DiskFull => Code::ResourceExhausted,
            _ => Code::Internal,
        },
        _ => Code::Internal,
    })
}

#[cfg(test)]
mod tests {
    use super::{DB_VERSION, LEGACY_SNAPSHOT_VERSION, SNAPSHOT_VERSION};
    use paos_types::Code;
    use rusqlite::Connection;
    use std::fs;
    use std::path::PathBuf;
    use std::time::{SystemTime, UNIX_EPOCH};

    struct Scratch(PathBuf);

    impl Scratch {
        fn new() -> Self {
            let nonce = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();
            let path = std::env::temp_dir().join(format!(
                "paos-snapshot-migration-{}-{nonce}",
                std::process::id()
            ));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }

    impl Drop for Scratch {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn snapshot_format_matches_the_source_after_migration_before_vacuum() {
        let scratch = Scratch::new();
        let source = scratch.0.join("source.sqlite");
        let destination = scratch.0.join("snapshot.sqlite");
        drop(crate::Core::initialize_demo(&source).unwrap());

        // Recreate the pilot-2 boundary while retaining realistic pilot data.
        Connection::open(&source)
            .unwrap()
            .execute_batch(
                "PRAGMA foreign_keys=OFF;
                 DROP TABLE lifecycle_events;
                 DROP TABLE event_streams;
                 UPDATE metadata SET value='pilot-2' WHERE key='version';",
            )
            .unwrap();

        // Migrate after the exporter has opened pilot-2 but immediately before
        // VACUUM INTO. A format value read before this callback would mislabel
        // the resulting pilot-3 copy as a pilot-snapshot-1.
        let summary = crate::Core::create_snapshot_with_before_copy(&source, &destination, || {
            drop(crate::Core::open_existing(&source).unwrap())
        })
        .unwrap();
        assert_eq!(summary["format"], SNAPSHOT_VERSION);
        assert_eq!(summary["source_format"], DB_VERSION);
        let migrated_copy = Connection::open(&destination).unwrap();
        let has_event_tables: bool = migrated_copy
            .query_row(
                "SELECT count(*)=2 FROM sqlite_schema
                 WHERE type='table' AND name IN ('event_streams','lifecycle_events')",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert!(has_event_tables);
    }

    #[test]
    fn snapshot_rejects_a_format_label_that_disagrees_with_its_source_version() {
        let scratch = Scratch::new();
        let source = scratch.0.join("source.sqlite");
        let snapshot = scratch.0.join("snapshot.sqlite");
        drop(crate::Core::initialize_demo(&source).unwrap());
        crate::Core::create_snapshot(&source, &snapshot).unwrap();

        // A pilot-3 copy must not be downgraded to format 1, which does not
        // require the lifecycle journal for snapshot validation.
        Connection::open(&snapshot)
            .unwrap()
            .execute(
                "UPDATE metadata SET value=?1 WHERE key='version'",
                [LEGACY_SNAPSHOT_VERSION],
            )
            .unwrap();

        assert_eq!(
            crate::Core::inspect_snapshot(&snapshot),
            Err(Code::Internal)
        );
    }

    #[test]
    fn snapshot_rejects_lifecycle_tables_when_both_labels_claim_legacy_format() {
        let scratch = Scratch::new();
        let source = scratch.0.join("source.sqlite");
        let snapshot = scratch.0.join("snapshot.sqlite");
        drop(crate::Core::initialize_demo(&source).unwrap());
        crate::Core::create_snapshot(&source, &snapshot).unwrap();

        Connection::open(&snapshot)
            .unwrap()
            .execute_batch(
                "UPDATE metadata SET value='pilot-snapshot-1' WHERE key='version';
                 UPDATE metadata SET value='pilot-2' WHERE key='snapshot.source_format';",
            )
            .unwrap();

        assert_eq!(
            crate::Core::inspect_snapshot(&snapshot),
            Err(Code::Internal)
        );
    }

    #[test]
    fn snapshot_rejects_event_id_mismatches() {
        let scratch = Scratch::new();
        let source = scratch.0.join("source.sqlite");
        let snapshot = scratch.0.join("snapshot.sqlite");
        let mut core = crate::Core::initialize_demo(&source).unwrap();
        core.prepare_local_run("run:event-id-check").unwrap();
        drop(core);
        crate::Core::create_snapshot(&source, &snapshot).unwrap();

        let corrupt = Connection::open(&snapshot).unwrap();
        corrupt
            .execute_batch("DROP TRIGGER lifecycle_events_no_update;")
            .unwrap();
        let inconsistent_id = format!("event:{}", "0".repeat(64));
        corrupt
            .execute(
                "UPDATE lifecycle_events SET id=?1 WHERE sequence=1",
                [&inconsistent_id],
            )
            .unwrap();
        drop(corrupt);

        assert_eq!(
            crate::Core::inspect_snapshot(&snapshot),
            Err(Code::Internal)
        );
    }

    #[test]
    fn snapshot_rejects_malformed_lifecycle_event_fields() {
        let scratch = Scratch::new();
        let source = scratch.0.join("source.sqlite");
        let snapshot = scratch.0.join("snapshot.sqlite");
        let mut core = crate::Core::initialize_demo(&source).unwrap();
        core.prepare_local_run("run:event-envelope-check").unwrap();
        drop(core);
        crate::Core::create_snapshot(&source, &snapshot).unwrap();

        let invalid_timestamp = format!("{}Z", "x".repeat(19));
        let oversized_payload = format!(r#"{{"value":"{}"}}"#, "x".repeat(2048));
        assert!(oversized_payload.len() > 2048);
        for (name, sql, value) in [
            (
                "payload",
                "UPDATE lifecycle_events SET payload_json=?1 WHERE sequence=1",
                "[]",
            ),
            (
                "timestamp",
                "UPDATE lifecycle_events SET occurred_at=?1 WHERE sequence=1",
                invalid_timestamp.as_str(),
            ),
            (
                "oversized payload",
                "UPDATE lifecycle_events SET payload_json=?1 WHERE sequence=1",
                oversized_payload.as_str(),
            ),
        ] {
            let candidate = scratch.0.join(format!("{name}.sqlite"));
            std::fs::copy(&snapshot, &candidate).unwrap();
            let corrupt = Connection::open(&candidate).unwrap();
            corrupt
                .execute_batch(
                    "DROP TRIGGER lifecycle_events_no_update;
                     PRAGMA ignore_check_constraints=ON;",
                )
                .unwrap();
            corrupt.execute(sql, [value]).unwrap();
            drop(corrupt);

            assert_eq!(
                crate::Core::inspect_snapshot(&candidate),
                Err(Code::Internal),
                "snapshot inspection must reject invalid {name} fields"
            );
        }
    }

    #[test]
    fn legacy_snapshot_without_source_metadata_remains_readable() {
        let scratch = Scratch::new();
        let source = scratch.0.join("source.sqlite");
        let snapshot = scratch.0.join("snapshot.sqlite");
        drop(crate::Core::initialize_demo(&source).unwrap());
        Connection::open(&source)
            .unwrap()
            .execute_batch(
                "PRAGMA foreign_keys=OFF;
                 DROP TABLE lifecycle_events;
                 DROP TABLE event_streams;
                 UPDATE metadata SET value='pilot-2' WHERE key='version';",
            )
            .unwrap();
        crate::Core::create_snapshot(&source, &snapshot).unwrap();

        Connection::open(&snapshot)
            .unwrap()
            .execute(
                "DELETE FROM metadata WHERE key='snapshot.source_format'",
                [],
            )
            .unwrap();

        let summary = crate::Core::inspect_snapshot(&snapshot).unwrap();
        assert_eq!(summary["format"], LEGACY_SNAPSHOT_VERSION);
        assert_eq!(summary["source_format"], "unknown-legacy-source");
    }
}
