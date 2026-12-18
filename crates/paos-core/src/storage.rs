//! Linux ext4 reserve profile. All paths are local to the pilot database.
#![cfg(target_os = "linux")]

use super::{require_one, TrackedTransaction};

use nix::errno::Errno;
use nix::fcntl::{fallocate, FallocateFlags, Flock, FlockArg, OFlag};
use nix::sys::statfs::statfs;
use nix::sys::statvfs::statvfs;
use nix::unistd::geteuid;
use paos_types::{Code, Result, ACTOR, DOMAIN};
use rusqlite::{params, Connection, OptionalExtension, TransactionBehavior};
use serde_json::{json, Value};
use std::cell::Cell;
use std::collections::HashMap;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt, PermissionsExt};
#[cfg(test)]
use std::os::unix::net::UnixStream;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicI64, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const STORAGE_LOCK_WAIT: Duration = Duration::from_secs(1);
const STORAGE_LOCK_POLL: Duration = Duration::from_millis(10);

pub const MIN_RESERVE_BYTES: u64 = 64 * 1024;
pub const RECOVERY_HEADROOM_BYTES: u64 = 1024 * 1024;
const APPLICATION_ID: u32 = 0x5041_4f52; // "PAOR"
const MARKER_HEADER: &str = "PAOS-EXT4-RESERVE-V1";
const EXT4_SUPER_MAGIC: u64 = 0xef53;
const PROFILE_V1: &str = "ext4-reserve-v1";
const PROFILE_V2: &str = "ext4-reserve-v2";
const WRITE_INTENT_CLEAN: &str = "clean";
const WRITE_INTENT_ACTIVE: &str = "active";
#[cfg(test)]
pub(crate) const TEST_RECOVERY_PRESSURE_FILE: &str = ".paos-test-recovery-commit-pressure";

thread_local! {
    static DISK_FULL_SEEN: Cell<bool> = const { Cell::new(false) };
    static TRANSACTION_ROLLBACK_UNCERTAIN: Cell<bool> = const { Cell::new(false) };
    static WRITE_INTENT_ARMED: Cell<bool> = const { Cell::new(false) };
}

/// The next application transaction belongs to an admitted protected write and
/// must clear its durable intent in the same SQLite commit.
pub(crate) fn take_write_intent_for_transaction() -> bool {
    WRITE_INTENT_ARMED.with(Cell::take)
}

/// Allow the admission guard to durably clear intent after a confirmed
/// application-transaction rollback.
pub(crate) fn restore_write_intent_after_rollback() {
    WRITE_INTENT_ARMED.with(|armed| armed.set(true));
}

#[derive(Debug)]
struct ProcessPoison {
    poisoned: AtomicBool,
    generation: AtomicI64,
}

impl ProcessPoison {
    fn new() -> Self {
        Self {
            poisoned: AtomicBool::new(false),
            generation: AtomicI64::new(-1),
        }
    }
}

type ProcessPoisonRegistry = Mutex<HashMap<PathBuf, Arc<ProcessPoison>>>;

fn process_poison_registry() -> &'static ProcessPoisonRegistry {
    static REGISTRY: OnceLock<ProcessPoisonRegistry> = OnceLock::new();
    REGISTRY.get_or_init(|| Mutex::new(HashMap::new()))
}

fn process_poison_for(path: &Path) -> Arc<ProcessPoison> {
    let mut registry = process_poison_registry()
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    Arc::clone(
        registry
            .entry(path.to_path_buf())
            .or_insert_with(|| Arc::new(ProcessPoison::new())),
    )
}

#[cfg(test)]
fn clear_process_poison(path: &Path) {
    process_poison_registry()
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .remove(path);
}

fn finish_process_recovery(path: &Path, previous: &Arc<ProcessPoison>) {
    let mut registry = process_poison_registry()
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let is_active_latch = registry
        .get(path)
        .is_some_and(|current| Arc::ptr_eq(current, previous));
    if is_active_latch && previous.poisoned.load(Ordering::Acquire) {
        registry.insert(path.to_path_buf(), Arc::new(ProcessPoison::new()));
    }
}

fn refreshed_process_poison(path: &Path, previous: &Arc<ProcessPoison>) -> Arc<ProcessPoison> {
    let mut registry = process_poison_registry()
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    if let Some(current) = registry.get(path) {
        if !Arc::ptr_eq(current, previous) {
            return Arc::clone(current);
        }
    }
    let refreshed = Arc::new(ProcessPoison::new());
    registry.insert(path.to_path_buf(), Arc::clone(&refreshed));
    refreshed
}

#[cfg(test)]
mod process_poison_tests {
    use super::{
        clear_process_poison, finish_process_recovery, process_poison_for, refreshed_process_poison,
    };
    use std::sync::atomic::Ordering;
    use std::sync::Arc;

    #[test]
    fn concurrent_recovery_refreshes_share_the_active_latch() {
        let database_name = format!("paos-process-poison-{}.db", std::process::id());
        let path = std::env::temp_dir().join(database_name);
        let previous = process_poison_for(&path);
        previous.poisoned.store(true, Ordering::Release);

        let first = refreshed_process_poison(&path, &previous);
        let second = refreshed_process_poison(&path, &previous);
        assert!(Arc::ptr_eq(&first, &second));

        first.poisoned.store(true, Ordering::Release);
        assert!(process_poison_for(&path).poisoned.load(Ordering::Acquire));
        clear_process_poison(&path);
    }

    #[test]
    fn healthy_replay_preserves_the_active_latch_and_stale_recovery_cannot_replace_it() {
        let database_name = format!("paos-process-recovery-{}.db", std::process::id());
        let path = std::env::temp_dir().join(database_name);
        let first = process_poison_for(&path);

        finish_process_recovery(&path, &first);
        assert!(Arc::ptr_eq(&first, &process_poison_for(&path)));

        first.poisoned.store(true, Ordering::Release);
        finish_process_recovery(&path, &first);
        let current = process_poison_for(&path);
        assert!(!Arc::ptr_eq(&first, &current));
        assert!(!current.poisoned.load(Ordering::Acquire));

        finish_process_recovery(&path, &first);
        assert!(Arc::ptr_eq(&current, &process_poison_for(&path)));
        clear_process_poison(&path);
    }
}

#[cfg(test)]
pub(crate) fn measure_ext4_phase(path: &Path, phase: &str) {
    if std::env::var("PAOS_EXT4_MEASURE").ok().as_deref() != Some("1") {
        return;
    }

    let parent = path.parent().expect("database path has a parent");
    let stat = statvfs(parent).expect("could not sample ext4 fixture space");
    let available_bytes = (stat.blocks_available() as u64)
        .checked_mul(stat.fragment_size() as u64)
        .expect("ext4 available-space sample overflowed");
    let files = [
        ("database", path.to_path_buf()),
        ("wal", suffix(path, "-wal")),
        ("shm", suffix(path, "-shm")),
        ("rollback_journal", suffix(path, "-journal")),
        ("storage_marker", suffix(path, ".paos-storage")),
        ("storage_marker_tmp", suffix(path, ".paos-storage.tmp")),
        ("degraded_marker", suffix(path, ".paos-degraded")),
        ("reserve", suffix(path, ".paos-reserve")),
        ("reserve_tmp", suffix(path, ".paos-reserve.tmp")),
        (
            "test_recovery_pressure",
            parent.join(TEST_RECOVERY_PRESSURE_FILE),
        ),
    ]
    .into_iter()
    .map(|(name, file)| {
        let allocated_bytes = fs::symlink_metadata(file)
            .ok()
            .map(|metadata| metadata.blocks().saturating_mul(512));
        (name.to_owned(), json!(allocated_bytes))
    })
    .collect::<serde_json::Map<_, _>>();
    println!(
        "PAOS_EXT4_MEASURE {}",
        json!({
            "phase": phase,
            "available_bytes": available_bytes,
            "allocated_bytes": files,
        })
    );
    let _ = std::io::stdout().flush();
    trace_ext4_phase(phase);
}

#[cfg(test)]
fn trace_ext4_phase(phase: &str) {
    let Some(socket_path) = std::env::var_os("PAOS_EXT4_TRACE_MARKER_SOCKET") else {
        return;
    };
    let thread_path =
        std::fs::read_link("/proc/thread-self").expect("could not identify the ext4 test thread");
    let thread_id = thread_path
        .file_name()
        .and_then(|value| value.to_str())
        .and_then(|value| value.parse::<u32>().ok())
        .expect("invalid ext4 test thread ID");
    let mut marker = UnixStream::connect(socket_path)
        .expect("could not connect to the ext4 trace marker supervisor");
    marker
        .set_read_timeout(Some(Duration::from_secs(5)))
        .expect("could not set the ext4 trace marker response timeout");
    marker
        .write_all(
            format!(
                "PAOS_EXT4_PHASE pid={} tid={thread_id} phase={phase}",
                std::process::id()
            )
            .as_bytes(),
        )
        .expect("could not submit the ext4 trace phase marker");
    marker
        .shutdown(std::net::Shutdown::Write)
        .expect("could not finish the ext4 trace phase marker");
    let mut acknowledged = [0u8; 1];
    marker
        .read_exact(&mut acknowledged)
        .expect("ext4 trace marker supervisor did not acknowledge the phase");
    assert_eq!(acknowledged, [0x06], "ext4 trace marker was rejected");
}

#[cfg(test)]
fn fill_disposable_ext4_until_full_before_recovery_commit(path: &Path) {
    const ENABLE_ENV: &str = "PAOS_EXT4_FORCE_FULL_BEFORE_RECOVERY_COMMIT";
    const ROOT_ENV: &str = "PAOS_EXT4_ENOSPC_ROOT";
    const MAX_PRESSURE_BYTES: u64 = 256 * 1024 * 1024;
    static WRITE_CHUNK: [u8; 64 * 1024] = [0; 64 * 1024];

    if std::env::var_os(ENABLE_ENV).as_deref() != Some(std::ffi::OsStr::new("1")) {
        return;
    }

    let parent = path.parent().expect("database path has a parent");
    let fixture_root = std::env::var_os(ROOT_ENV).expect("missing ext4 fixture root");
    assert_eq!(
        fs::canonicalize(parent).expect("could not canonicalize database parent"),
        fs::canonicalize(fixture_root).expect("could not canonicalize ext4 fixture root"),
        "test-only full-disk injection must stay inside the verified ext4 fixture"
    );
    assert_eq!(
        path.file_name().and_then(|name| name.to_str()),
        Some("pilot.db"),
        "test-only full-disk injection must target the disposable pilot database"
    );

    let pressure_path = parent.join(TEST_RECOVERY_PRESSURE_FILE);
    assert!(
        !pressure_path.exists(),
        "refusing to overwrite an existing recovery-pressure fixture file"
    );
    let mut pressure = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&pressure_path)
        .expect("could not create the recovery-pressure fixture file");
    pressure
        .write_all(&WRITE_CHUNK)
        .expect("could not allocate the initial recovery-pressure block");
    pressure
        .sync_all()
        .expect("could not sync the initial recovery-pressure block");
    File::open(parent)
        .expect("could not open the ext4 fixture directory")
        .sync_all()
        .expect("could not sync the recovery-pressure directory entry");

    let mut bytes_written = WRITE_CHUNK.len() as u64;
    loop {
        assert!(
            bytes_written.saturating_add(WRITE_CHUNK.len() as u64) <= MAX_PRESSURE_BYTES,
            "ext4 fixture did not reach ENOSPC within the bounded pressure-file limit"
        );
        match pressure.write_all(&WRITE_CHUNK) {
            Ok(()) => bytes_written += WRITE_CHUNK.len() as u64,
            Err(error) if error.kind() == std::io::ErrorKind::StorageFull => break,
            Err(error) => panic!("writing recovery-pressure fixture failed: {error}"),
        }
        match pressure.sync_data() {
            Ok(()) => {}
            Err(error) if error.kind() == std::io::ErrorKind::StorageFull => break,
            Err(error) => panic!("syncing recovery-pressure fixture failed: {error}"),
        }
    }
    if let Err(error) = pressure.sync_all() {
        assert_eq!(
            error.kind(),
            std::io::ErrorKind::StorageFull,
            "unexpected recovery-pressure sync failure: {error}"
        );
    }
    println!("PAOS_EXT4_RECOVERY_PRESSURE_ENOSPC bytes_written={bytes_written}");
}

pub fn note_disk_full() {
    DISK_FULL_SEEN.with(|seen| seen.set(true));
}

pub fn disk_full_seen() -> bool {
    DISK_FULL_SEEN.with(Cell::get)
}

pub fn note_rollback_uncertain() {
    TRANSACTION_ROLLBACK_UNCERTAIN.with(|seen| seen.set(true));
}

#[derive(Clone, Debug)]
pub struct Store {
    path: PathBuf,
    protected: bool,
    marker_bytes: Option<u64>,
    process_poison: Arc<ProcessPoison>,
    profile_generation: Option<i64>,
}

pub struct Admission {
    store: Option<Store>,
    lock: Option<Flock<File>>,
}

impl Drop for Admission {
    fn drop(&mut self) {
        let no_application_transaction = WRITE_INTENT_ARMED.with(Cell::take);
        let full = DISK_FULL_SEEN.with(|seen| seen.replace(false));
        let rollback_uncertain = TRANSACTION_ROLLBACK_UNCERTAIN.with(|seen| seen.replace(false));
        if full {
            if let Some(store) = &self.store {
                if rollback_uncertain {
                    store.degrade_after_ambiguous_full();
                } else {
                    store.degrade_after_full();
                }
            }
        } else if no_application_transaction && !std::thread::panicking() {
            // A caller can fail after admission but before opening its write
            // transaction (for example, if the system clock is unavailable).
            // Clear that intent under the still-held flock. If this cleanup
            // fails, leave the durable intent active and require recovery.
            if let Some(store) = &self.store {
                let _ = store.clear_write_intent();
            }
        }
        drop(self.lock.take());
    }
}

impl Store {
    pub fn open(path: impl AsRef<Path>) -> Result<Self> {
        if path.as_ref() == Path::new(":memory:") {
            return Ok(Self {
                path: PathBuf::from(":memory:"),
                protected: false,
                marker_bytes: None,
                process_poison: Arc::new(ProcessPoison::new()),
                profile_generation: None,
            });
        }
        let path = normalized_database_path(path.as_ref())?;
        let marker_bytes = read_marker(&suffix(&path, ".paos-storage"))
            .ok()
            .flatten()
            .map(|(bytes, _)| bytes);
        let mut sidecars = false;
        for suffix_text in [
            ".paos-storage",
            ".paos-reserve",
            ".paos-lock",
            ".paos-degraded",
        ] {
            if path_exists(&suffix(&path, suffix_text))? {
                sidecars = true;
                break;
            }
        }
        let application_id = match read_application_id(&path) {
            Ok(application_id) => application_id,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => None,
            Err(error) => return Err(io_code(error)),
        };
        let protected = application_id
            .is_some_and(|application_id| application_id == APPLICATION_ID)
            || sidecars;
        let store = Self {
            process_poison: process_poison_for(&path),
            path,
            protected,
            marker_bytes,
            profile_generation: None,
        };
        if protected {
            store.validate_environment()?;
        }
        Ok(store)
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    pub fn is_protected(&self) -> bool {
        self.protected
    }

    pub fn observe_profile_generation(&mut self, generation: i64) {
        self.profile_generation = Some(generation);
    }

    pub fn is_process_poisoned(&self) -> bool {
        self.process_poison.poisoned.load(Ordering::Acquire)
    }

    pub fn committed_recovery_proves_poison_refresh(&self, conn: &Connection) -> Result<bool> {
        let Some((reserve_bytes, degraded, generation)) = profile_metadata(conn)? else {
            return Ok(false);
        };
        let poisoned_at = self.process_poison.generation.load(Ordering::Acquire);
        if !self.is_process_poisoned()
            || poisoned_at < 0
            || generation <= poisoned_at
            || degraded
            || !self.reserve_complete(reserve_bytes)?
            || path_exists(&suffix(&self.path, ".paos-degraded"))?
        {
            return Ok(false);
        }
        Self::valid_recovery_receipt(conn, generation, reserve_bytes)
    }

    /// A receipt-backed recovery may clear poison for new Stores only after
    /// the caller finishes all fallible work under its existing admission.
    pub fn accept_committed_recovery(&mut self, conn: &Connection) -> Result<bool> {
        if !self.committed_recovery_proves_poison_refresh(conn)? {
            return Ok(false);
        }
        self.profile_generation = profile_metadata(conn)?.map(|(_, _, generation)| generation);
        self.process_poison = refreshed_process_poison(&self.path, &self.process_poison);
        Ok(!self.is_process_poisoned())
    }

    pub fn validate_environment(&self) -> Result<()> {
        if !self.protected {
            return Ok(());
        }
        let parent = self.path.parent().ok_or(Code::InvalidArgument)?;
        validate_private_directory(parent)?;
        ensure_ext4(parent)?;
        validate_database_file(&self.path, true)?;
        let configured = std::env::var_os("SQLITE_TMPDIR").ok_or(Code::Unsupported)?;
        let configured = PathBuf::from(configured);
        if !configured.is_absolute() || fs::canonicalize(&configured).map_err(io_code)? != parent {
            return Err(Code::Unsupported);
        }
        validate_private_directory(&configured)?;
        ensure_ext4(&configured)?;
        if device(&configured)? != device(parent)? {
            return Err(Code::Unsupported);
        }
        Ok(())
    }

    pub fn acquire(&self, _expected_bytes: Option<u64>) -> Result<Admission> {
        if !self.protected {
            DISK_FULL_SEEN.with(|seen| seen.set(false));
            TRANSACTION_ROLLBACK_UNCERTAIN.with(|seen| seen.set(false));
            WRITE_INTENT_ARMED.with(|armed| armed.set(false));
            return Ok(Admission {
                store: None,
                lock: None,
            });
        }
        if self.process_poison.poisoned.load(Ordering::Acquire) {
            return Err(Code::ResourceExhausted);
        }
        self.validate_environment()?;
        let lock = lock_exclusive(&suffix(&self.path, ".paos-lock"), STORAGE_LOCK_WAIT)?;
        DISK_FULL_SEEN.with(|seen| seen.set(false));
        TRANSACTION_ROLLBACK_UNCERTAIN.with(|seen| seen.set(false));
        WRITE_INTENT_ARMED.with(|armed| armed.set(false));
        // The Core may have read an older profile before waiting on this lock.
        // Re-read the database's current profile under the lock so recovery
        // cannot race a stale writer into downgrading the new reserve size.
        let conn =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
                .map_err(map_sqlite)?;
        let (current_bytes, degraded, generation) =
            profile_metadata(&conn)?.ok_or(Code::ResourceExhausted)?;
        let profile_v2 = profile_v2(&conn)?;
        let write_intent_active = write_intent_active(&conn)?;
        drop(conn);
        let mut admitted_store = self.clone();
        admitted_store.marker_bytes = Some(current_bytes);
        admitted_store.profile_generation = Some(generation);
        if !profile_v2 || write_intent_active {
            drop(lock);
            return Err(Code::ResourceExhausted);
        }
        if degraded
            || path_exists(&suffix(&self.path, ".paos-degraded"))?
            || !admitted_store.files_healthy(Some(current_bytes))?
        {
            let _ = admitted_store.ensure_degraded_marker();
            let _ = admitted_store.persist_degraded_database();
            drop(lock);
            return Err(Code::ResourceExhausted);
        }
        admitted_store.persist_write_intent_active()?;
        WRITE_INTENT_ARMED.with(|armed| armed.set(true));
        Ok(Admission {
            store: Some(admitted_store),
            lock: Some(lock),
        })
    }

    fn persist_write_intent_active(&self) -> Result<()> {
        let mut conn =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE)
                .map_err(map_sqlite)?;
        conn.busy_timeout(Duration::from_secs(5))
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "synchronous", "FULL")
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "temp_store", "FILE")
            .map_err(map_sqlite)?;
        let tx = conn
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(map_sqlite)?;
        let changed = tx
            .execute(
                "UPDATE metadata SET value='active' WHERE key='storage.write_intent' AND value='clean'",
                [],
            )
            .map_err(map_sqlite)?;
        if changed != 1 {
            return Err(Code::ResourceExhausted);
        }
        tx.commit().map_err(map_sqlite)
    }

    /// Persist intent before an internal protected write performed during
    /// startup while the caller holds the stable recovery lock.
    pub(crate) fn arm_write_intent(&self) -> Result<()> {
        if !self.protected {
            return Err(Code::Unsupported);
        }
        self.persist_write_intent_active()?;
        WRITE_INTENT_ARMED.with(|armed| armed.set(true));
        Ok(())
    }

    fn clear_write_intent(&self) -> Result<()> {
        let mut conn =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE)
                .map_err(map_sqlite)?;
        conn.busy_timeout(Duration::from_secs(5))
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "synchronous", "FULL")
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "temp_store", "FILE")
            .map_err(map_sqlite)?;
        let tx = conn
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(map_sqlite)?;
        let changed = tx
            .execute(
                "UPDATE metadata SET value='clean' WHERE key='storage.write_intent' AND value='active'",
                [],
            )
            .map_err(map_sqlite)?;
        if changed != 1 {
            return Err(Code::VersionMismatch);
        }
        tx.commit().map_err(map_sqlite)
    }

    pub fn begin_enable(path: impl AsRef<Path>, reserve_bytes: u64) -> Result<(Self, Admission)> {
        if reserve_bytes < MIN_RESERVE_BYTES || reserve_bytes > i64::MAX as u64 {
            return Err(Code::InvalidArgument);
        }
        let path = normalized_database_path(path.as_ref())?;
        let parent = path.parent().ok_or(Code::InvalidArgument)?;
        validate_private_directory(parent)?;
        ensure_ext4(parent)?;
        let configured = std::env::var_os("SQLITE_TMPDIR").ok_or(Code::Unsupported)?;
        let configured = PathBuf::from(configured);
        if !configured.is_absolute() || fs::canonicalize(&configured).map_err(io_code)? != parent {
            return Err(Code::Unsupported);
        }
        validate_private_directory(&configured)?;
        ensure_ext4(&configured)?;
        if device(parent)? != device(&configured)? {
            return Err(Code::Unsupported);
        }
        validate_database_file(&path, false)?;
        if read_application_id(&path)
            .map_err(io_code)?
            .is_some_and(|application_id| application_id != 0)
            || path_exists(&suffix(&path, ".paos-degraded"))?
        {
            return Err(Code::Conflict);
        }
        if let Some((existing_bytes, ready)) = read_marker(&suffix(&path, ".paos-storage"))? {
            if ready || existing_bytes != reserve_bytes {
                return Err(Code::Conflict);
            }
        }
        let store = Self {
            process_poison: process_poison_for(&path),
            path,
            protected: true,
            marker_bytes: Some(reserve_bytes),
            profile_generation: None,
        };
        let lock = lock_exclusive(&suffix(&store.path, ".paos-lock"), STORAGE_LOCK_WAIT)?;
        // Preflight above is only an early rejection. Revalidate after taking
        // the stable lock so a concurrent initializer cannot reset a profile
        // that the first initializer has already committed.
        validate_database_file(&store.path, false)?;
        let application_id = read_application_id(&store.path).map_err(io_code)?;
        if application_id.is_some_and(|id| id != 0)
            || path_exists(&suffix(&store.path, ".paos-degraded"))?
        {
            return Err(Code::Conflict);
        }
        let conn =
            Connection::open_with_flags(&store.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
                .map_err(map_sqlite)?;
        if profile_metadata(&conn)?.is_some() {
            return Err(Code::Conflict);
        }
        match read_marker(&suffix(&store.path, ".paos-storage"))? {
            None => {}
            Some((existing_bytes, false)) if existing_bytes == reserve_bytes => {}
            Some(_) => return Err(Code::Conflict),
        }
        drop(conn);
        fs::set_permissions(&store.path, fs::Permissions::from_mode(0o600)).map_err(io_code)?;
        validate_database_file(&store.path, true)?;
        DISK_FULL_SEEN.with(|seen| seen.set(false));
        TRANSACTION_ROLLBACK_UNCERTAIN.with(|seen| seen.set(false));
        let reserve = suffix(&store.path, ".paos-reserve");
        if path_exists(&reserve)? {
            validate_regular_file(&reserve, 0o600, true)?;
            let meta = fs::symlink_metadata(&reserve).map_err(io_code)?;
            if meta.len() != reserve_bytes || meta.blocks().saturating_mul(512) < reserve_bytes {
                drop(lock);
                return Err(Code::Conflict);
            }
        } else {
            create_reserve(&store.path, reserve_bytes)?;
            crash_at("after-storage-reserve-created");
        }
        if read_marker(&suffix(&store.path, ".paos-storage"))?.is_none() {
            write_marker(&store.path, reserve_bytes, "initializing")?;
        }
        crash_at("after-storage-initializing-marker");
        Ok((
            store.clone(),
            Admission {
                store: Some(store),
                lock: Some(lock),
            },
        ))
    }

    pub fn finish_enable(&self, reserve_bytes: u64) -> Result<()> {
        write_marker(&self.path, reserve_bytes, "ready")?;
        fs::set_permissions(&self.path, fs::Permissions::from_mode(0o600)).map_err(io_code)?;
        sync_parent(&self.path)
    }

    pub fn files_healthy(&self, expected_bytes: Option<u64>) -> Result<bool> {
        if !self.protected || self.process_poison.poisoned.load(Ordering::Acquire) {
            return Ok(false);
        }
        self.files_healthy_on_disk(expected_bytes)
    }

    pub fn files_healthy_on_disk(&self, expected_bytes: Option<u64>) -> Result<bool> {
        if !self.protected || path_exists(&suffix(&self.path, ".paos-degraded"))? {
            return Ok(false);
        }
        let Some(expected) = expected_bytes else {
            return Ok(false);
        };
        self.reserve_complete(expected)
    }

    pub fn reserve_complete(&self, expected: u64) -> Result<bool> {
        let marker = match read_marker(&suffix(&self.path, ".paos-storage")) {
            Ok(marker) => marker,
            // A malformed or unsafe marker means the reserve is not healthy,
            // but it must not make read-only status and snapshot paths fail.
            // Writers still fail closed because this returns `false`.
            Err(Code::PermissionDenied) => return Ok(false),
            Err(code) => return Err(code),
        };
        if marker != Some((expected, true)) {
            return Ok(false);
        }
        self.reserve_file_complete(expected)
    }

    pub fn reserve_file_complete(&self, expected: u64) -> Result<bool> {
        let reserve_path = suffix(&self.path, ".paos-reserve");
        let reserve = match fs::symlink_metadata(&reserve_path) {
            Ok(meta) => meta,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(false),
            Err(error) => return Err(io_code(error)),
        };
        if let Err(code) = validate_metadata(&reserve_path, &reserve, 0o600, true) {
            // Treat a reserve with unsafe metadata as degraded. It is never
            // trusted for writes; an operator can inspect the database and
            // recovery will still reject replacing an unexpected file.
            if code == Code::PermissionDenied {
                return Ok(false);
            }
            return Err(code);
        }
        Ok(reserve.len() == expected && reserve.blocks().saturating_mul(512) >= expected)
    }

    /// Finish marker cleanup after a recovery transaction committed but the
    /// process stopped before updating its sidecars.
    pub fn repair_committed_recovery(
        &self,
        conn: &Connection,
        reserve_bytes: u64,
        generation: i64,
    ) -> Result<bool> {
        if !self.storage_marker_safe_to_rewrite()? {
            return Ok(false);
        }
        if !self.reserve_file_complete(reserve_bytes)?
            || !Self::valid_recovery_receipt(conn, generation, reserve_bytes)?
        {
            return Ok(false);
        }
        write_marker(&self.path, reserve_bytes, "ready")?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "recovery-ready-marker-synced");
        self.clear_degraded_marker()?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "recovery-degraded-marker-cleared");
        Ok(true)
    }

    fn valid_recovery_receipt(
        conn: &Connection,
        generation: i64,
        reserve_bytes: u64,
    ) -> Result<bool> {
        let receipts_table_exists: bool = conn
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table'
                 AND name='storage_recovery_receipts')",
                [],
                |row| row.get(0),
            )
            .map_err(map_sqlite)?;
        if !receipts_table_exists {
            return Ok(false);
        }
        let receipt: Option<(String, String)> = conn
            .query_row(
                "SELECT recovery_id,receipt_json FROM storage_recovery_receipts
                 WHERE generation=?1 AND reserve_bytes=?2 LIMIT 1",
                params![generation, reserve_bytes as i64],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional()
            .map_err(map_sqlite)?;
        let Some((recovery_id, receipt_text)) = receipt else {
            return Ok(false);
        };
        let receipt_is_valid =
            decode_recovery_receipt(&receipt_text, &recovery_id, generation, reserve_bytes).is_ok();
        Ok(receipt_is_valid)
    }

    pub fn ensure_degraded_marker(&self) -> Result<()> {
        let marker = suffix(&self.path, ".paos-degraded");
        match fs::symlink_metadata(&marker) {
            Ok(meta) => {
                validate_metadata(&marker, &meta, 0o600, true)?;
                sync_parent(&self.path)
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                let mut options = OpenOptions::new();
                options.write(true).create_new(true).mode(0o600);
                let mut file = options.open(&marker).map_err(io_code)?;
                file.write_all(b"PAOS-DEGRADED-V1\n").map_err(io_code)?;
                file.sync_all().map_err(io_code)?;
                sync_parent(&self.path)
            }
            Err(error) => Err(io_code(error)),
        }
    }

    pub fn clear_degraded_marker(&self) -> Result<()> {
        let marker = suffix(&self.path, ".paos-degraded");
        match fs::symlink_metadata(&marker) {
            Ok(meta) => {
                validate_metadata(&marker, &meta, 0o600, true)?;
                fs::remove_file(marker).map_err(io_code)?;
                sync_parent(&self.path)
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(error) => Err(io_code(error)),
        }
    }

    /// Automatic receipt repair may clear only a marker with the exact
    /// metadata expected for a marker created by this service. Unexpected
    /// sidecars remain untouched and are handled by degraded read-only mode.
    pub fn degraded_marker_safe_to_clear(&self) -> Result<bool> {
        let marker = suffix(&self.path, ".paos-degraded");
        match fs::symlink_metadata(&marker) {
            Ok(meta) => Ok(validate_metadata(&marker, &meta, 0o600, true).is_ok()),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(true),
            Err(error) => Err(io_code(error)),
        }
    }

    /// Startup repair may replace malformed marker contents only when the
    /// marker's filesystem object itself has the expected private metadata.
    pub fn storage_marker_safe_to_rewrite(&self) -> Result<bool> {
        let marker = suffix(&self.path, ".paos-storage");
        match fs::symlink_metadata(&marker) {
            Ok(meta) => Ok(validate_metadata(&marker, &meta, 0o600, true).is_ok()),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(true),
            Err(error) => Err(io_code(error)),
        }
    }

    pub fn recreate_reserve(&self, reserve_bytes: u64) -> Result<()> {
        if reserve_bytes < MIN_RESERVE_BYTES || reserve_bytes > i64::MAX as u64 {
            return Err(Code::InvalidArgument);
        }
        let final_path = suffix(&self.path, ".paos-reserve");
        match fs::symlink_metadata(&final_path) {
            Ok(meta) => {
                validate_metadata(&final_path, &meta, 0o600, true)?;
                if meta.len() != reserve_bytes || meta.blocks().saturating_mul(512) < reserve_bytes
                {
                    return Err(Code::Conflict);
                }
                return Ok(());
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(io_code(error)),
        }
        let staging = suffix(&self.path, ".paos-reserve.tmp");
        if let Ok(meta) = fs::symlink_metadata(&staging) {
            validate_metadata(&staging, &meta, 0o600, true)?;
            fs::remove_file(&staging).map_err(io_code)?;
        }
        let mut options = OpenOptions::new();
        options.write(true).read(true).create_new(true).mode(0o600);
        let file = options.open(&staging).map_err(io_code)?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "reserve-temp-created");
        fallocate(&file, FallocateFlags::empty(), 0, reserve_bytes as i64)
            .map_err(|_| Code::ResourceExhausted)?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "reserve-fallocated");
        file.sync_all().map_err(io_code)?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "reserve-file-synced");
        drop(file);
        fs::rename(&staging, &final_path).map_err(io_code)?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "reserve-renamed");
        sync_parent(&self.path)?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "reserve-directory-synced");
        crash_at("after-reserve-recreated");
        Ok(())
    }

    /// Restore the filesystem reserve and verify recovery headroom before any
    /// read-write SQLite open can replay a hot journal or WAL state.
    pub fn prepare_recovery_files(&self, recovery_id: &str, reserve_bytes: u64) -> Result<bool> {
        if !valid_recovery_id(recovery_id)
            || reserve_bytes < MIN_RESERVE_BYTES
            || reserve_bytes > i64::MAX as u64
        {
            return Err(Code::InvalidArgument);
        }
        if !self.storage_marker_safe_to_rewrite()? {
            return Err(Code::PermissionDenied);
        }
        let marker = match read_marker(&suffix(&self.path, ".paos-storage")) {
            Ok(marker) => marker,
            // A safe regular marker with invalid contents can be repaired by
            // the normal recovery transaction after the reserve is restored.
            Err(Code::PermissionDenied) => None,
            Err(code) => return Err(code),
        };
        let marker_ready = marker == Some((reserve_bytes, true));
        let reserve_ready = self.reserve_file_complete(reserve_bytes)?;
        let degraded_marker = path_exists(&suffix(&self.path, ".paos-degraded"))?;

        // A retry that changes the binding for an already-healthy reserve
        // must reach the receipt check without changing sidecars or reserve
        // files. The SQLite open is safe after its explicit headroom check,
        // and the stable lock remains held throughout.
        if let Some((marked_bytes, true)) = marker {
            if marked_bytes != reserve_bytes
                && !degraded_marker
                && !self.process_poison.poisoned.load(Ordering::Acquire)
                && self.reserve_file_complete(marked_bytes)?
            {
                if self.available_bytes()? < RECOVERY_HEADROOM_BYTES {
                    return Err(Code::ResourceExhausted);
                }
                return Ok(false);
            }
        }
        let recovery_pending = !marker_ready
            || !reserve_ready
            || degraded_marker
            || self.process_poison.poisoned.load(Ordering::Acquire);

        if recovery_pending {
            self.ensure_degraded_marker()?;
        }
        if !reserve_ready {
            self.recreate_reserve(reserve_bytes)?;
        }
        if self.available_bytes()? < RECOVERY_HEADROOM_BYTES {
            return Err(Code::ResourceExhausted);
        }
        Ok(recovery_pending)
    }

    pub fn available_bytes(&self) -> Result<u64> {
        let stat = statvfs(self.path.parent().ok_or(Code::InvalidArgument)?)
            .map_err(|_| Code::Unsupported)?;
        (stat.blocks_available() as u64)
            .checked_mul(stat.fragment_size() as u64)
            .ok_or(Code::Internal)
    }

    pub fn recover(
        &self,
        conn: &mut Connection,
        recovery_id: &str,
        reserve_bytes: u64,
        recovery_pending: bool,
    ) -> Result<Value> {
        if !valid_recovery_id(recovery_id)
            || reserve_bytes < MIN_RESERVE_BYTES
            || reserve_bytes > i64::MAX as u64
        {
            return Err(Code::InvalidArgument);
        }
        if !self.storage_marker_safe_to_rewrite()? {
            return Err(Code::PermissionDenied);
        }
        let (configured_bytes, degraded, mut generation) =
            profile_metadata(conn)?.ok_or(Code::VersionMismatch)?;
        let intent_active = write_intent_active(conn)?;
        let receipts_table_exists: bool = conn
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table'
                 AND name='storage_recovery_receipts')",
                [],
                |row| row.get(0),
            )
            .map_err(map_sqlite)?;
        let existing: Option<(i64, i64, String)> = if receipts_table_exists {
            conn.query_row(
                "SELECT generation,reserve_bytes,receipt_json FROM storage_recovery_receipts
                 WHERE recovery_id=?1",
                [recovery_id],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
            )
            .optional()
            .map_err(map_sqlite)?
        } else {
            None
        };
        if let Some((prior_generation, prior_bytes, receipt)) = existing {
            if intent_active {
                // An older successful receipt cannot clear an intent left by a
                // later operation. Require a fresh recovery ID and generation.
                return Err(Code::Conflict);
            }
            if prior_generation != generation || prior_bytes != reserve_bytes as i64 {
                return Err(Code::Conflict);
            }
            let value = decode_recovery_receipt(&receipt, recovery_id, generation, reserve_bytes)?;
            if !self.reserve_file_complete(reserve_bytes)? {
                self.ensure_degraded_marker()?;
                self.recreate_reserve(reserve_bytes)?;
                if self.available_bytes()? < RECOVERY_HEADROOM_BYTES {
                    let reserve = suffix(&self.path, ".paos-reserve");
                    let meta = fs::symlink_metadata(&reserve).map_err(io_code)?;
                    validate_metadata(&reserve, &meta, 0o600, true)?;
                    fs::remove_file(reserve).map_err(io_code)?;
                    sync_parent(&self.path)?;
                    return Err(Code::ResourceExhausted);
                }
            }
            set_application_id(conn)?;
            write_marker(&self.path, reserve_bytes, "ready")?;
            #[cfg(test)]
            measure_ext4_phase(&self.path, "recovery-ready-marker-synced");
            self.clear_degraded_marker()?;
            #[cfg(test)]
            measure_ext4_phase(&self.path, "recovery-degraded-marker-cleared");
            finish_process_recovery(&self.path, &self.process_poison);
            return Ok(value);
        }
        // A healthy v1 store must use the explicit upgrade path. Recovery
        // must not manufacture a storage failure to change its profile.
        if !degraded
            && self.reserve_complete(configured_bytes)?
            && !recovery_pending
            && !intent_active
        {
            if path_exists(&suffix(&self.path, ".paos-degraded"))? {
                self.clear_degraded_marker()?;
            }
            return Err(Code::Conflict);
        }
        // Keep the pre-reserve recovery phase file-only. The durable marker
        // closes admission while the reserve is restored; SQLite writes start
        // only after the reserve and recovery headroom have been verified.
        self.ensure_degraded_marker()?;
        self.recreate_reserve(reserve_bytes)?;
        if self.available_bytes()? < RECOVERY_HEADROOM_BYTES {
            return Err(Code::ResourceExhausted);
        }
        if !degraded {
            Self::mark_degraded_in_database(conn, None)?;
            generation = metadata_integer(conn, "storage.generation")?;
        }
        if self.available_bytes()? < RECOVERY_HEADROOM_BYTES {
            return Err(Code::ResourceExhausted);
        }
        #[cfg(test)]
        measure_ext4_phase(&self.path, "recovery-before-transaction");
        #[cfg(test)]
        let force_full_before_commit =
            std::env::var_os("PAOS_EXT4_FORCE_FULL_BEFORE_RECOVERY_COMMIT").as_deref()
                == Some(std::ffi::OsStr::new("1"));
        #[cfg(test)]
        if force_full_before_commit {
            // Keep dirty-page caching small so the injected oversized write
            // must reach the real ext4-backed WAL while the fixture is full.
            conn.execute_batch("PRAGMA cache_size=1")
                .map_err(map_sqlite)?;
        }
        let next_generation = generation.checked_add(1).ok_or(Code::Internal)?;
        let timestamp = current_time()?;
        let tx = TrackedTransaction::new(
            conn.transaction_with_behavior(TransactionBehavior::Immediate)
                .map_err(map_sqlite)?,
        );
        tx.execute_batch(
            "CREATE TABLE IF NOT EXISTS storage_recovery_receipts (
                generation INTEGER NOT NULL CHECK(generation >= 0),
                recovery_id TEXT NOT NULL PRIMARY KEY,
                reserve_bytes INTEGER NOT NULL CHECK(reserve_bytes > 0),
                receipt_json TEXT NOT NULL,
                timestamp INTEGER NOT NULL CHECK(timestamp >= 0)
            )",
        )
        .map_err(map_sqlite)?;
        if self.available_bytes()? < RECOVERY_HEADROOM_BYTES {
            return Err(Code::ResourceExhausted);
        }
        let receipt =
            write_recovery_rows(&tx, recovery_id, next_generation, reserve_bytes, timestamp)?;
        #[cfg(test)]
        if force_full_before_commit {
            fill_disposable_ext4_until_full_before_recovery_commit(&self.path);
            measure_ext4_phase(&self.path, "recovery-before-commit-enospc");
            let pressure_probe = "x".repeat(8 * 1024 * 1024);
            match tx.execute(
                "UPDATE metadata SET value=?1 WHERE key='storage.generation'",
                [pressure_probe],
            ) {
                Err(error) if error.sqlite_error_code() == Some(rusqlite::ErrorCode::DiskFull) => {
                    println!("PAOS_EXT4_RECOVERY_SQLITE_FULL observed_at=transaction_write");
                    let code = map_sqlite(error);
                    drop(tx);
                    trace_ext4_phase("recovery-write-full-rolled-back");
                    crash_at("after-recovery-sqlite-full-rollback");
                    return Err(code);
                }
                Err(error) => panic!("the recovery write did not fail with SQLITE_FULL: {error}"),
                Ok(_) => panic!("the recovery write succeeded despite real ext4 ENOSPC"),
            }
        }
        let commit_result = tx.commit();
        commit_result.map_err(map_sqlite)?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "recovery-transaction-committed");
        crash_at("after-recovery-commit");
        write_marker(&self.path, reserve_bytes, "ready")?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "recovery-ready-marker-synced");
        crash_at("after-recovery-ready-marker");
        self.clear_degraded_marker()?;
        #[cfg(test)]
        measure_ext4_phase(&self.path, "recovery-degraded-marker-cleared");
        crash_at("after-degraded-marker-removed");
        finish_process_recovery(&self.path, &self.process_poison);
        Ok(receipt)
    }

    pub fn acquire_recovery_lock(&self) -> Result<Admission> {
        self.validate_environment()?;
        let lock = lock_exclusive(&suffix(&self.path, ".paos-lock"), STORAGE_LOCK_WAIT)?;
        DISK_FULL_SEEN.with(|seen| seen.set(false));
        TRANSACTION_ROLLBACK_UNCERTAIN.with(|seen| seen.set(false));
        WRITE_INTENT_ARMED.with(|armed| armed.set(false));
        let mut admitted_store = self.clone();
        if let Ok(conn) =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
        {
            if let Ok(Some((_, _, generation))) = profile_metadata(&conn) {
                admitted_store.profile_generation = Some(generation);
            }
        }
        Ok(Admission {
            store: Some(admitted_store),
            lock: Some(lock),
        })
    }

    /// Upgrade a healthy pre-intent profile. The caller must stop writers from
    /// binaries predating the sidecar lock and inspect any prior all-signals-
    /// failed incident, which v1 could not persist.
    pub fn upgrade_profile_v1(&self) -> Result<()> {
        if !self.protected {
            return Err(Code::Unsupported);
        }
        self.validate_environment()?;
        let _admission = self.acquire_recovery_lock()?;
        let read_conn =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
                .map_err(map_sqlite)?;
        super::check_pilot_version(&read_conn, false, super::DB_VERSION)?;
        let (reserve_bytes, degraded, _) =
            profile_metadata(&read_conn)?.ok_or(Code::VersionMismatch)?;
        let mode_v2 = profile_v2(&read_conn)?;
        let intent_active = write_intent_active(&read_conn)?;
        if mode_v2 {
            return if !degraded && !intent_active && self.files_healthy(Some(reserve_bytes))? {
                Ok(())
            } else {
                Err(Code::ResourceExhausted)
            };
        }
        if degraded
            || intent_active
            || path_exists(&suffix(&self.path, ".paos-degraded"))?
            || !self.files_healthy(Some(reserve_bytes))?
        {
            return Err(Code::ResourceExhausted);
        }
        drop(read_conn);

        let mut conn =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE)
                .map_err(map_sqlite)?;
        conn.busy_timeout(Duration::from_secs(5))
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "synchronous", "FULL")
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "temp_store", "FILE")
            .map_err(map_sqlite)?;
        let tx = conn
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(map_sqlite)?;
        super::check_pilot_version(&tx, false, super::DB_VERSION)?;
        let changed = tx
            .execute(
                "UPDATE metadata SET value=?1 WHERE key='storage.mode' AND value=?2",
                params![PROFILE_V2, PROFILE_V1],
            )
            .map_err(map_sqlite)?;
        if changed != 1 {
            return Err(Code::Conflict);
        }
        require_one(tx.execute(
            "INSERT INTO metadata(key,value) VALUES('storage.write_intent',?1)",
            [WRITE_INTENT_CLEAN],
        ))?;
        tx.commit().map_err(map_sqlite)
    }

    #[cfg(test)]
    pub fn try_acquire_recovery_lock(&self) -> Result<Admission> {
        self.validate_environment()?;
        let lock = Flock::lock(
            open_stable_lock(&suffix(&self.path, ".paos-lock"))?,
            FlockArg::LockExclusiveNonblock,
        )
        .map_err(|_| Code::Unavailable)?;
        DISK_FULL_SEEN.with(|seen| seen.set(false));
        TRANSACTION_ROLLBACK_UNCERTAIN.with(|seen| seen.set(false));
        let mut admitted_store = self.clone();
        if let Ok(conn) =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
        {
            if let Ok(Some((_, _, generation))) = profile_metadata(&conn) {
                admitted_store.profile_generation = Some(generation);
            }
        }
        Ok(Admission {
            store: Some(admitted_store),
            lock: Some(lock),
        })
    }

    pub fn mark_degraded_in_database(conn: &Connection, reserve_bytes: Option<u64>) -> Result<()> {
        let tx = TrackedTransaction::new(conn.unchecked_transaction().map_err(map_sqlite)?);
        if let Some(bytes) = reserve_bytes {
            let mode = profile_mode(&tx)?.ok_or(Code::VersionMismatch)?;
            require_one(tx.execute(
                "UPDATE metadata SET value=?1 WHERE key='storage.mode'",
                [mode],
            ))?;
            require_one(tx.execute(
                "INSERT INTO metadata(key,value) VALUES('storage.reserve_bytes',?1)
                 ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                [bytes.to_string()],
            ))?;
        }
        let already_degraded: Option<String> = tx
            .query_row(
                "SELECT value FROM metadata WHERE key='storage.degraded'",
                [],
                |row| row.get(0),
            )
            .optional()
            .map_err(map_sqlite)?;
        if already_degraded.as_deref() == Some("1") {
            return tx.commit().map_err(map_sqlite);
        }
        require_one(tx.execute(
            "INSERT INTO metadata(key,value) VALUES('storage.degraded','1')
             ON CONFLICT(key) DO UPDATE SET value='1'",
            [],
        ))?;
        require_one(tx.execute(
            "INSERT INTO metadata(key,value) VALUES('storage.generation','1')
             ON CONFLICT(key) DO UPDATE SET value=CAST(CAST(value AS INTEGER)+1 AS TEXT)",
            [],
        ))?;
        let generation = metadata_integer(&tx, "storage.generation")?;
        require_one(tx.execute(
            "INSERT INTO audit(timestamp,actor_id,domain_id,request_id,action,outcome)
             VALUES (?1,?2,?3,?4,'storage.degraded','ENOSPC')",
            params![
                current_time()?,
                ACTOR,
                DOMAIN,
                format!("storage:degraded:{generation}")
            ],
        ))?;
        tx.commit().map_err(map_sqlite)
    }

    fn persist_degraded_database(&self) -> Result<()> {
        let conn =
            Connection::open_with_flags(&self.path, rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE)
                .map_err(map_sqlite)?;
        conn.busy_timeout(std::time::Duration::from_secs(5))
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "synchronous", "FULL")
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "temp_store", "FILE")
            .map_err(map_sqlite)?;
        conn.pragma_update(None, "application_id", APPLICATION_ID as i64)
            .map_err(map_sqlite)?;
        Self::mark_degraded_in_database(&conn, self.marker_bytes)
    }

    fn degrade_after_full(&self) {
        self.degrade_after_full_with(
            |reserve| fs::remove_file(reserve),
            || self.ensure_degraded_marker(),
            || self.persist_degraded_database(),
        );
    }

    fn degrade_after_ambiguous_full(&self) {
        self.degrade_after_ambiguous_full_with(|| self.ensure_degraded_marker());
    }

    fn mark_process_poisoned(&self) {
        if let Some(generation) = self.profile_generation {
            let _ = self.process_poison.generation.compare_exchange(
                -1,
                generation,
                Ordering::AcqRel,
                Ordering::Acquire,
            );
        }
        self.process_poison.poisoned.store(true, Ordering::Release);
    }

    fn degrade_after_ambiguous_full_with(&self, ensure_marker: impl FnOnce() -> Result<()>) {
        self.mark_process_poisoned();
        // Never open SQLite or free the reserve while this process could still
        // have an active failed transaction. A successfully synced sidecar
        // closes admission. If syncing it fails, a visible directory entry is
        // not enough: release and sync the reserve as an independent latch.
        if ensure_marker().is_ok() {
            return;
        }
        let reserve = suffix(&self.path, ".paos-reserve");
        if let Ok(meta) = fs::symlink_metadata(&reserve) {
            if validate_metadata(&reserve, &meta, 0o600, true).is_ok()
                && fs::remove_file(&reserve).is_ok()
                && sync_parent(&self.path).is_ok()
            {
                let _ = self.ensure_degraded_marker();
            }
        }
    }

    fn degrade_after_full_with(
        &self,
        remove_reserve: impl FnOnce(&Path) -> std::io::Result<()>,
        ensure_marker: impl FnOnce() -> Result<()>,
        persist_database: impl FnOnce() -> Result<()>,
    ) {
        self.mark_process_poisoned();
        let reserve = suffix(&self.path, ".paos-reserve");
        #[cfg(test)]
        measure_ext4_phase(&self.path, "degraded-before-reserve-release");
        let reserve_released = match fs::symlink_metadata(&reserve) {
            Ok(meta) if validate_metadata(&reserve, &meta, 0o600, true).is_ok() => {
                remove_reserve(&reserve).is_ok() && sync_parent(&self.path).is_ok()
            }
            _ => false,
        };
        #[cfg(test)]
        measure_ext4_phase(&self.path, "degraded-reserve-release");
        if reserve_released {
            crash_at("after-reserve-release");
        }
        // SQLITE_FULL itself closes write admission. A failed unlink or sync
        // must not skip the independent durable degraded latches: the reserve
        // can still look healthy even though this Core just exhausted storage.
        let _ = ensure_marker();
        #[cfg(test)]
        measure_ext4_phase(&self.path, "degraded-sidecar-marker-verified");
        crash_at("after-degraded-marker");
        let _ = persist_database();
        #[cfg(test)]
        measure_ext4_phase(&self.path, "degraded-database-audit-committed");
        crash_at("after-degraded-audit");
    }

    #[cfg(test)]
    pub fn test_degrade_after_full(&self) -> Result<()> {
        let _admission = self.acquire_recovery_lock()?;
        self.degrade_after_full();
        Ok(())
    }

    #[cfg(test)]
    pub fn test_degrade_after_full_with_release_failure(&self) -> Result<()> {
        let _admission = self.acquire_recovery_lock()?;
        self.degrade_after_full_with(
            |_| Err(std::io::Error::from(std::io::ErrorKind::PermissionDenied)),
            || self.ensure_degraded_marker(),
            || self.persist_degraded_database(),
        );
        Ok(())
    }

    #[cfg(test)]
    pub fn test_degrade_after_full_with_all_latches_failing(&self) -> Result<()> {
        let _admission = self.acquire_recovery_lock()?;
        self.persist_write_intent_active()?;
        self.degrade_after_full_with(
            |_| Err(std::io::Error::from(std::io::ErrorKind::StorageFull)),
            || Err(Code::ResourceExhausted),
            || Err(Code::ResourceExhausted),
        );
        Ok(())
    }

    #[cfg(test)]
    pub fn test_degrade_after_ambiguous_full_with_unsynced_marker(&self) -> Result<()> {
        let _admission = self.acquire_recovery_lock()?;
        self.degrade_after_ambiguous_full_with(|| {
            let marker = suffix(&self.path, ".paos-degraded");
            let mut options = OpenOptions::new();
            options.write(true).create_new(true).mode(0o600);
            let mut file = options.open(&marker).map_err(io_code)?;
            file.write_all(b"PAOS-DEGRADED-V1\n").map_err(io_code)?;
            file.sync_all().map_err(io_code)?;
            Err(Code::Unavailable)
        });
        Ok(())
    }
}

pub fn set_application_id(conn: &Connection) -> Result<()> {
    conn.pragma_update(None, "application_id", APPLICATION_ID as i64)
        .map_err(map_sqlite)
}

pub fn profile_metadata(conn: &Connection) -> Result<Option<(u64, bool, i64)>> {
    let mode = profile_mode(conn)?;
    if mode.is_none() {
        return Ok(None);
    }
    let bytes = metadata_integer(conn, "storage.reserve_bytes")?;
    let degraded = metadata_integer(conn, "storage.degraded")? != 0;
    let generation = metadata_integer(conn, "storage.generation")?;
    if bytes < MIN_RESERVE_BYTES as i64 || generation < 0 {
        return Err(Code::VersionMismatch);
    }
    Ok(Some((bytes as u64, degraded, generation)))
}

pub fn profile_v2(conn: &Connection) -> Result<bool> {
    Ok(profile_mode(conn)?.as_deref() == Some(PROFILE_V2))
}

pub fn write_intent_active(conn: &Connection) -> Result<bool> {
    match profile_mode(conn)?.as_deref() {
        Some(PROFILE_V1) => Ok(false),
        Some(PROFILE_V2) => {
            let intent: String = conn
                .query_row(
                    "SELECT value FROM metadata WHERE key='storage.write_intent'",
                    [],
                    |row| row.get(0),
                )
                .map_err(map_sqlite)?;
            match intent.as_str() {
                WRITE_INTENT_CLEAN => Ok(false),
                WRITE_INTENT_ACTIVE => Ok(true),
                _ => Err(Code::VersionMismatch),
            }
        }
        _ => Err(Code::VersionMismatch),
    }
}

fn profile_mode(conn: &Connection) -> Result<Option<String>> {
    let mode: Option<String> = conn
        .query_row(
            "SELECT value FROM metadata WHERE key='storage.mode'",
            [],
            |row| row.get(0),
        )
        .optional()
        .map_err(map_sqlite)?;
    if mode
        .as_deref()
        .is_some_and(|mode| mode != PROFILE_V1 && mode != PROFILE_V2)
    {
        return Err(Code::VersionMismatch);
    }
    Ok(mode)
}

pub fn storage_status(conn: &Connection, store: &Store) -> Result<Value> {
    let Some((bytes, degraded, generation)) = profile_metadata(conn)? else {
        if store.is_protected() {
            return Err(Code::Unavailable);
        }
        return Ok(json!({"mode":"disabled"}));
    };
    let mode_v2 = profile_v2(conn)?;
    let intent_active = write_intent_active(conn)?;
    let files_healthy = store.files_healthy(Some(bytes))?;
    let status = if degraded || intent_active || !files_healthy {
        "degraded"
    } else if !mode_v2 {
        "upgrade_required"
    } else {
        "ready"
    };
    Ok(json!({
        "mode": if mode_v2 { PROFILE_V2 } else { PROFILE_V1 },
        "status": status,
        "write_intent": if intent_active { WRITE_INTENT_ACTIVE } else { WRITE_INTENT_CLEAN },
        "reserve_bytes": bytes,
        "generation": generation,
        "recovery_headroom_bytes": RECOVERY_HEADROOM_BYTES,
    }))
}

fn metadata_integer(conn: &Connection, key: &str) -> Result<i64> {
    conn.query_row("SELECT value FROM metadata WHERE key=?1", [key], |row| {
        row.get::<_, String>(0)
    })
    .map_err(|_| Code::VersionMismatch)?
    .parse::<i64>()
    .map_err(|_| Code::VersionMismatch)
}

fn read_application_id(path: &Path) -> std::io::Result<Option<u32>> {
    // Do not block if an operator supplied a FIFO or other special file as the
    // database path. Follow regular-file symlinks here so a protected target is
    // still recognized and rejected by validate_database_file on the protected
    // path; O_NONBLOCK plus the descriptor check closes a replacement race.
    let path_meta = fs::metadata(path)?;
    if !path_meta.file_type().is_file() {
        return Err(std::io::Error::new(
            std::io::ErrorKind::PermissionDenied,
            "database path is not a regular file",
        ));
    }
    let mut options = OpenOptions::new();
    options.read(true).custom_flags(OFlag::O_NONBLOCK.bits());
    let mut file = options.open(path)?;
    if !file.metadata()?.file_type().is_file() {
        return Err(std::io::Error::new(
            std::io::ErrorKind::PermissionDenied,
            "database path changed to a non-regular file",
        ));
    }
    let mut header = [0_u8; 72];
    match file.read_exact(&mut header) {
        Ok(()) => Ok(Some(u32::from_be_bytes(header[68..72].try_into().unwrap()))),
        Err(error) if error.kind() == std::io::ErrorKind::UnexpectedEof => Ok(None),
        Err(error) => Err(error),
    }
}

fn read_marker(path: &Path) -> Result<Option<(u64, bool)>> {
    let file = match OpenOptions::new()
        .read(true)
        // A malformed sidecar must not stall read-only diagnostics if an
        // unexpected FIFO is present in the private directory.
        .custom_flags((OFlag::O_NOFOLLOW | OFlag::O_NONBLOCK).bits())
        .open(path)
    {
        Ok(file) => file,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(error) if error.raw_os_error() == Some(Errno::ELOOP as i32) => {
            return Err(Code::PermissionDenied);
        }
        Err(error) => return Err(io_code(error)),
    };
    let meta = file.metadata().map_err(io_code)?;
    validate_metadata(path, &meta, 0o600, true)?;
    if meta.len() > 256 {
        return Err(Code::PermissionDenied);
    }
    let mut bytes = Vec::new();
    file.take(257).read_to_end(&mut bytes).map_err(io_code)?;
    if bytes.len() > 256 {
        return Err(Code::PermissionDenied);
    }
    let text = String::from_utf8(bytes).map_err(|_| Code::PermissionDenied)?;
    let mut lines = text.lines();
    if lines.next() != Some(MARKER_HEADER) {
        return Err(Code::PermissionDenied);
    }
    let bytes = lines
        .next()
        .ok_or(Code::PermissionDenied)?
        .parse::<u64>()
        .map_err(|_| Code::PermissionDenied)?;
    let ready = match lines.next() {
        Some("ready") => true,
        Some("initializing") => false,
        _ => return Err(Code::PermissionDenied),
    };
    if lines.next().is_some() || bytes < MIN_RESERVE_BYTES {
        return Err(Code::PermissionDenied);
    }
    Ok(Some((bytes, ready)))
}

fn write_marker(path: &Path, reserve_bytes: u64, state: &str) -> Result<()> {
    let marker = suffix(path, ".paos-storage");
    let temp = suffix(path, ".paos-storage.tmp");
    if let Ok(meta) = fs::symlink_metadata(&temp) {
        validate_metadata(&temp, &meta, 0o600, true)?;
        fs::remove_file(&temp).map_err(io_code)?;
    }
    let mut options = OpenOptions::new();
    options.write(true).create_new(true).mode(0o600);
    let mut file = options.open(&temp).map_err(io_code)?;
    writeln!(file, "{MARKER_HEADER}\n{reserve_bytes}\n{state}").map_err(io_code)?;
    file.sync_all().map_err(io_code)?;
    drop(file);
    fs::rename(temp, marker).map_err(io_code)?;
    sync_parent(path)
}

fn create_reserve(path: &Path, reserve_bytes: u64) -> Result<()> {
    let reserve = suffix(path, ".paos-reserve");
    let staging = suffix(path, ".paos-reserve.tmp");
    if let Ok(meta) = fs::symlink_metadata(&staging) {
        validate_metadata(&staging, &meta, 0o600, true)?;
        fs::remove_file(&staging).map_err(io_code)?;
    }
    let mut options = OpenOptions::new();
    options.write(true).read(true).create_new(true).mode(0o600);
    let file = options.open(&staging).map_err(io_code)?;
    if fallocate(&file, FallocateFlags::empty(), 0, reserve_bytes as i64).is_err() {
        drop(file);
        let _ = fs::remove_file(&staging);
        return Err(Code::ResourceExhausted);
    }
    file.sync_all().map_err(io_code)?;
    drop(file);
    fs::rename(staging, reserve).map_err(io_code)?;
    sync_parent(path)
}

fn open_stable_lock(path: &Path) -> Result<File> {
    let mut options = OpenOptions::new();
    options
        .read(true)
        .write(true)
        .create(true)
        .mode(0o600)
        .custom_flags(OFlag::O_NOFOLLOW.bits());
    let file = options.open(path).map_err(io_code)?;
    let meta = file.metadata().map_err(io_code)?;
    validate_metadata(path, &meta, 0o600, true)?;
    let named = fs::symlink_metadata(path).map_err(io_code)?;
    validate_metadata(path, &named, 0o600, true)?;
    if named.dev() != meta.dev() || named.ino() != meta.ino() {
        return Err(Code::PermissionDenied);
    }
    Ok(file)
}

fn lock_exclusive(path: &Path, timeout: Duration) -> Result<Flock<File>> {
    let file = open_stable_lock(path)?;
    let deadline = Instant::now() + timeout;
    loop {
        match Flock::lock(
            file.try_clone().map_err(io_code)?,
            FlockArg::LockExclusiveNonblock,
        ) {
            Ok(lock) => return Ok(lock),
            Err((_file, error)) if error == Errno::EWOULDBLOCK || error == Errno::EAGAIN => {
                let remaining = deadline.saturating_duration_since(Instant::now());
                if remaining.is_zero() {
                    return Err(Code::Unavailable);
                }
                thread::sleep(STORAGE_LOCK_POLL.min(remaining));
            }
            Err((_file, _error)) => return Err(Code::Unavailable),
        }
    }
}

fn validate_database_file(path: &Path, private_mode: bool) -> Result<()> {
    let meta = fs::symlink_metadata(path).map_err(io_code)?;
    let parent = path.parent().ok_or(Code::InvalidArgument)?;
    let parent_meta = fs::metadata(parent).map_err(io_code)?;
    if !meta.file_type().is_file() || meta.nlink() != 1 || meta.uid() != geteuid().as_raw() {
        return Err(Code::PermissionDenied);
    }
    if meta.dev() != parent_meta.dev() {
        return Err(Code::Unsupported);
    }
    if private_mode && meta.mode() & 0o7777 != 0o600 {
        return Err(Code::PermissionDenied);
    }
    Ok(())
}

fn validate_regular_file(path: &Path, mode: u32, same_device: bool) -> Result<()> {
    let meta = fs::symlink_metadata(path).map_err(io_code)?;
    validate_metadata(path, &meta, mode, same_device)
}

fn validate_metadata(path: &Path, meta: &fs::Metadata, mode: u32, same_device: bool) -> Result<()> {
    let parent = path.parent().ok_or(Code::InvalidArgument)?;
    let parent_meta = fs::symlink_metadata(parent).map_err(io_code)?;
    if !meta.file_type().is_file()
        || meta.uid() != geteuid().as_raw()
        || meta.nlink() != 1
        || meta.mode() & 0o7777 != mode
        || (same_device && meta.dev() != parent_meta.dev())
    {
        return Err(Code::PermissionDenied);
    }
    Ok(())
}

fn validate_private_directory(path: &Path) -> Result<()> {
    let meta = fs::symlink_metadata(path).map_err(io_code)?;
    if !meta.file_type().is_dir()
        || meta.uid() != geteuid().as_raw()
        || meta.mode() & 0o7777 != 0o700
    {
        return Err(Code::PermissionDenied);
    }
    Ok(())
}

fn ensure_ext4(path: &Path) -> Result<()> {
    let fs = statfs(path).map_err(|_| Code::Unsupported)?;
    if fs.filesystem_type().0 as u64 == EXT4_SUPER_MAGIC {
        Ok(())
    } else {
        Err(Code::Unsupported)
    }
}

fn device(path: &Path) -> Result<u64> {
    Ok(fs::metadata(path).map_err(io_code)?.dev())
}

fn normalized_database_path(path: &Path) -> Result<PathBuf> {
    let absolute = if path.is_absolute() {
        path.to_path_buf()
    } else {
        std::env::current_dir().map_err(io_code)?.join(path)
    };
    let parent = absolute
        .parent()
        .filter(|parent| parent.is_absolute())
        .ok_or(Code::InvalidArgument)?;
    let name = absolute.file_name().ok_or(Code::InvalidArgument)?;
    Ok(fs::canonicalize(parent).map_err(io_code)?.join(name))
}

fn suffix(path: &Path, suffix: &str) -> PathBuf {
    let mut value = path.as_os_str().to_os_string();
    value.push(suffix);
    PathBuf::from(value)
}

fn path_exists(path: &Path) -> Result<bool> {
    match fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(io_code(error)),
    }
}

fn sync_parent(path: &Path) -> Result<()> {
    File::open(path.parent().ok_or(Code::InvalidArgument)?)
        .and_then(|directory| directory.sync_all())
        .map_err(io_code)
}

fn current_time() -> Result<i64> {
    let seconds = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| Code::Internal)?
        .as_secs();
    i64::try_from(seconds).map_err(|_| Code::Internal)
}

// The sidecar stays degraded until this transaction durably contains every
// recovery record. Keep the receipt, generation, profile and audit indivisible.
fn write_recovery_rows(
    tx: &rusqlite::Transaction<'_>,
    recovery_id: &str,
    next_generation: i64,
    reserve_bytes: u64,
    timestamp: i64,
) -> Result<Value> {
    let receipt = json!({
        "mode": "LOCAL_SIMULATION_ONLY",
        "storage": PROFILE_V2,
        "status": "recovered",
        "generation": next_generation,
        "recovery_id": recovery_id,
        "reserve_bytes": reserve_bytes,
    });
    let receipt_text = serde_json::to_string(&receipt).map_err(|_| Code::Internal)?;
    require_one(tx.execute(
        "INSERT INTO storage_recovery_receipts(generation,recovery_id,reserve_bytes,receipt_json,timestamp)
         VALUES (?1,?2,?3,?4,?5)",
        params![next_generation, recovery_id, reserve_bytes as i64, receipt_text, timestamp],
    ))?;
    require_one(tx.execute(
        "UPDATE metadata SET value=?1 WHERE key='storage.reserve_bytes'",
        [reserve_bytes.to_string()],
    ))?;
    require_one(tx.execute(
        "UPDATE metadata SET value=?1 WHERE key='storage.mode'",
        [PROFILE_V2],
    ))?;
    require_one(tx.execute(
        "INSERT INTO metadata(key,value) VALUES('storage.write_intent',?1)
         ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        [WRITE_INTENT_CLEAN],
    ))?;
    require_one(tx.execute(
        "UPDATE metadata SET value='0' WHERE key='storage.degraded'",
        [],
    ))?;
    require_one(tx.execute(
        "UPDATE metadata SET value=?1 WHERE key='storage.generation'",
        [next_generation.to_string()],
    ))?;
    require_one(tx.execute(
        "INSERT INTO audit(timestamp,actor_id,domain_id,request_id,action,outcome)
         VALUES (?1,?2,?3,?4,'storage.recover','ALLOW')",
        params![timestamp, ACTOR, DOMAIN, format!("storage:{recovery_id}")],
    ))?;
    set_application_id(tx)?;
    Ok(receipt)
}

fn valid_recovery_id(value: &str) -> bool {
    (1..=96).contains(&value.len())
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b":._-".contains(&byte))
}

fn decode_recovery_receipt(
    receipt_text: &str,
    recovery_id: &str,
    generation: i64,
    reserve_bytes: u64,
) -> Result<Value> {
    #[derive(serde::Deserialize, serde::Serialize)]
    #[serde(deny_unknown_fields)]
    struct RecoveryReceipt {
        mode: String,
        storage: String,
        status: String,
        recovery_id: String,
        generation: i64,
        reserve_bytes: u64,
    }

    let receipt: RecoveryReceipt =
        serde_json::from_str(receipt_text).map_err(|_| Code::Internal)?;
    if receipt.mode != "LOCAL_SIMULATION_ONLY"
        || (receipt.storage != PROFILE_V1 && receipt.storage != PROFILE_V2)
        || receipt.status != "recovered"
        || receipt.recovery_id != recovery_id
        || receipt.generation != generation
        || receipt.reserve_bytes != reserve_bytes
    {
        return Err(Code::Internal);
    }
    serde_json::to_value(receipt).map_err(|_| Code::Internal)
}

#[cfg(test)]
pub(super) fn crash_at(point: &str) {
    if std::env::var("PAOS_STORAGE_CRASH_AT").as_deref() == Ok(point) {
        if std::env::var("PAOS_STORAGE_CRASH_HOLD").as_deref() == Ok("1") {
            println!("\nPAOS_STORAGE_CRASH_CUT_READY {point}");
            let _ = std::io::stdout().flush();
            // The QEMU host stops this disposable guest after observing the
            // marker. Keep the writer alive so the cut lands at this exact
            // point instead of letting PID 1 finish the boot first.
            std::thread::sleep(std::time::Duration::from_secs(130));
        }
        std::process::abort();
    }
}

#[cfg(not(test))]
fn crash_at(_point: &str) {}

fn io_code(error: std::io::Error) -> Code {
    match error.kind() {
        std::io::ErrorKind::NotFound => Code::NotFound,
        std::io::ErrorKind::PermissionDenied => Code::PermissionDenied,
        std::io::ErrorKind::AlreadyExists => Code::Conflict,
        std::io::ErrorKind::StorageFull => Code::ResourceExhausted,
        _ => Code::Unsupported,
    }
}

fn map_sqlite(error: rusqlite::Error) -> Code {
    if error.sqlite_error_code() == Some(rusqlite::ErrorCode::DiskFull) {
        note_disk_full();
        Code::ResourceExhausted
    } else {
        Code::Internal
    }
}

#[cfg(test)]
mod tests {
    use super::{lock_exclusive, open_stable_lock, path_exists, STORAGE_LOCK_WAIT};
    use nix::fcntl::{Flock, FlockArg};
    use paos_types::Code;
    use std::fs::{self, File};
    use std::os::unix::fs::PermissionsExt;
    use std::path::PathBuf;
    use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

    fn in_memory_profile() -> rusqlite::Connection {
        let db = rusqlite::Connection::open_in_memory().unwrap();
        db.execute_batch(crate::SCHEMA).unwrap();
        db.execute_batch(
            "INSERT INTO metadata VALUES
            ('storage.mode','ext4-reserve-v2'),('storage.reserve_bytes','65536'),
            ('storage.degraded','0'),('storage.generation','4'),('storage.write_intent','active');",
        )
        .unwrap();
        db
    }

    #[test]
    fn skipped_degradation_records_cannot_partially_advance_the_profile() {
        let db = in_memory_profile();
        for target in [
            "UPDATE ON metadata WHEN NEW.key='storage.mode'",
            "UPDATE ON metadata WHEN NEW.key='storage.reserve_bytes'",
            "UPDATE ON metadata WHEN NEW.key='storage.degraded'",
            "UPDATE ON metadata WHEN NEW.key='storage.generation'",
            "INSERT ON audit WHEN NEW.action='storage.degraded'",
        ] {
            db.execute_batch(&format!(
                "CREATE TRIGGER skip_row BEFORE {target} BEGIN SELECT RAISE(IGNORE); END;"
            ))
            .unwrap();
            assert_eq!(
                super::Store::mark_degraded_in_database(&db, Some(131072)),
                Err(Code::Internal),
                "{target}"
            );
            assert_eq!(
                super::profile_metadata(&db).unwrap(),
                Some((65536, false, 4))
            );
            assert!(super::write_intent_active(&db).unwrap());
            let count: i64 = db
                .query_row("SELECT count(*) FROM audit", [], |r| r.get(0))
                .unwrap();
            assert_eq!(count, 0);
            db.execute_batch("DROP TRIGGER skip_row").unwrap();
        }
        for _ in 0..2 {
            super::Store::mark_degraded_in_database(&db, Some(131072)).unwrap();
            assert_eq!(
                super::profile_metadata(&db).unwrap(),
                Some((131072, true, 5))
            );
        }
        let count: i64 = db
            .query_row("SELECT count(*) FROM audit", [], |r| r.get(0))
            .unwrap();
        assert_eq!(count, 1);
    }

    #[test]
    fn skipped_recovery_records_keep_the_store_degraded_and_retryable() {
        let mut db = in_memory_profile();
        super::Store::mark_degraded_in_database(&db, None).unwrap();
        let recover = |db: &mut rusqlite::Connection| -> paos_types::Result<serde_json::Value> {
            let tx = super::TrackedTransaction::new(
                db.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)
                    .map_err(super::map_sqlite)?,
            );
            let receipt = super::write_recovery_rows(&tx, "retry", 6, 131072, 100)?;
            tx.commit().map_err(super::map_sqlite)?;
            Ok(receipt)
        };
        for target in [
            "INSERT ON storage_recovery_receipts",
            "UPDATE ON metadata WHEN NEW.key='storage.reserve_bytes'",
            "UPDATE ON metadata WHEN NEW.key='storage.mode'",
            "UPDATE ON metadata WHEN NEW.key='storage.write_intent'",
            "UPDATE ON metadata WHEN NEW.key='storage.degraded'",
            "UPDATE ON metadata WHEN NEW.key='storage.generation'",
            "INSERT ON audit WHEN NEW.action='storage.recover'",
        ] {
            db.execute_batch(&format!(
                "CREATE TRIGGER skip_row BEFORE {target} BEGIN SELECT RAISE(IGNORE); END;"
            ))
            .unwrap();
            assert_eq!(recover(&mut db), Err(Code::Internal), "{target}");
            assert_eq!(
                super::profile_metadata(&db).unwrap(),
                Some((65536, true, 5))
            );
            assert!(super::write_intent_active(&db).unwrap());
            let intact: bool = db
                .query_row(
                    "SELECT NOT EXISTS(SELECT 1 FROM storage_recovery_receipts)
                 AND NOT EXISTS(SELECT 1 FROM audit WHERE action='storage.recover')",
                    [],
                    |r| r.get(0),
                )
                .unwrap();
            assert!(intact);
            db.execute_batch("DROP TRIGGER skip_row").unwrap();
        }
        let receipt = recover(&mut db).unwrap();
        assert_eq!(
            super::profile_metadata(&db).unwrap(),
            Some((131072, false, 6))
        );
        assert!(!super::write_intent_active(&db).unwrap());
        let saved: String = db
            .query_row(
                "SELECT receipt_json FROM storage_recovery_receipts
             WHERE recovery_id='retry' AND generation=6
             AND (SELECT count(*) FROM audit WHERE action='storage.recover' AND outcome='ALLOW')=1",
                [],
                |r| r.get(0),
            )
            .unwrap();
        assert_eq!(
            super::decode_recovery_receipt(&saved, "retry", 6, 131072).unwrap(),
            receipt
        );
    }

    struct Scratch(PathBuf);

    impl Scratch {
        fn new() -> Self {
            let timestamp = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
            let path = std::env::temp_dir().join(format!(
                "paos-path-exists-{}-{}",
                std::process::id(),
                timestamp.as_nanos()
            ));
            fs::create_dir(&path).unwrap();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o700)).unwrap();
            Self(path)
        }
    }

    impl Drop for Scratch {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn path_exists_only_treats_not_found_as_absent() {
        let scratch = Scratch::new();

        assert_eq!(path_exists(&scratch.0.join("missing-marker")), Ok(false));

        let not_a_directory = scratch.0.join("not-a-directory");
        File::create(&not_a_directory).unwrap();
        assert_eq!(
            path_exists(&not_a_directory.join(".paos-degraded")),
            Err(Code::Unsupported)
        );
    }

    #[test]
    fn exclusive_storage_lock_wait_is_bounded_and_retryable() {
        let scratch = Scratch::new();
        let path = scratch.0.join("pilot.db.paos-lock");
        let held = Flock::lock(open_stable_lock(&path).unwrap(), FlockArg::LockExclusive).unwrap();

        let started = Instant::now();
        assert!(matches!(
            lock_exclusive(&path, STORAGE_LOCK_WAIT),
            Err(Code::Unavailable)
        ));
        assert!(
            started.elapsed() < Duration::from_secs(3),
            "lock contention must return before the local daemon deadline"
        );

        drop(held);
        assert!(lock_exclusive(&path, Duration::from_millis(50)).is_ok());
    }
}
