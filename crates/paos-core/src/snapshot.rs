use super::{
    check_pilot_version, db, open_pilot_read_only, status_counts, Core, DB_BUSY_TIMEOUT, DB_VERSION,
};
use paos_types::{Code, Result};
use rusqlite::{Connection, OpenFlags, TransactionBehavior};
use serde_json::{json, Value};
use std::fs::{self, DirBuilder, OpenOptions};
use std::io;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

const SNAPSHOT_VERSION: &str = "pilot-snapshot-1";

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
        snapshot_db(source.execute("VACUUM INTO ?1", [filename]))?;
        drop(source);

        // Convert the private staging copy to its inspection format before
        // publishing it. Every normal Core opener rejects this version.
        let copy = snapshot_db(Connection::open_with_flags(
            &staged,
            OpenFlags::SQLITE_OPEN_READ_WRITE,
        ))?;
        snapshot_db(copy.pragma_update(None, "synchronous", "FULL"))?;
        let changed = snapshot_db(copy.execute(
            "UPDATE metadata SET value=?1 WHERE key='version' AND value=?2",
            [SNAPSHOT_VERSION, DB_VERSION],
        ))?;
        if changed != 1 {
            return Err(Code::VersionMismatch);
        }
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
        fs::hard_link(&staged, destination).map_err(io_code)?;
        Ok(summary)
    }

    /// Read the format, SQLite integrity and committed counters without activation.
    pub fn inspect_snapshot(path: impl AsRef<Path>) -> Result<Value> {
        let mut conn = db(Connection::open_with_flags(
            path,
            OpenFlags::SQLITE_OPEN_READ_ONLY,
        ))?;
        db(conn.busy_timeout(DB_BUSY_TIMEOUT))?;
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        check_pilot_version(&tx, false, SNAPSHOT_VERSION)?;
        let integrity: String =
            db(tx.query_row("PRAGMA integrity_check(1)", [], |row| row.get(0)))?;
        if integrity != "ok" {
            return Err(Code::Internal);
        }
        let audit_watermark: i64 = db(tx.query_row(
            "SELECT coalesce(max(seq),0) FROM audit",
            [],
            |row| row.get(0),
        ))?;
        let status = status_counts(&tx)?;
        db(tx.commit())?;
        Ok(json!({
            "format": SNAPSHOT_VERSION,
            "source_format": DB_VERSION,
            "audit_watermark": audit_watermark,
            "integrity": integrity,
            "status": status,
        }))
    }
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
