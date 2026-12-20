//! General local Core, separate from the seeded pilot. One private domain per
//! database. The trusted Linux operator authenticates callers outside this API.
//! 通用本地核心使用独立空库。每库一个域，调用方由受信 Linux 操作者在接口之外认证。
mod events;
pub mod host;
mod ledger;
mod registry;
mod scheduler;
mod tasks;
#[cfg(test)]
mod tests;
pub use scheduler::{drain, drain_bound, Step};

use rusqlite::{Connection, OpenFlags, TransactionBehavior};
use serde::Deserialize;
use serde_json::Value;
use std::fs::{self, OpenOptions};
use std::os::unix::fs::{FileExt, MetadataExt, OpenOptionsExt};
use std::path::Path;
use std::time::Duration;

pub const MAX_REQUEST: usize = 16 * 1024;
pub type Result<T> = std::result::Result<T, Error>;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Denied,
    Invalid,
    Conflict,
    Missing,
    Exhausted,
    Corrupt,
    Sql,
}
impl Error {
    pub fn code(self) -> &'static str {
        match self {
            Self::Denied => "denied",
            Self::Invalid => "invalid",
            Self::Conflict => "conflict",
            Self::Missing => "missing",
            Self::Exhausted => "exhausted",
            Self::Corrupt => "corrupt",
            Self::Sql => "sql",
        }
    }
}
impl From<rusqlite::Error> for Error {
    fn from(e: rusqlite::Error) -> Self {
        use rusqlite::ErrorCode::*;
        match e.sqlite_error_code() {
            Some(ConstraintViolation | DatabaseBusy | DatabaseLocked) => Self::Conflict,
            Some(DiskFull) => Self::Exhausted,
            Some(DatabaseCorrupt | NotADatabase) => Self::Corrupt,
            _ => Self::Sql,
        }
    }
}
fn ensure(condition: bool) -> Result<()> {
    condition.then_some(()).ok_or(Error::Invalid)
}
fn id(value: &str) -> Result<()> {
    ensure(
        (1..=96).contains(&value.len())
            && value
                .bytes()
                .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'.' | b'_' | b':' | b'-')),
    )
}
fn emit(db: &Connection, kind: &str, subject: &str) -> Result<()> {
    id(kind)?;
    id(subject)?;
    if db.execute(
        "INSERT INTO events(kind,subject) VALUES(?1,?2)",
        [kind, subject],
    )? != 1
    {
        return Err(Error::Corrupt);
    }
    Ok(())
}

#[derive(Deserialize)]
#[serde(untagged)]
enum Request {
    Registry(registry::Command),
    Task(tasks::Command),
    Ledger(ledger::Command),
    Journal(events::Command),
}

fn private(path: &Path, file: bool) -> Result<()> {
    let info = path.symlink_metadata().map_err(|_| Error::Missing)?;
    let good = if file {
        info.is_file() && info.nlink() == 1 && info.mode() & 0o7777 == 0o600
    } else {
        info.is_dir() && info.mode() & 0o7777 == 0o700
    };
    if !good || info.uid() != nix::unistd::geteuid().as_raw() {
        return Err(Error::Denied);
    }
    Ok(())
}

// Closing any raw fd for the inode can release another SQLite connection's
// process-wide POSIX locks. Preflight only before the first live connection.
// 同进程关闭同一文件的裸描述符会释放 SQLite 记录锁，仅首个连接可直接读取文件头。
type Inode = (u64, u64);
static OPEN: std::sync::Mutex<std::collections::BTreeMap<Inode, usize>> =
    std::sync::Mutex::new(std::collections::BTreeMap::new());
struct Lease(Inode);
impl Drop for Lease {
    fn drop(&mut self) {
        let mut live = OPEN.lock().unwrap_or_else(|e| e.into_inner());
        if let Some(count) = live.get_mut(&self.0) {
            *count -= 1;
            if *count == 0 {
                live.remove(&self.0);
            }
        }
    }
}
fn connect(path: &Path, new: bool, read_only: bool) -> Result<(Connection, Lease)> {
    let dir = path.parent().ok_or(Error::Invalid)?;
    ensure(
        path.is_absolute()
            && path.file_name().is_some()
            && dir.canonicalize().map_err(|_| Error::Missing)?.as_os_str() == dir.as_os_str(),
    )?;
    private(dir, false)?;
    // Never attach orphaned journal files to a new store. An existing rollback
    // journal may be needed by SQLite to recover an interrupted transaction.
    // 新库不得承接残留日志。已有库可由 SQLite 回放中断的回滚日志。
    for suffix in ["-wal", "-shm", "-journal"] {
        let mut candidate = path.as_os_str().to_owned();
        candidate.push(suffix);
        let other = Path::new(&candidate);
        match fs::symlink_metadata(other) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => continue,
            Err(_) => return Err(Error::Denied),
            Ok(_) if new || suffix != "-journal" => return Err(Error::Corrupt),
            Ok(_) => match private(other, true) {
                Ok(()) | Err(Error::Missing) => (),
                Err(e) => return Err(e),
            },
        }
    }
    let mut live = OPEN.lock().map_err(|_| Error::Corrupt)?;
    if new {
        OpenOptions::new()
            .create_new(true)
            .mode(0o600)
            .write(true)
            .open(path)
            .map_err(|_| Error::Conflict)?;
    }
    private(path, true)?;
    let meta = path.symlink_metadata().map_err(|_| Error::Missing)?;
    let key = (meta.dev(), meta.ino());
    if !new && !live.contains_key(&key) {
        // Reject WAL before opening the DB, including after a clean checkpoint.
        // 打开前识别 WAL 格式，避免恢复读取产生额外文件。
        let mut header = [0; 20];
        let file = fs::File::open(path).map_err(|_| Error::Denied)?;
        file.read_exact_at(&mut header, 0)
            .map_err(|_| Error::Corrupt)?;
        if &header[..16] != b"SQLite format 3\0" || header[18..20] != [1, 1] {
            return Err(Error::Corrupt);
        }
    }
    *live.entry(key).or_default() += 1;
    let lease = Lease(key);
    drop(live);
    let flags = if read_only {
        OpenFlags::SQLITE_OPEN_READ_ONLY
    } else {
        OpenFlags::SQLITE_OPEN_READ_WRITE
    };
    let db = Connection::open_with_flags(path, flags | OpenFlags::SQLITE_OPEN_NOFOLLOW)?;
    configure(&db, read_only)?;
    Ok((db, lease))
}

fn configure(db: &Connection, read_only: bool) -> Result<()> {
    db.busy_timeout(Duration::from_secs(3))?;
    db.execute_batch(
        "PRAGMA trusted_schema=OFF; PRAGMA foreign_keys=ON; PRAGMA temp_store=MEMORY;",
    )?;
    if read_only {
        db.execute_batch("PRAGMA query_only=ON;")?;
    } else {
        // DELETE mode must persist the removal of the rollback journal before
        // acknowledging a commit. 恢复盘只读挂载前必须持久化回滚日志的删除。
        db.execute_batch("PRAGMA synchronous=EXTRA;")?;
        if db.query_row("PRAGMA synchronous", [], |row| row.get::<_, i64>(0))? != 3 {
            return Err(Error::Corrupt);
        }
    }
    Ok(())
}

pub struct System {
    db: Connection,
    // Drop SQLite before unregistering the inode. 先关库，后注销。
    _lease: Option<Lease>,
    read_only: bool,
}

impl System {
    pub fn create(path: &Path) -> Result<Self> {
        Self::create_bound(path, "local")
    }
    pub fn create_bound(path: &Path, owner: &str) -> Result<Self> {
        id(owner)?;
        let (db, lease) = connect(path, true, false)?;
        Self::initialize(db, owner, Some(lease))
    }
    #[cfg(test)]
    fn memory() -> Result<Self> {
        let db = Connection::open_in_memory()?;
        configure(&db, false)?;
        Self::initialize(db, "local", None)
    }
    fn initialize(mut db: Connection, owner: &str, lease: Option<Lease>) -> Result<Self> {
        let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        tx.execute_batch("CREATE TABLE core_meta(version INTEGER PRIMARY KEY CHECK(version=1),owner TEXT NOT NULL) STRICT;")?;
        tx.execute("INSERT INTO core_meta VALUES(1,?1)", [owner])?;
        for schema in [
            events::SCHEMA,
            registry::SCHEMA,
            tasks::SCHEMA,
            ledger::SCHEMA,
        ] {
            tx.execute_batch(schema)?;
        }
        tx.commit()?;
        Ok(Self {
            db,
            _lease: lease,
            read_only: false,
        })
    }
    pub fn open(path: &Path, read_only: bool) -> Result<Self> {
        Self::open_bound(path, read_only, "local")
    }
    pub fn open_bound(path: &Path, read_only: bool, owner: &str) -> Result<Self> {
        id(owner)?;
        let (db, lease) = connect(path, false, read_only)?;
        let valid: bool = db.query_row(
            "SELECT count(*)=1 AND min(version)=1 AND min(owner)=?1 FROM core_meta",
            [owner],
            |row| row.get(0),
        )?;
        if !valid {
            return Err(Error::Denied);
        }
        let mode: String = db.query_row("PRAGMA journal_mode", [], |row| row.get(0))?;
        if mode != "delete" {
            return Err(Error::Corrupt);
        }
        Ok(Self {
            db,
            _lease: Some(lease),
            read_only,
        })
    }
    pub fn execute_json(&mut self, line: &str) -> Result<Value> {
        ensure(line.len() <= MAX_REQUEST)?;
        let request: Request = serde_json::from_str(line).map_err(|_| Error::Invalid)?;
        let read = matches!(
            &request,
            Request::Registry(registry::Command::ListServices { .. })
                | Request::Task(tasks::Command::Check { .. } | tasks::Command::Inspect { .. })
                | Request::Ledger(ledger::Command::Balance { .. } | ledger::Command::Hold { .. })
                | Request::Journal(events::Command::Events { .. } | events::Command::Status { .. })
        );
        if !read && self.read_only {
            return Err(Error::Denied);
        }
        let tx = self.db.transaction_with_behavior(if read {
            TransactionBehavior::Deferred
        } else {
            TransactionBehavior::Immediate
        })?;
        let value = match request {
            Request::Registry(cmd) => registry::apply(&tx, cmd)?,
            Request::Task(cmd) => tasks::apply(&tx, cmd)?,
            Request::Ledger(cmd) => ledger::apply(&tx, cmd)?,
            Request::Journal(cmd) => events::apply(&tx, cmd)?,
        };
        if tx.is_autocommit() {
            return Err(Error::Corrupt);
        }
        tx.commit()?;
        Ok(value)
    }
    pub fn claim_next(&mut self) -> Result<Option<(String, Value)>> {
        if self.read_only {
            return Err(Error::Denied);
        }
        let tx = self
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let Some(id) = tasks::next_ready(&tx)? else {
            return Ok(None);
        };
        let value = tasks::apply(&tx, tasks::Command::Claim { id: id.clone() })?;
        tx.commit()?;
        Ok(Some((id, value)))
    }
}
