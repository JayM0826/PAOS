//! SQLite-backed local reference slice. No network listener, execution sandbox,
//! crypto identity or real device operations. This is not a security boundary
//! against the OS account that owns the database.
#![forbid(unsafe_code)]

mod history;
mod plans;
mod snapshot;
#[cfg(target_os = "linux")]
mod storage;
#[cfg(not(target_os = "linux"))]
#[path = "storage_stub.rs"]
mod storage;
#[cfg(target_os = "linux")]
pub mod system;

use paos_policy::{authorize, require_new_call};
use paos_types::{
    transition, valid_id, Code, Context, Grant, Reading, Receipt, Request, Result, ACTOR,
    CAPABILITY, DOMAIN, ISSUER, PROVIDER, TASK, VERSION,
};
pub use plans::{
    validate_local_plan, DuePlanCursor, DuePlanPage, LocalPlanStep, LOCAL_PLAN_FORMAT,
};
use rusqlite::{
    params, Connection, DropBehavior, ErrorCode, OpenFlags, OptionalExtension, Transaction,
    TransactionBehavior,
};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::Write;
use std::ops::Deref;
use std::path::Path;
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use time::{format_description::well_known::Rfc3339, OffsetDateTime};

const SCHEMA: &str = include_str!("../../../pilot/schema.sql");
const SEED: &str = include_str!("../../../pilot/seed.sql");
const DB_VERSION: &str = "pilot-3";
const PREVIOUS_DB_VERSION: &str = "pilot-2";
const LEGACY_DB_VERSION: &str = "pilot-1";
const DB_BUSY_TIMEOUT: Duration = Duration::from_secs(5);
const LOCAL_DAEMON_BUSY_TIMEOUT: Duration = Duration::from_secs(3);
const MAX_LIFECYCLE_EVENT_PAYLOAD_BYTES: usize = 2048;

/// Identifier of the only capability instance implemented by the local mock.
pub const DEMO_INSTANCE: &str = "instance:mock-temperature";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LocalTransportRejection {
    Stale,
    Future,
}

impl LocalTransportRejection {
    fn outcome(self) -> &'static str {
        match self {
            Self::Stale => "STALE",
            Self::Future => "FUTURE",
        }
    }
}

#[derive(Clone, Copy)]
struct LocalInvocation<'a> {
    run_id: &'a str,
    instance_id: &'a str,
    idempotency_key: &'a str,
}

pub struct Core {
    conn: Connection,
    storage: storage::Store,
    storage_read_only: bool,
}

fn db<T>(value: rusqlite::Result<T>) -> Result<T> {
    value.map_err(|error| {
        if error.sqlite_error_code() == Some(ErrorCode::DiskFull) {
            storage::note_disk_full();
            Code::ResourceExhausted
        } else {
            Code::Internal
        }
    })
}

// SQLite can report success for a skipped write (e.g. RAISE(IGNORE)).
// Mandatory rows must exist before the transaction may publish success.
fn require_one(result: rusqlite::Result<usize>) -> Result<()> {
    if db(result)? != 1 {
        return Err(Code::Internal);
    }
    Ok(())
}

/// Keeps the SQLite transaction alive long enough to observe and explicitly
/// roll back a still-active transaction after SQLITE_FULL, before the storage
/// admission guard releases the reserve or persists degraded state. A durable
/// write intent is cleared only after SQLite reports the application commit as
/// successful, in a separate FULL-synchronous autocommit update.
struct TrackedTransaction<'conn> {
    inner: Option<Transaction<'conn>>,
    clears_write_intent: bool,
    commit_attempted: bool,
}

impl<'conn> TrackedTransaction<'conn> {
    fn new(inner: Transaction<'conn>) -> Self {
        Self {
            inner: Some(inner),
            clears_write_intent: storage::take_write_intent_for_transaction(),
            commit_attempted: false,
        }
    }

    fn commit(mut self) -> rusqlite::Result<()> {
        self.commit_attempted = true;
        let result = self
            .inner
            .as_ref()
            .expect("transaction is present")
            .execute_batch("COMMIT");
        if let Err(error) = &result {
            if error.sqlite_error_code() == Some(ErrorCode::DiskFull) {
                storage::note_disk_full();
            }
        } else {
            let inner = self.inner.as_mut().expect("transaction is present");
            inner.set_drop_behavior(DropBehavior::Ignore);
            if self.clears_write_intent {
                // The application transaction is known committed. Clear its
                // durable intent in a second autocommit transaction so an
                // ambiguous application COMMIT can never expose a healthy
                // profile to another process.
                let cleared = inner.execute(
                    "UPDATE metadata SET value='clean' WHERE key='storage.write_intent' AND value='active'",
                    [],
                );
                match cleared {
                    Ok(1) => {}
                    Ok(_) => return Err(rusqlite::Error::QueryReturnedNoRows),
                    Err(error) => {
                        if error.sqlite_error_code() == Some(ErrorCode::DiskFull) {
                            storage::note_disk_full();
                        }
                        return Err(error);
                    }
                }
            }
            self.clears_write_intent = false;
            self.inner.take();
        }
        result
    }
}

impl<'conn> Deref for TrackedTransaction<'conn> {
    type Target = Transaction<'conn>;

    fn deref(&self) -> &Self::Target {
        self.inner.as_ref().expect("transaction is present")
    }
}

impl<'conn> Drop for TrackedTransaction<'conn> {
    fn drop(&mut self) {
        let full = storage::disk_full_seen();
        let Some(transaction) = self.inner.as_mut() else {
            return;
        };
        if !transaction.is_autocommit() {
            let _ = transaction.execute_batch("ROLLBACK");
        }
        if transaction.is_autocommit() {
            if full {
                transaction.set_drop_behavior(DropBehavior::Ignore);
            } else if self.clears_write_intent && !self.commit_attempted {
                // A normal early return is known to have rolled back. A
                // failed COMMIT is not: retain the durable active intent and
                // let explicit recovery decide whether the transaction landed.
                storage::restore_write_intent_after_rollback();
            }
        } else {
            storage::note_rollback_uncertain();
        }
    }
}

fn current_time() -> Result<i64> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| Code::Internal)?;
    i64::try_from(elapsed.as_secs()).map_err(|_| Code::Internal)
}

fn check_pilot_version(conn: &Connection, allow_empty: bool, expected: &str) -> Result<bool> {
    let (objects, metadata): (i64, i64) = db(conn.query_row(
        "SELECT count(*), count(CASE WHEN type='table' AND name='metadata' THEN 1 END)
         FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'",
        [],
        |row| Ok((row.get(0)?, row.get(1)?)),
    ))?;
    #[cfg(not(target_os = "linux"))]
    storage::reject_reserve_application(conn)?;
    if objects == 0 && allow_empty {
        return Ok(false);
    }
    if metadata == 0 {
        return Err(Code::VersionMismatch);
    }
    // A copied ext4 database must not silently revert to ordinary writes
    // on a host that cannot enforce its reserve and recovery protocol.
    #[cfg(not(target_os = "linux"))]
    storage::profile_metadata(conn)?;
    let version: Option<String> = db(conn
        .query_row(
            "SELECT value FROM metadata WHERE key='version'",
            [],
            |row| row.get(0),
        )
        .optional())?;
    let upgradeable = expected == DB_VERSION
        && matches!(
            version.as_deref(),
            Some(LEGACY_DB_VERSION) | Some(PREVIOUS_DB_VERSION)
        );
    if version.as_deref() != Some(expected) && !upgradeable {
        return Err(Code::VersionMismatch);
    }
    Ok(true)
}

fn open_pilot_read_only(path: impl AsRef<Path>) -> Result<Connection> {
    let requested_path = path.as_ref();
    let store = storage::Store::open(requested_path)?;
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
    check_pilot_version(&conn, false, DB_VERSION)?;
    Ok(conn)
}

fn enable_wal(conn: &Connection) -> Result<()> {
    // A competing initial opener can make this mode change return SQLITE_BUSY
    // immediately. Use one retry budget even when SQLite skips its busy handler.
    db(conn.busy_timeout(Duration::ZERO))?;
    let deadline = Instant::now() + DB_BUSY_TIMEOUT;
    let mode: String = loop {
        let result = conn.query_row("PRAGMA journal_mode=WAL", [], |row| row.get(0));
        match result {
            Err(rusqlite::Error::SqliteFailure(err, _))
                if err.code == ErrorCode::DatabaseBusy && Instant::now() < deadline =>
            {
                thread::sleep(Duration::from_millis(10));
            }
            result => break db(result)?,
        }
    };
    db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
    // SQLite reports "memory" for the memory-only test database.
    if mode == "wal" || mode == "memory" {
        Ok(())
    } else {
        Err(Code::Unsupported)
    }
}

fn prepare_store(
    conn: &mut Connection,
    allow_empty: bool,
    seed_demo: bool,
) -> Result<TrackedTransaction<'_>> {
    db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
    db(conn.pragma_update(None, "foreign_keys", "ON"))?;
    // Check the format before persisting WAL mode in the file.
    check_pilot_version(conn, allow_empty, DB_VERSION)?;
    enable_wal(conn)?;
    db(conn.pragma_update(None, "synchronous", "FULL"))?;
    let tx = TrackedTransaction::new(db(
        conn.transaction_with_behavior(TransactionBehavior::Immediate)
    )?);
    // Another pilot process could have initialized the database in the meantime.
    let initialized = check_pilot_version(&tx, allow_empty, DB_VERSION)?;
    db(tx.execute_batch(SCHEMA))?;
    if !initialized {
        require_one(tx.execute("INSERT INTO metadata VALUES ('version',?1)", [DB_VERSION]))?;
    }
    if seed_demo {
        db(tx.execute_batch(SEED))?;
    }
    let version: String = db(tx.query_row(
        "SELECT value FROM metadata WHERE key='version'",
        [],
        |row| row.get(0),
    ))?;
    if version == LEGACY_DB_VERSION {
        require_one(tx.execute(
            "UPDATE metadata SET value=?1 WHERE key='version'",
            [PREVIOUS_DB_VERSION],
        ))?;
    }
    let version: String = db(tx.query_row(
        "SELECT value FROM metadata WHERE key='version'",
        [],
        |row| row.get(0),
    ))?;
    if version == PREVIOUS_DB_VERSION {
        // Do not fabricate prior events from the security audit projection.
        // Existing runs begin a new, explicitly incomplete lifecycle stream.
        let has_history: bool = db(tx.query_row(
            "SELECT EXISTS(SELECT 1 FROM event_streams) OR EXISTS(SELECT 1 FROM lifecycle_events)",
            [],
            |row| row.get(0),
        ))?;
        if has_history {
            return Err(Code::Internal);
        }
        let prior_runs = {
            let mut statement = db(tx.prepare("SELECT domain_id,id FROM runs ORDER BY id"))?;
            let rows = db(statement.query_map([], |row| {
                Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
            }))?;
            db(rows.collect::<rusqlite::Result<Vec<_>>>())?
        };
        for (domain_id, run_id) in prior_runs {
            let source_id = lifecycle_event_reference("run", &format!("{domain_id}\0{run_id}"));
            require_one(tx.execute(
                "INSERT INTO event_streams(domain_id,source_id,last_sequence,history_complete)
                 VALUES (?1,?2,0,0)",
                params![domain_id, source_id],
            ))?;
        }
        require_one(tx.execute(
            "UPDATE metadata SET value=?1 WHERE key='version'",
            [DB_VERSION],
        ))?;
    }
    Ok(tx)
}

impl Core {
    /// Open only a user-owned, trusted development database. No secret material.
    pub fn open(path: impl AsRef<Path>) -> Result<Self> {
        Self::open_with_flags(path, OpenFlags::default(), false)
    }

    /// Commit the schema and the local demo fixtures in one transaction.
    pub fn initialize_demo(path: impl AsRef<Path>) -> Result<Self> {
        Self::open_with_flags(path, OpenFlags::default(), true)
    }

    /// Open an existing pilot database without adopting an empty file.
    pub fn open_existing(path: impl AsRef<Path>) -> Result<Self> {
        Self::open_with_flags(
            path,
            OpenFlags::default() - OpenFlags::SQLITE_OPEN_CREATE,
            false,
        )
    }

    fn open_with_flags(path: impl AsRef<Path>, flags: OpenFlags, seed_demo: bool) -> Result<Self> {
        let requested_path = path.as_ref();
        let store = storage::Store::open(requested_path)?;
        #[cfg(target_os = "linux")]
        if store.is_protected() {
            // Open the same canonical database path that Store validated and
            // whose sidecars it locks. Re-resolving a caller path through a
            // replaceable parent symlink could otherwise split the lock from DB.
            let path = store.path().to_path_buf();
            return Self::open_protected(&path, flags, seed_demo, store);
        }
        let allow_empty = flags.contains(OpenFlags::SQLITE_OPEN_CREATE);
        let mut conn = db(Connection::open_with_flags(requested_path, flags))?;
        db(prepare_store(&mut conn, allow_empty, seed_demo)?.commit())?;
        Ok(Self {
            conn,
            storage: store,
            storage_read_only: false,
        })
    }

    #[cfg(target_os = "linux")]
    fn open_protected(
        path: &Path,
        _flags: OpenFlags,
        _seed_demo: bool,
        mut store: storage::Store,
    ) -> Result<Self> {
        store.validate_environment()?;
        let _lock = store.acquire_recovery_lock()?;
        let mut read_conn = db(Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_ONLY,
        ))?;
        db(read_conn.busy_timeout(DB_BUSY_TIMEOUT))?;
        db(read_conn.pragma_update(None, "temp_store", "FILE"))?;
        check_pilot_version(&read_conn, false, DB_VERSION)?;
        let (reserve_bytes, degraded, generation) =
            storage::profile_metadata(&read_conn)?.ok_or(Code::Unavailable)?;
        store.observe_profile_generation(generation);
        if !storage::profile_v2(&read_conn)? {
            // v1 has no durable pre-write intent. Keep it readable for an
            // explicit offline upgrade, but never admit writes through it.
            return Ok(Self {
                conn: read_conn,
                storage: store,
                storage_read_only: true,
            });
        }
        let write_intent_active = storage::write_intent_active(&read_conn)?;
        let mut files_healthy = store.files_healthy(Some(reserve_bytes))?;
        let mut recovery_repaired = false;
        if !degraded
            && !files_healthy
            && matches!(store.storage_marker_safe_to_rewrite(), Ok(true))
            && matches!(store.degraded_marker_safe_to_clear(), Ok(true))
        {
            match store.repair_committed_recovery(&read_conn, reserve_bytes, generation) {
                Ok(true) => {
                    // The DB receipt, profile generation and correctly sized reserve
                    // prove recovery committed before the process stopped in cleanup.
                    // If a follow-up health check fails, keep this open read-only.
                    recovery_repaired = true;
                    files_healthy =
                        matches!(store.files_healthy_on_disk(Some(reserve_bytes)), Ok(true))
                            && (!store.is_process_poisoned()
                                || matches!(
                                    store.committed_recovery_proves_poison_refresh(&read_conn),
                                    Ok(true)
                                ));
                }
                Ok(false) | Err(_) => {
                    // A missing receipt or failed sidecar cleanup is not proof that
                    // recovery is ready for writes. Preserve the failed health state;
                    // the branch below returns a read-only Core for diagnosis.
                }
            }
        }
        if write_intent_active {
            // A durable intent left by a process that did not commit its
            // operation is itself the fail-closed latch. Do not rewrite it or
            // infer readiness from the otherwise healthy reserve/database.
            return Ok(Self {
                conn: read_conn,
                storage: store,
                storage_read_only: true,
            });
        }
        if degraded || !files_healthy {
            // Sidecar metadata is untrusted input. Its presence already
            // closes writer admission; failure to validate/create the latch
            // must not prevent read-only status and recovery diagnosis.
            let _ = store.ensure_degraded_marker();
            if !degraded {
                drop(read_conn);
                if let Ok(writable) =
                    Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)
                {
                    let _ = writable.pragma_update(None, "temp_store", "FILE");
                    let _ = storage::Store::mark_degraded_in_database(&writable, None);
                }
                read_conn = db(Connection::open_with_flags(
                    path,
                    OpenFlags::SQLITE_OPEN_READ_ONLY,
                ))?;
                db(read_conn.busy_timeout(DB_BUSY_TIMEOUT))?;
                db(read_conn.pragma_update(None, "temp_store", "FILE"))?;
            }
            return Ok(Self {
                conn: read_conn,
                storage: store,
                storage_read_only: true,
            });
        }
        drop(read_conn);
        // Startup's idempotent schema preparation can still write. Fence it
        // with the same durable intent as an ordinary admitted mutation.
        store.arm_write_intent()?;
        let mut conn = db(Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_WRITE,
        ))?;
        db(conn.pragma_update(None, "temp_store", "FILE"))?;
        db(prepare_store(&mut conn, false, false)?.commit())?;
        // Keep the normal clean-start layout after the FULL-synced startup
        // intent transaction; QEMU and ext4 probes begin from a checkpointed
        // database, and a busy reader may safely leave the WAL in place.
        db(conn.execute_batch("PRAGMA wal_checkpoint(TRUNCATE)"))?;
        let Some((configured, false, _)) = storage::profile_metadata(&conn)? else {
            return Err(Code::VersionMismatch);
        };
        if configured != reserve_bytes || !store.files_healthy_on_disk(Some(configured))? {
            return Err(Code::ResourceExhausted);
        }
        if recovery_repaired
            && store.is_process_poisoned()
            && !store.accept_committed_recovery(&conn)?
        {
            return Err(Code::ResourceExhausted);
        }
        Ok(Self {
            conn,
            storage: store,
            storage_read_only: false,
        })
    }

    fn write_admission(&self) -> Result<storage::Admission> {
        if self.storage_read_only {
            return Err(Code::ResourceExhausted);
        }
        let profile = storage::profile_metadata(&self.conn)?;
        if self.storage.is_protected() {
            let Some((bytes, _, _)) = profile else {
                return Err(Code::ResourceExhausted);
            };
            // The cached connection may report an old degraded value while
            // recovery is committing. Let acquire re-read the current profile
            // under the sidecar lock before it creates any degraded marker.
            return self.storage.acquire(Some(bytes));
        }
        if profile.is_some() {
            return Err(Code::ResourceExhausted);
        }
        self.storage.acquire(None)
    }

    fn verify_write_profile(storage: &storage::Store, tx: &Transaction<'_>) -> Result<()> {
        let profile = storage::profile_metadata(tx)?;
        if storage.is_protected() {
            match profile {
                Some((_, false, _)) => Ok(()),
                _ => Err(Code::ResourceExhausted),
            }
        } else if profile.is_some() {
            // A Core opened before reserve activation must not write through
            // its stale unprotected connection after the activation commits.
            Err(Code::ResourceExhausted)
        } else {
            Ok(())
        }
    }

    /// Storage-lock acquisition retries nonblocking for at most one second,
    /// leaving room inside the mock client's five-second response deadline.
    pub fn open_for_local_daemon(path: impl AsRef<Path>) -> Result<Self> {
        let core = Self::open_existing(path)?;
        db(core.conn.busy_timeout(LOCAL_DAEMON_BUSY_TIMEOUT))?;
        Ok(core)
    }

    /// Opt an initialized Linux pilot database into the explicit ext4 reserve profile.
    pub fn enable_ext4_reserve(path: impl AsRef<Path>, reserve_bytes: u64) -> Result<Value> {
        let path = path.as_ref();
        let (store, _admission) = storage::Store::begin_enable(path, reserve_bytes)?;
        let mut conn = db(Connection::open_with_flags(
            store.path(),
            OpenFlags::SQLITE_OPEN_READ_WRITE,
        ))?;
        db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
        db(conn.pragma_update(None, "temp_store", "FILE"))?;
        db(prepare_store(&mut conn, false, false)?.commit())?;
        let tx = TrackedTransaction::new(db(
            conn.transaction_with_behavior(TransactionBehavior::Immediate)
        )?);
        for (key, value) in [
            ("storage.mode", "ext4-reserve-v2".to_owned()),
            ("storage.reserve_bytes", reserve_bytes.to_string()),
            ("storage.degraded", "0".to_owned()),
            ("storage.generation", "0".to_owned()),
            ("storage.write_intent", "clean".to_owned()),
        ] {
            require_one(tx.execute(
                "INSERT INTO metadata(key,value) VALUES (?1,?2)
                 ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                params![key, value],
            ))?;
        }
        audit(
            &tx,
            current_time()?,
            ACTOR,
            DOMAIN,
            "storage:enable",
            "storage.reserve.enable",
            "ALLOW",
        )?;
        // Commit the protected-profile identity with the profile metadata so
        // an interruption after this transaction cannot leave a ready/recoverable
        // pilot database that is misclassified as an unprotected legacy file.
        storage::set_application_id(&tx)?;
        db(tx.commit())?;
        #[cfg(all(test, target_os = "linux"))]
        storage::crash_at("after-storage-profile-commit");
        db(conn.execute_batch("PRAGMA wal_checkpoint(TRUNCATE)"))?;
        drop(conn);
        store.finish_enable(reserve_bytes)?;
        Ok(json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "storage": "ext4-reserve-v2",
            "status": "ready",
            "reserve_bytes": reserve_bytes,
            "minimum_reserve_bytes": storage::MIN_RESERVE_BYTES,
            "recovery_headroom_bytes": storage::RECOVERY_HEADROOM_BYTES,
        }))
    }

    /// Inspect the storage-reserve state without enabling or mutating it.
    pub fn storage_status(path: impl AsRef<Path>) -> Result<Value> {
        let store = storage::Store::open(path.as_ref())?;
        let conn = open_pilot_read_only(path)?;
        storage::storage_status(&conn, &store)
    }

    /// Upgrade a healthy ext4-reserve-v1 database to the durable-intent
    /// profile. Stop every older writer before invoking this operation.
    pub fn upgrade_ext4_storage(path: impl AsRef<Path>) -> Result<Value> {
        let store = storage::Store::open(path.as_ref())?;
        if !store.is_protected() {
            return Err(Code::Unsupported);
        }
        store.upgrade_profile_v1()?;
        Self::storage_status(path)
    }

    /// Restore a degraded ext4 reserve using an idempotent operator recovery ID.
    pub fn recover_ext4_storage(
        path: impl AsRef<Path>,
        recovery_id: &str,
        reserve_bytes: u64,
    ) -> Result<Value> {
        let store = storage::Store::open(path.as_ref())?;
        if !store.is_protected() {
            return Err(Code::Unsupported);
        }
        let _lock = store.acquire_recovery_lock()?;
        let recovery_pending = store.prepare_recovery_files(recovery_id, reserve_bytes)?;
        #[cfg(all(test, target_os = "linux"))]
        storage::measure_ext4_phase(store.path(), "recovery-file-preflight-complete");
        #[cfg(all(test, target_os = "linux"))]
        storage::crash_at("after-recovery-file-preflight");
        let mut conn = db(Connection::open_with_flags(
            store.path(),
            OpenFlags::SQLITE_OPEN_READ_WRITE,
        ))?;
        db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
        if store.available_bytes()? < storage::RECOVERY_HEADROOM_BYTES {
            return Err(Code::ResourceExhausted);
        }
        db(conn.pragma_update(None, "temp_store", "FILE"))?;
        check_pilot_version(&conn, false, DB_VERSION)?;
        if storage::profile_metadata(&conn)?.is_none() {
            return Err(Code::VersionMismatch);
        }
        let write_intent_active = storage::write_intent_active(&conn)?;
        #[cfg(all(test, target_os = "linux"))]
        storage::measure_ext4_phase(store.path(), "recovery-sqlite-opened");
        store.recover(
            &mut conn,
            recovery_id,
            reserve_bytes,
            recovery_pending || write_intent_active,
        )
    }

    /// Record a validated, authenticated local transport rejection without
    /// fabricating an invocation ID or persisting request-body data.
    pub fn record_local_transport_rejection(
        &mut self,
        message_id: &str,
        rejection: LocalTransportRejection,
    ) -> Result<()> {
        if !valid_transport_message_id(message_id) {
            return Err(Code::InvalidArgument);
        }
        let _admission = self.write_admission()?;
        let timestamp = current_time().map_err(|_| Code::Unavailable)?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Self::verify_write_profile(&self.storage, &tx)?;
        audit(
            &tx,
            timestamp,
            ACTOR,
            DOMAIN,
            message_id,
            "transport.request.reject",
            rejection.outcome(),
        )?;
        db(tx.commit())
    }

    pub fn bootstrap_demo(&mut self) -> Result<()> {
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Self::verify_write_profile(&self.storage, &tx)?;
        // INSERT OR IGNORE never reactivates revoked fixtures on restart.
        db(tx.execute_batch(SEED))?;
        db(tx.commit())
    }

    /// The explicit local CLI operation represents a trusted operator in the mock.
    /// It is not proof of human approval, a signed grant, or a production API.
    pub fn issue_demo_grant(&mut self, id: &str, now: i64, ttl: i64, max: i64) -> Result<()> {
        if !valid_id(id) || now < 0 || !(1..=3600).contains(&ttl) || !(1..=100).contains(&max) {
            return Err(Code::InvalidArgument);
        }
        let expires = now.checked_add(ttl).ok_or(Code::InvalidArgument)?;
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Self::verify_write_profile(&self.storage, &tx)?;
        let context = match load_context(&tx, now) {
            Ok(context) => context,
            Err(Code::PermissionDenied) => {
                return deny_admin(tx, now, id, "grant.issue", Code::PermissionDenied);
            }
            Err(code) => return Err(code),
        };
        if !context.all_active
            || context.issuer_id != ISSUER
            || context.provider_id != PROVIDER
            || context.capability_version != VERSION
        {
            return deny_admin(tx, now, id, "grant.issue", Code::PermissionDenied);
        }
        let changed = db(tx.execute(
            "INSERT OR IGNORE INTO grants (id,domain_id,issuer_id,subject_id,audience_id,capability_id,\
             capability_version,task_id,epoch,term,not_before,expires_at,max_calls) \
             VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11,?12,?13)",
            params![id, DOMAIN, ISSUER, ACTOR, PROVIDER, CAPABILITY, VERSION, TASK,
                context.epoch, context.term, now, expires, max],
        ))?;
        if changed != 1 {
            return deny_admin(tx, now, id, "grant.issue", Code::Conflict);
        }
        audit(&tx, now, ISSUER, DOMAIN, id, "grant.issue", "ALLOW")?;
        db(tx.commit())
    }

    pub fn revoke_demo_grant(&mut self, id: &str, now: i64) -> Result<()> {
        if !valid_id(id) || now < 0 {
            return Err(Code::InvalidArgument);
        }
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Self::verify_write_profile(&self.storage, &tx)?;
        if let Err(code) = require_demo_operator(&tx) {
            if code == Code::PermissionDenied {
                return deny_admin(tx, now, id, "grant.revoke", code);
            }
            return Err(code);
        }
        let changed = db(tx.execute(
            "UPDATE grants SET revoked=1
             WHERE id=?1 AND domain_id=?2 AND issuer_id=?3 AND revoked=0",
            params![id, DOMAIN, ISSUER],
        ))?;
        if changed == 1 {
            audit(&tx, now, ISSUER, DOMAIN, id, "grant.revoke", "ALLOW")?;
        } else {
            let already_revoked = db(tx.query_row(
                "SELECT EXISTS(SELECT 1 FROM grants
                  WHERE id=?1 AND domain_id=?2 AND issuer_id=?3 AND revoked=1)",
                params![id, DOMAIN, ISSUER],
                |row| row.get::<_, bool>(0),
            ))?;
            if !already_revoked {
                return deny_admin(tx, now, id, "grant.revoke", Code::NotFound);
            }
        }
        db(tx.commit())
    }

    /// Provision one queued mock run through the trusted operator path.
    pub fn prepare_local_run(&mut self, run_id: &str) -> Result<()> {
        if !valid_pilot_run_id(run_id) {
            return Err(Code::InvalidArgument);
        }
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Self::verify_write_profile(&self.storage, &tx)?;
        let context = load_context(&tx, 0)?;
        if !context.all_active
            || context.issuer_id != ISSUER
            || context.provider_id != PROVIDER
            || context.capability_version != VERSION
        {
            return Err(Code::PermissionDenied);
        }
        let changed = db(tx.execute(
            "INSERT OR IGNORE INTO runs (id,task_id,domain_id,status) VALUES (?1,?2,?3,'queued')",
            params![run_id, TASK, DOMAIN],
        ))?;
        if changed != 1 {
            return Err(Code::Conflict);
        }
        append_lifecycle_event(
            &tx,
            run_id,
            "run.created",
            current_time()?,
            run_id,
            json!({"status":"queued"}),
        )?;
        db(tx.commit())
    }

    /// Cancel an undispatched mock run through the trusted operator path.
    pub fn cancel_local_run(&mut self, run_id: &str, now: i64) -> Result<()> {
        if !valid_pilot_run_id(run_id) || now < 0 {
            return Err(Code::InvalidArgument);
        }
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Self::verify_write_profile(&self.storage, &tx)?;
        require_demo_operator(&tx)?;
        let (status, has_invocation): (String, bool) = db(tx
            .query_row(
                "SELECT r.status, EXISTS(SELECT 1 FROM invocations i WHERE i.run_id=r.id)
                 FROM runs r WHERE r.id=?1 AND r.domain_id=?2 AND r.task_id=?3",
                params![run_id, DOMAIN, TASK],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional())?
        .ok_or(Code::NotFound)?;
        match (status.as_str(), has_invocation) {
            ("queued", false) => {
                history::require_committed_run(&tx, run_id)?;
                advance_run(&tx, run_id, "queued", "canceled", now, run_id)?;
                audit(&tx, now, ISSUER, DOMAIN, run_id, "run.cancel", "ALLOW")?;
            }
            ("canceled", false) => history::require_committed_run(&tx, run_id)?,
            _ => return Err(Code::Conflict),
        }
        db(tx.commit())
    }

    /// Fixed local simulation only. Sample time after acquiring the writer lock,
    /// including on replay. Never expose the demo actor over IPC/RPC.
    pub fn invoke_demo_now(&mut self, req: &Request) -> Result<Receipt> {
        self.invoke_demo_with_clock(req, current_time)
    }

    /// Inject a timestamp for deterministic simulations only. Live CLI calls
    /// must use invoke_demo_now so lock contention cannot extend a grant.
    pub fn invoke_demo(&mut self, req: &Request, now: i64) -> Result<Receipt> {
        if now < 0 {
            return Err(Code::InvalidArgument);
        }
        self.invoke_demo_with_clock(req, || Ok(now))
    }

    fn invoke_demo_with_clock(
        &mut self,
        req: &Request,
        clock: impl FnOnce() -> Result<i64>,
    ) -> Result<Receipt> {
        self.invoke(req, None, None, clock)
    }

    /// Execute a named plan step only while the bound plan remains active.
    pub fn invoke_local_plan_step_now(
        &mut self,
        id: &str,
        index: usize,
        req: &Request,
    ) -> Result<Receipt> {
        if !valid_id(id) {
            return Err(Code::InvalidArgument);
        }
        self.invoke(req, None, Some((id, index)), current_time)
    }

    /// Invoke the fixed mock from an authenticated local transport adapter.
    ///
    /// The adapter supplies the verified domain and actor in the request.
    /// Core independently checks current grant scope and persisted run state.
    pub fn invoke_local(
        &mut self,
        req: &Request,
        run_id: &str,
        instance_id: &str,
        idempotency_key: &str,
        now: i64,
    ) -> Result<Receipt> {
        if now < 0 {
            return Err(Code::InvalidArgument);
        }
        self.invoke_local_with_clock(req, run_id, instance_id, idempotency_key, || Ok(now))
    }

    /// Use the daemon's wall clock after acquiring the SQLite writer.
    ///
    /// An invocation waiting for another writer must not use a time sampled
    /// before the wait to accept a grant that has since expired.
    pub fn invoke_local_now(
        &mut self,
        req: &Request,
        run_id: &str,
        instance_id: &str,
        idempotency_key: &str,
    ) -> Result<Receipt> {
        self.invoke_local_with_clock(req, run_id, instance_id, idempotency_key, current_time)
    }

    fn invoke_local_with_clock(
        &mut self,
        req: &Request,
        run_id: &str,
        instance_id: &str,
        idempotency_key: &str,
        clock: impl FnOnce() -> Result<i64>,
    ) -> Result<Receipt> {
        if ![run_id, instance_id, idempotency_key]
            .into_iter()
            .all(valid_id)
        {
            return Err(Code::InvalidArgument);
        }
        self.invoke(
            req,
            Some(LocalInvocation {
                run_id,
                instance_id,
                idempotency_key,
            }),
            None,
            clock,
        )
    }

    fn invoke(
        &mut self,
        req: &Request,
        local: Option<LocalInvocation<'_>>,
        plan: Option<(&str, usize)>,
        clock: impl FnOnce() -> Result<i64>,
    ) -> Result<Receipt> {
        // Validate first: arbitrary request strings never become stored audit IDs.
        req.validate()?;
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(
            self.conn
                .transaction_with_behavior(TransactionBehavior::Immediate)
                .map_err(|error| {
                    if error.sqlite_error_code() == Some(ErrorCode::DiskFull) {
                        storage::note_disk_full();
                        Code::ResourceExhausted
                    } else if local.is_some()
                        && error.sqlite_error_code() == Some(ErrorCode::DatabaseBusy)
                    {
                        Code::Unavailable
                    } else {
                        Code::Internal
                    }
                })?,
        );
        Self::verify_write_profile(&self.storage, &tx)?;
        let now = clock()?;
        let prefix = match plan {
            Some((id, index)) => plans::verified_plan_prefix(&tx, id, index, req, now)?,
            None => Vec::new(),
        };
        let ctx = load_context(&tx, now)?;
        // CLI replay and direct Core calls must agree even when an earlier
        // grant is revoked between steps. Never charge prior steps again.
        for step in &prefix {
            let prior = Request::demo(&step.invocation_id, &step.grant_id);
            let Some(grant) = load_grant(&tx, &prior.grant_id)? else {
                return deny(tx, now, req, Code::PermissionDenied);
            };
            if let Err(code) = authorize(&prior, &ctx, &grant) {
                return deny(tx, now, req, code);
            }
        }
        let grant = load_grant(&tx, &req.grant_id)?;
        let outcome = grant
            .as_ref()
            .ok_or(Code::PermissionDenied)
            .and_then(|g| authorize(req, &ctx, g));
        if let Err(code) = outcome {
            return deny(tx, now, req, code);
        }
        let grant = grant.ok_or(Code::Internal)?;
        // Check prior results only after reauthorizing every bound step. An
        // invalid prior receipt must not permit another invocation or charge.
        plans::check_bound_steps(&tx, &prefix)?;

        // The mock supports one validated argument object. Its canonical UTF-8
        // encoding is fixed, so equivalent request JSON maps to the same digest.
        let arguments_digest = local.map(|_| demo_arguments_digest());

        let mut local_run_status = None;
        let mut local_replay = false;
        if let Some((local, arguments_digest)) = local.zip(arguments_digest.as_deref()) {
            if ctx.provider_id != PROVIDER {
                return deny(tx, now, req, Code::PermissionDenied);
            }
            let Some(status) = db(tx
                .query_row(
                    "SELECT status FROM runs WHERE id=?1 AND domain_id=?2 AND task_id=?3",
                    params![local.run_id, ctx.domain_id, ctx.task_id],
                    |row| row.get::<_, String>(0),
                )
                .optional())?
            else {
                return deny(tx, now, req, Code::PermissionDenied);
            };
            local_run_status = Some(status);
            let binding = db(tx
                .query_row(
                    "SELECT invocation_id,instance_id,arguments_digest FROM local_invocation_bindings
                     WHERE domain_id=?1 AND actor_id=?2 AND idempotency_key=?3",
                    params![ctx.domain_id, ctx.authenticated_actor, local.idempotency_key],
                    |row| Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?, row.get::<_, String>(2)?)),
                )
                .optional())?;
            if let Some((invocation_id, instance_id, digest)) = binding {
                if invocation_id != req.id
                    || instance_id != local.instance_id
                    || digest != arguments_digest
                {
                    return deny(tx, now, req, Code::Conflict);
                }
                local_replay = true;
            }
            if local.instance_id != DEMO_INSTANCE {
                return deny(tx, now, req, Code::PermissionDenied);
            }
        }

        // Authenticate + recheck current grant before reading the previous receipt.
        let existing = db(tx.query_row(
            "SELECT domain_id,actor_id,grant_id,capability_id,capability_version,task_id,unit,run_id,status,result_json \
             FROM invocations WHERE id=?1",
            [&req.id],
            |r| Ok((r.get::<_, String>(0)?,r.get::<_, String>(1)?,r.get::<_, String>(2)?,
                r.get::<_, String>(3)?,r.get::<_, String>(4)?,r.get::<_, String>(5)?,
                r.get::<_, String>(6)?,r.get::<_, String>(7)?,r.get::<_, String>(8)?,r.get::<_, Option<String>>(9)?)),
        ).optional())?;
        if let Some((domain, actor, grant_id, cap, version, task, unit, run_id, status, value)) =
            existing
        {
            let route_matches = if let Some(local) = local {
                local_replay
                    && run_id == local.run_id
                    && local_run_status.as_deref() == Some("succeeded")
            } else {
                !db(tx.query_row(
                    "SELECT EXISTS (SELECT 1 FROM local_invocation_bindings WHERE invocation_id=?1)",
                    [&req.id],
                    |row| row.get::<_, bool>(0),
                ))?
            };
            if !route_matches
                || domain != req.domain_id
                || actor != req.actor_id
                || grant_id != req.grant_id
                || cap != req.capability_id
                || version != req.capability_version
                || task != req.task_id
                || unit != req.unit
                || status != "succeeded"
            {
                return deny(tx, now, req, Code::Conflict);
            }
            history::require_committed_run(&tx, &run_id)?;
            let result = decode_demo_reading(value.as_deref().ok_or(Code::Internal)?)?;
            audit(
                &tx,
                now,
                ACTOR,
                DOMAIN,
                &req.id,
                "invocation.replay",
                "ALLOW",
            )?;
            db(tx.commit())?;
            return Ok(Receipt {
                invocation_id: req.id.clone(),
                run_id,
                result,
                replayed: true,
            });
        }
        if local.is_some() && (local_replay || local_run_status.as_deref() != Some("queued")) {
            return deny(tx, now, req, Code::Conflict);
        }
        if let Err(code) = require_new_call(&grant) {
            return deny(tx, now, req, code);
        }
        // Fixed built-in capability only. No untrusted program or external effect.
        if req.capability_id != CAPABILITY || req.capability_version != VERSION {
            return deny(tx, now, req, Code::Unsupported);
        }
        // Reserve the derived ID before charging. A prepared local run may
        // already own it. Only the ID collision is an audited conflict.
        let run_id = if let Some(local) = local {
            history::require_committed_run(&tx, local.run_id)?;
            local.run_id.to_owned()
        } else {
            let run_id = format!("run:{}", req.id);
            let inserted = db(tx.execute(
                "INSERT INTO runs VALUES (?1,?2,?3,'queued') ON CONFLICT(id) DO NOTHING",
                params![run_id, req.task_id, req.domain_id],
            ))?;
            if inserted == 0 {
                return deny(tx, now, req, Code::Conflict);
            }
            append_lifecycle_event(
                &tx,
                &run_id,
                "run.created",
                now,
                &req.id,
                json!({"status":"queued"}),
            )?;
            run_id
        };
        let changed = db(tx.execute(
            "UPDATE grants SET calls=calls+1 WHERE id=?1 AND calls<max_calls AND revoked=0",
            [&req.grant_id],
        ))?;
        if changed != 1 {
            return Err(Code::Internal);
        }
        advance_run(&tx, &run_id, "queued", "running", now, &req.id)?;
        require_one(tx.execute(
            "INSERT INTO invocations VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,'pending',NULL)",
            params![
                req.id,
                req.domain_id,
                run_id,
                req.task_id,
                req.actor_id,
                req.grant_id,
                req.capability_id,
                req.capability_version,
                req.unit
            ],
        ))?;
        append_lifecycle_event(
            &tx,
            &run_id,
            "invocation.created",
            now,
            &req.id,
            json!({"invocation_id":req.id,"status":"pending"}),
        )?;
        if let Some((local, arguments_digest)) = local.zip(arguments_digest.as_deref()) {
            require_one(tx.execute(
                "INSERT INTO local_invocation_bindings
                 (domain_id,actor_id,idempotency_key,invocation_id,instance_id,arguments_digest)
                 VALUES (?1,?2,?3,?4,?5,?6)",
                params![
                    ctx.domain_id,
                    ctx.authenticated_actor,
                    local.idempotency_key,
                    req.id,
                    local.instance_id,
                    arguments_digest
                ],
            ))?;
        }
        advance_invocation(&tx, &run_id, &req.id, "pending", "authorized", None, now)?;
        audit(
            &tx,
            now,
            ACTOR,
            DOMAIN,
            &req.id,
            "invocation.authorize",
            "ALLOW",
        )?;
        advance_invocation(
            &tx,
            &run_id,
            &req.id,
            "authorized",
            "dispatching",
            None,
            now,
        )?;
        // A deterministic pure mock result; no GPIO, network, real order or script.
        let result = demo_reading();
        let payload = serde_json::to_string(&result).map_err(|_| Code::Internal)?;
        advance_invocation(
            &tx,
            &run_id,
            &req.id,
            "dispatching",
            "succeeded",
            Some(&payload),
            now,
        )?;
        advance_run(&tx, &run_id, "running", "succeeded", now, &req.id)?;
        let completion_audit = audit(
            &tx,
            now,
            ACTOR,
            DOMAIN,
            &req.id,
            "invocation.complete",
            "SIMULATED",
        );
        completion_audit.inspect_err(|_code| {
            // Observe SQLite's state while the transaction object is still
            // alive. Its Drop rolls back an active transaction, which would
            // otherwise hide whether SQLITE_FULL already rolled it back.
            #[cfg(test)]
            if *_code == Code::ResourceExhausted {
                capacity_tests::record_sqlite_full_autocommit(tx.is_autocommit());
            }
        })?;
        db(tx.commit())?;
        #[cfg(all(test, target_os = "linux"))]
        capacity_tests::after_invocation_commit_before_receipt(self.storage.path());
        Ok(Receipt {
            invocation_id: req.id.clone(),
            run_id,
            result,
            replayed: false,
        })
    }

    /// Inspect the enabled fixture capability in the local demo domain.
    pub fn discover(path: impl AsRef<Path>) -> Result<Value> {
        let conn = open_pilot_read_only(path)?;
        let capability = db(conn.query_row(
            "SELECT c.domain_id,c.id,c.provider_id,c.version
             FROM capabilities c
             JOIN domains d ON d.id=c.domain_id AND d.active=1
             JOIN principals p ON p.id=c.provider_id AND p.active=1
             JOIN memberships m ON m.domain_id=c.domain_id AND m.principal_id=c.provider_id AND m.active=1
             WHERE d.id=?1 AND c.id=?2 AND c.version=?3 AND c.provider_id=?4 AND c.enabled=1",
            params![DOMAIN, CAPABILITY, VERSION, PROVIDER],
            |row| {
                Ok(json!({
                    "domain_id": row.get::<_, String>(0)?,
                    "capability_id": row.get::<_, String>(1)?,
                    "provider_id": row.get::<_, String>(2)?,
                    "version": row.get::<_, String>(3)?,
                }))
            },
        ).optional())?;
        Ok(json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "capabilities": capability.as_slice(),
        }))
    }

    /// Page through the fixed demo domain's audit log as the trusted local operator.
    pub fn read_audit_page(path: impl AsRef<Path>, after_seq: i64, limit: u16) -> Result<Value> {
        if after_seq < 0 || !(1..=100).contains(&limit) {
            return Err(Code::InvalidArgument);
        }
        let conn = open_pilot_read_only(path)?;
        let mut statement = db(conn.prepare(
            "SELECT seq,timestamp,actor_id,domain_id,request_id,action,outcome
             FROM audit WHERE seq>?1 AND domain_id=?2 ORDER BY seq LIMIT ?3",
        ))?;
        let rows = db(statement.query_map(params![after_seq, DOMAIN, limit], audit_event))?;
        let events = db(rows.collect::<rusqlite::Result<Vec<_>>>())?;
        Ok(json!({"mode": "LOCAL_SIMULATION_ONLY", "events": events}))
    }

    /// Stream a complete, consistent local audit snapshot as a JSON export.
    pub fn write_audit_export<W: Write>(path: impl AsRef<Path>, mut output: W) -> Result<()> {
        let mut conn = history::history_reader(path)?;
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let source = history::audit_export_source(&tx)?;
        write!(
            output,
            "{{\"format\":\"paos-local-audit-export-1\",\"mode\":\"LOCAL_SIMULATION_ONLY\",\"source\":\"{source}\",\"events\":["
        )
        .map_err(|_| Code::Unavailable)?;

        let mut statement = db(tx.prepare(
            "SELECT seq,timestamp,actor_id,domain_id,request_id,action,outcome
             FROM audit WHERE domain_id=?1 ORDER BY seq",
        ))?;
        let mut rows = db(statement.query([DOMAIN]))?;
        let mut count = 0_u64;
        while let Some(row) = db(rows.next())? {
            if count > 0 {
                output.write_all(b",").map_err(|_| Code::Unavailable)?;
            }
            let event = db(audit_event(row))?;
            serde_json::to_writer(&mut output, &event).map_err(|_| Code::Unavailable)?;
            count += 1;
        }
        drop(rows);
        drop(statement);
        db(tx.commit())?;
        writeln!(output, "],\"event_count\":{count}}}").map_err(|_| Code::Unavailable)?;
        output.flush().map_err(|_| Code::Unavailable)
    }

    /// Read one snapshot from an existing pilot database as the local operator.
    pub fn read_status(path: impl AsRef<Path>) -> Result<Value> {
        let store = storage::Store::open(path.as_ref())?;
        let conn = open_pilot_read_only(path)?;
        let mut status = summarize_status(&conn)?;
        attach_storage_status(&mut status, &conn, &store)?;
        Ok(status)
    }

    /// List committed runs of the fixed demo task in run ID order.
    pub fn read_runs(path: impl AsRef<Path>, after: Option<&str>, limit: u16) -> Result<Value> {
        if !(1..=100).contains(&limit) || after.is_some_and(|id| !valid_pilot_run_id(id)) {
            return Err(Code::InvalidArgument);
        }
        let conn = open_pilot_read_only(path)?;
        let mut statement = db(conn.prepare(
            "SELECT id,status FROM runs
             WHERE domain_id=?1 AND task_id=?2 AND id>?3 ORDER BY id LIMIT ?4",
        ))?;
        let rows = db(statement.query_map(
            params![DOMAIN, TASK, after.unwrap_or(""), i64::from(limit) + 1],
            |row| Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?)),
        ))?;
        let mut rows = db(rows.collect::<rusqlite::Result<Vec<_>>>())?;
        let limit = usize::from(limit);
        let next_cursor = (rows.len() > limit).then(|| rows[limit - 1].0.clone());
        rows.truncate(limit);
        let runs: Vec<_> = rows
            .into_iter()
            .map(|(id, status)| json!({ "run_id": id, "run_status": status }))
            .collect();
        Ok(json!({
            "mode": "LOCAL_SIMULATION_ONLY",
            "runs": runs,
            "next_cursor": next_cursor,
        }))
    }

    /// Inspect one committed run in the trusted operator's demo task.
    pub fn read_run_status(path: impl AsRef<Path>, run_id: &str) -> Result<Value> {
        if !valid_pilot_run_id(run_id) {
            return Err(Code::InvalidArgument);
        }
        let conn = open_pilot_read_only(path)?;
        db(conn
            .query_row(
                "SELECT r.id,r.status,i.id,i.status
                 FROM runs r
                 LEFT JOIN invocations i ON i.run_id=r.id AND i.domain_id=r.domain_id
                     AND i.task_id=r.task_id AND i.actor_id=?4
                 WHERE r.id=?1 AND r.domain_id=?2 AND r.task_id=?3",
                params![run_id, DOMAIN, TASK, ACTOR],
                |row| {
                    Ok(json!({
                        "mode": "LOCAL_SIMULATION_ONLY",
                        "run_id": row.get::<_, String>(0)?,
                        "run_status": row.get::<_, String>(1)?,
                        "invocation_id": row.get::<_, Option<String>>(2)?,
                        "invocation_status": row.get::<_, Option<String>>(3)?,
                    }))
                },
            )
            .optional())?
        .ok_or(Code::NotFound)
    }

    /// Local operator inspection of the currently open pilot database.
    pub fn status(&self) -> Result<Value> {
        let mut status = summarize_status(&self.conn)?;
        let store = storage::Store::open(self.storage.path())?;
        attach_storage_status(&mut status, &self.conn, &store)?;
        Ok(status)
    }
}

// pilot-1 through pilot-3 only produce a single deterministic simulated
// reading. A provider with variable results needs a separate contract.
fn demo_reading() -> Reading {
    Reading {
        temperature: 25.3,
        unit: "celsius".into(),
        simulated: true,
    }
}

fn demo_arguments_digest() -> String {
    format!("sha256:{:x}", Sha256::digest(br#"{"unit":"celsius"}"#))
}

fn decode_demo_reading(raw: &str) -> Result<Reading> {
    if raw.len() > 256 {
        return Err(Code::Internal);
    }
    let value: Reading = serde_json::from_str(raw).map_err(|_| Code::Internal)?;
    if value != demo_reading() {
        return Err(Code::Internal);
    }
    Ok(value)
}

fn valid_pilot_run_id(run_id: &str) -> bool {
    // The direct CLI prefixes the original, validated request ID.
    valid_id(run_id) || run_id.strip_prefix("run:").is_some_and(valid_id)
}

fn valid_transport_message_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 128
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b":._-".contains(&b))
}

fn audit_event(row: &rusqlite::Row<'_>) -> rusqlite::Result<Value> {
    Ok(json!({
        "seq": row.get::<_, i64>(0)?,
        "timestamp": row.get::<_, i64>(1)?,
        "actor_id": row.get::<_, String>(2)?,
        "domain_id": row.get::<_, String>(3)?,
        "request_id": row.get::<_, String>(4)?,
        "action": row.get::<_, String>(5)?,
        "outcome": row.get::<_, String>(6)?,
    }))
}

fn require_demo_operator(tx: &Transaction<'_>) -> Result<()> {
    let issuer_active: i64 = db(tx.query_row(
        "SELECT count(*) FROM domains d JOIN memberships m ON m.domain_id=d.id \
         JOIN principals p ON p.id=m.principal_id \
         WHERE d.id=?1 AND d.active=1 AND d.issuer_id=?2 \
         AND m.principal_id=?2 AND m.active=1 AND p.active=1",
        params![DOMAIN, ISSUER],
        |r| r.get(0),
    ))?;
    if issuer_active == 1 {
        Ok(())
    } else {
        Err(Code::PermissionDenied)
    }
}

fn summarize_status(conn: &Connection) -> Result<Value> {
    // A writer may commit between the individual queries. Keep them in one
    // deferred transaction so all counters represent a single read snapshot.
    let tx = db(Transaction::new_unchecked(
        conn,
        TransactionBehavior::Deferred,
    ))?;
    let status = status_counts(&tx)?;
    db(tx.commit())?;
    Ok(status)
}

fn attach_storage_status(
    status: &mut Value,
    conn: &Connection,
    store: &storage::Store,
) -> Result<()> {
    let storage_status = storage::storage_status(conn, store)?;
    if storage_status["mode"] != "disabled" {
        status["storage"] = storage_status;
    }
    Ok(())
}

fn status_counts(conn: &Connection) -> Result<Value> {
    let count = |query: &str| db(conn.query_row(query, [], |row| row.get::<_, i64>(0)));
    Ok(json!({
        "mode": "LOCAL_SIMULATION_ONLY",
        "grants": count("SELECT count(*) FROM grants")?,
        "revoked_grants": count("SELECT count(*) FROM grants WHERE revoked=1")?,
        "consumed_calls": count("SELECT coalesce(sum(calls),0) FROM grants")?,
        "runs": count("SELECT count(*) FROM runs")?,
        "completed_invocations": count("SELECT count(*) FROM invocations WHERE status='succeeded'")?,
        "audit_records": count("SELECT count(*) FROM audit")?,
    }))
}

fn load_context(tx: &Transaction<'_>, now: i64) -> Result<Context> {
    db(tx
        .query_row(
            "SELECT d.issuer_id,d.epoch,d.term,c.provider_id,c.version,\
         (d.active=1 AND c.enabled=1 AND t.owner_id=d.issuer_id AND \
         (SELECT count(*) FROM memberships m JOIN principals p ON p.id=m.principal_id \
          WHERE m.domain_id=d.id AND m.active=1 AND p.active=1 \
          AND m.principal_id IN (?4,d.issuer_id,c.provider_id))=3) \
         FROM domains d JOIN capabilities c ON c.domain_id=d.id \
         JOIN tasks t ON t.domain_id=d.id WHERE d.id=?1 AND c.id=?2 AND t.id=?3",
            params![DOMAIN, CAPABILITY, TASK, ACTOR],
            |r| {
                Ok(Context {
                    authenticated_actor: ACTOR.into(),
                    domain_id: DOMAIN.into(),
                    issuer_id: r.get(0)?,
                    epoch: r.get(1)?,
                    term: r.get(2)?,
                    provider_id: r.get(3)?,
                    capability_version: r.get(4)?,
                    capability_id: CAPABILITY.into(),
                    task_id: TASK.into(),
                    now,
                    all_active: r.get(5)?,
                })
            },
        )
        .optional())?
    .ok_or(Code::PermissionDenied)
}

fn load_grant(tx: &Transaction<'_>, id: &str) -> Result<Option<Grant>> {
    db(tx.query_row(
        "SELECT id,domain_id,issuer_id,subject_id,audience_id,capability_id,capability_version,task_id,\
         epoch,term,not_before,expires_at,max_calls,calls,revoked FROM grants WHERE id=?1 AND domain_id=?2",
        params![id,DOMAIN],
        |r| Ok(Grant {id:r.get(0)?,domain_id:r.get(1)?,issuer_id:r.get(2)?,subject_id:r.get(3)?,
            audience_id:r.get(4)?,capability_id:r.get(5)?,capability_version:r.get(6)?,task_id:r.get(7)?,
            epoch:r.get(8)?,term:r.get(9)?,not_before:r.get(10)?,expires_at:r.get(11)?,
            max_calls:r.get(12)?,calls:r.get(13)?,revoked:r.get(14)?}),
    ).optional())
}

fn lifecycle_event_reference(kind: &str, value: &str) -> String {
    format!("{kind}:{:x}", Sha256::digest(value.as_bytes()))
}

fn lifecycle_event_id(domain_id: &str, source_id: &str, sequence: i64) -> String {
    let mut digest = Sha256::new();
    digest.update(b"PAOS-local-lifecycle-event-v1\0");
    for value in [domain_id.as_bytes(), source_id.as_bytes()] {
        digest.update((value.len() as u64).to_be_bytes());
        digest.update(value);
    }
    digest.update(sequence.to_be_bytes());
    format!("event:{:x}", digest.finalize())
}

fn lifecycle_correlation_reference(value: &str) -> String {
    let canonical = value.split_once(':').is_some_and(|(kind, id)| {
        !kind.is_empty()
            && !id.is_empty()
            && kind.bytes().enumerate().all(|(index, byte)| {
                if index == 0 {
                    byte.is_ascii_lowercase()
                } else {
                    byte.is_ascii_lowercase() || byte.is_ascii_digit() || b"_-".contains(&byte)
                }
            })
            && id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
    });
    if canonical {
        value.to_owned()
    } else {
        lifecycle_event_reference("correlation", value)
    }
}

fn validate_lifecycle_event_fields(
    event_type: &str,
    occurred_at: &str,
    correlation_id: &str,
    payload_json: &str,
) -> Result<Value> {
    if payload_json.len() > MAX_LIFECYCLE_EVENT_PAYLOAD_BYTES {
        return Err(Code::Internal);
    }
    let valid_correlation = correlation_id
        .split_once(':')
        .is_some_and(|(kind, reference)| {
            let mut bytes = kind.bytes();
            bytes.next().is_some_and(|byte| byte.is_ascii_lowercase())
                && bytes.all(|byte| {
                    byte.is_ascii_lowercase() || byte.is_ascii_digit() || b"_-".contains(&byte)
                })
                && !reference.is_empty()
                && reference
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
        });
    if !matches!(
        event_type,
        "run.created" | "run.state_changed" | "invocation.created" | "invocation.state_changed"
    ) || !valid_correlation
        || !(3..=128).contains(&correlation_id.len())
        || !occurred_at.ends_with('Z')
        || OffsetDateTime::parse(occurred_at, &Rfc3339).is_err()
    {
        return Err(Code::Internal);
    }
    let payload: Value = serde_json::from_str(payload_json).map_err(|_| Code::Internal)?;
    if !payload.is_object() {
        return Err(Code::Internal);
    }
    Ok(payload)
}

fn append_lifecycle_event(
    tx: &Transaction<'_>,
    run_id: &str,
    event_type: &str,
    occurred_at: i64,
    correlation_id: &str,
    payload: Value,
) -> Result<i64> {
    if !valid_pilot_run_id(run_id)
        || !valid_id(correlation_id)
        || occurred_at < 0
        || !matches!(
            event_type,
            "run.created" | "run.state_changed" | "invocation.created" | "invocation.state_changed"
        )
        || !payload.is_object()
    {
        return Err(Code::InvalidArgument);
    }
    let payload_json = serde_json::to_string(&payload).map_err(|_| Code::Internal)?;
    if payload_json.len() > MAX_LIFECYCLE_EVENT_PAYLOAD_BYTES {
        return Err(Code::ResourceExhausted);
    }
    let source_id = lifecycle_event_reference("run", &format!("{DOMAIN}\0{run_id}"));
    let correlation_id = lifecycle_correlation_reference(correlation_id);
    let previous = if event_type == "run.created" {
        // The primary key excludes an existing head. Also reject orphaned
        // events, even if none of them would collide with sequence one.
        require_one(tx.execute(
            "INSERT INTO event_streams(domain_id,source_id,last_sequence,history_complete)
             SELECT ?1,?2,0,1 WHERE NOT EXISTS(
                 SELECT 1 FROM lifecycle_events WHERE domain_id=?1 AND source_id=?2
             )",
            params![DOMAIN, source_id],
        ))?;
        0
    } else {
        history::checked_stream_head(tx, &source_id)?.0
    };
    let sequence = previous.checked_add(1).ok_or(Code::ResourceExhausted)?;
    let changed = db(tx.execute(
        "UPDATE event_streams SET last_sequence=?1
         WHERE domain_id=?2 AND source_id=?3 AND last_sequence=?4",
        params![sequence, DOMAIN, source_id, previous],
    ))?;
    if changed != 1 {
        return Err(Code::Conflict);
    }
    let event_id = lifecycle_event_id(DOMAIN, &source_id, sequence);
    let occurred_at: Option<String> = db(tx.query_row(
        "SELECT strftime('%Y-%m-%dT%H:%M:%SZ',?1,'unixepoch')",
        [occurred_at],
        |row| row.get(0),
    ))?;
    let occurred_at = occurred_at.ok_or(Code::InvalidArgument)?;
    require_one(tx.execute(
        "INSERT INTO lifecycle_events
         (id,domain_id,source_id,sequence,event_type,occurred_at,correlation_id,payload_json)
         VALUES (?1,?2,?3,?4,?5,?6,?7,?8)",
        params![
            event_id,
            DOMAIN,
            source_id,
            sequence,
            event_type,
            occurred_at,
            correlation_id,
            payload_json
        ],
    ))?;
    Ok(sequence)
}

fn audit(
    tx: &Transaction<'_>,
    now: i64,
    actor: &str,
    domain: &str,
    request: &str,
    action: &str,
    outcome: &str,
) -> Result<()> {
    require_one(tx.execute(
        "INSERT INTO audit(timestamp,actor_id,domain_id,request_id,action,outcome)
         VALUES (?1,?2,?3,?4,?5,?6)",
        params![now, actor, domain, request, action, outcome],
    ))
}

fn deny(tx: TrackedTransaction<'_>, now: i64, req: &Request, code: Code) -> Result<Receipt> {
    // Log authenticated local actor, not the claimed actor or another domain.
    audit(
        &tx,
        now,
        ACTOR,
        DOMAIN,
        &req.id,
        "invocation.deny",
        code.as_str(),
    )?;
    db(tx.commit())?;
    Err(code)
}

fn deny_admin<T>(
    tx: TrackedTransaction<'_>,
    now: i64,
    request_id: &str,
    action: &str,
    code: Code,
) -> Result<T> {
    audit(&tx, now, ISSUER, DOMAIN, request_id, action, code.as_str())?;
    db(tx.commit())?;
    Err(code)
}

fn advance_run(
    tx: &Transaction<'_>,
    id: &str,
    from: &str,
    to: &str,
    occurred_at: i64,
    correlation_id: &str,
) -> Result<()> {
    transition("run", from, to)?;
    let n = db(tx.execute(
        "UPDATE runs SET status=?1 WHERE id=?2 AND status=?3",
        params![to, id, from],
    ))?;
    if n == 1 {
        append_lifecycle_event(
            tx,
            id,
            "run.state_changed",
            occurred_at,
            correlation_id,
            json!({"from":from,"to":to}),
        )?;
        Ok(())
    } else {
        Err(Code::Conflict)
    }
}

fn advance_invocation(
    tx: &Transaction<'_>,
    run_id: &str,
    id: &str,
    from: &str,
    to: &str,
    result: Option<&str>,
    occurred_at: i64,
) -> Result<()> {
    transition("invocation", from, to)?;
    let n = db(tx.execute(
        "UPDATE invocations SET status=?1,result_json=?2 WHERE id=?3 AND status=?4",
        params![to, result, id, from],
    ))?;
    if n == 1 {
        append_lifecycle_event(
            tx,
            run_id,
            "invocation.state_changed",
            occurred_at,
            id,
            json!({"invocation_id":id,"from":from,"to":to}),
        )?;
        Ok(())
    } else {
        Err(Code::Conflict)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn demo_clock_checks_first_call_and_replay_under_writer_lock() {
        let uri = "file:paos-demo-clock?mode=memory&cache=shared";
        let mut core = Core::open(uri).unwrap();
        core.bootstrap_demo().unwrap();
        core.issue_demo_grant("grant:clock", 100, 30, 2).unwrap();
        let replay = Request::demo("req:replay", "grant:clock");
        core.invoke_demo(&replay, 101).unwrap();
        let probe = Connection::open(uri).unwrap();
        probe.busy_timeout(Duration::ZERO).unwrap();
        for request in [replay, Request::demo("req:first", "grant:clock")] {
            let result = core.invoke_demo_with_clock(&request, || {
                assert!(matches!(
                    probe.execute_batch("BEGIN IMMEDIATE"),
                    Err(rusqlite::Error::SqliteFailure(err, _))
                        if matches!(err.code, ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked)
                ));
                Ok(130)
            });
            assert_eq!(result, Err(Code::Expired));
        }
        let status = core.status().unwrap();
        assert_eq!(status["consumed_calls"], 1);
        assert_eq!(status["runs"], 1);
        let denied: i64 = probe
            .query_row(
                "SELECT COUNT(DISTINCT request_id) FROM audit WHERE timestamp=130
             AND action='invocation.deny' AND outcome='EXPIRED'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(denied, 2);
    }

    #[test]
    fn demo_cannot_take_over_a_prepared_or_canceled_run() {
        let mut core = Core::open(":memory:").unwrap();
        core.bootstrap_demo().unwrap();
        core.issue_demo_grant("grant:demo", 100, 30, 1).unwrap();
        core.prepare_local_run("run:demo").unwrap();
        let request = Request::demo("demo", "grant:demo");
        for expected in ["queued", "canceled"] {
            if expected == "canceled" {
                core.cancel_local_run("run:demo", 102).unwrap();
            }
            let journal = core.read_run_events("run:demo", 0, 100).unwrap();
            assert_eq!(core.invoke_demo(&request, 103), Err(Code::Conflict));
            assert_eq!(core.read_run_events("run:demo", 0, 100).unwrap(), journal);
            let state: String = core
                .conn
                .query_row("SELECT status FROM runs WHERE id='run:demo'", [], |row| {
                    row.get(0)
                })
                .unwrap();
            assert_eq!(state, expected);
        }
        let status = core.status().unwrap();
        assert_eq!(status["consumed_calls"], 0);
        assert_eq!(status["completed_invocations"], 0);
        let denied: i64 = core
            .conn
            .query_row(
                "SELECT COUNT(*) FROM audit WHERE request_id='demo'
             AND action='invocation.deny' AND outcome='CONFLICT'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(denied, 2);
    }

    #[test]
    fn local_clock_samples_only_after_writer_is_acquired() {
        let uri = "file:paos-clock-order?mode=memory&cache=shared";
        let mut core = Core::open(uri).unwrap();
        core.bootstrap_demo().unwrap();
        core.issue_demo_grant("grant:clock", 100, 30, 1).unwrap();
        core.prepare_local_run("run:clock").unwrap();

        let probe = Connection::open(uri).unwrap();
        probe.busy_timeout(Duration::ZERO).unwrap();
        let request = Request::demo("req:clock", "grant:clock");
        let outcome =
            core.invoke_local_with_clock(&request, "run:clock", DEMO_INSTANCE, "key:clock", || {
                assert!(matches!(
                    probe.execute_batch("BEGIN IMMEDIATE"),
                    Err(rusqlite::Error::SqliteFailure(err, _))
                        if matches!(err.code, ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked)
                ));
                Ok(130)
            });
        assert_eq!(outcome, Err(Code::Expired));
        assert_eq!(core.status().unwrap()["consumed_calls"], 0);
    }
}

#[cfg(test)]
mod capacity_tests;
#[cfg(test)]
mod migration_tests;
