//! Storage-reserve profile is currently implemented only for Linux ext4.
use paos_types::{Code, Result};
use rusqlite::Connection;
use serde_json::{json, Value};
use std::path::{Path, PathBuf};

pub const MIN_RESERVE_BYTES: u64 = 64 * 1024;
pub const RECOVERY_HEADROOM_BYTES: u64 = 1024 * 1024;

#[derive(Clone, Debug)]
pub struct Store {
    path: PathBuf,
}

pub struct Admission;

impl Store {
    pub fn open(path: impl AsRef<Path>) -> Result<Self> {
        Ok(Self {
            path: path.as_ref().to_path_buf(),
        })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }
    pub fn is_protected(&self) -> bool {
        false
    }
    pub fn validate_environment(&self) -> Result<()> {
        Ok(())
    }
    pub fn acquire(&self, _expected_bytes: Option<u64>) -> Result<Admission> {
        Ok(Admission)
    }
    pub fn begin_enable(_path: impl AsRef<Path>, _reserve_bytes: u64) -> Result<(Self, Admission)> {
        Err(Code::Unsupported)
    }
    pub fn finish_enable(&self, _reserve_bytes: u64) -> Result<()> {
        Err(Code::Unsupported)
    }
    pub fn files_healthy(&self, _expected_bytes: Option<u64>) -> Result<bool> {
        Ok(false)
    }
    pub fn reserve_complete(&self, _expected_bytes: u64) -> Result<bool> {
        Ok(false)
    }
    pub fn ensure_degraded_marker(&self) -> Result<()> {
        Err(Code::Unsupported)
    }
    pub fn clear_degraded_marker(&self) -> Result<()> {
        Err(Code::Unsupported)
    }
    pub fn prepare_recovery_files(&self, _recovery_id: &str, _reserve_bytes: u64) -> Result<bool> {
        Err(Code::Unsupported)
    }
    pub fn recover(
        &self,
        _conn: &mut Connection,
        _recovery_id: &str,
        _reserve_bytes: u64,
        _recovery_pending: bool,
    ) -> Result<Value> {
        Err(Code::Unsupported)
    }
    pub fn acquire_recovery_lock(&self) -> Result<Admission> {
        Err(Code::Unsupported)
    }
    pub fn upgrade_profile_v1(&self) -> Result<()> {
        Err(Code::Unsupported)
    }
    pub fn mark_degraded_in_database(
        _conn: &Connection,
        _reserve_bytes: Option<u64>,
    ) -> Result<()> {
        Err(Code::Unsupported)
    }
}

pub fn note_disk_full() {}
pub fn disk_full_seen() -> bool {
    false
}
pub(crate) fn take_write_intent_for_transaction() -> bool {
    false
}
pub(crate) fn restore_write_intent_after_rollback() {}
pub fn set_application_id(_conn: &Connection) -> Result<()> {
    Err(Code::Unsupported)
}
pub fn profile_metadata(_conn: &Connection) -> Result<Option<(u64, bool, i64)>> {
    Ok(None)
}
pub fn profile_v2(_conn: &Connection) -> Result<bool> {
    Ok(true)
}
pub fn write_intent_active(_conn: &Connection) -> Result<bool> {
    Ok(false)
}
pub fn storage_status(_conn: &Connection, _store: &Store) -> Result<Value> {
    Ok(json!({"mode":"disabled"}))
}
