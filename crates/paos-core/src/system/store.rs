//! Versioned, operator-owned stores. Never recreate or upgrade implicitly.
//! 由操作者管理的版本化存储。禁止自动重建或升级。
use super::{emit, events, identity, ledger, registry, restart, tasks, Error, Result};
use rusqlite::Connection;
use serde::Deserialize;
use serde_json::{json, Value};

const V1: &str = "CREATE TABLE core_meta(version INTEGER PRIMARY KEY CHECK(version=1),owner TEXT NOT NULL) STRICT;";
const V2: &str = "CREATE TABLE core_meta(version INTEGER PRIMARY KEY CHECK(version=2),owner TEXT NOT NULL,archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))) STRICT;";

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Command {
    StoreInfo {},
    RecoverInterrupted {},
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) struct Info {
    pub version: i64,
    pub archived: bool,
}

impl Info {
    pub(super) const LIVE: Self = Self {
        version: 2,
        archived: false,
    };
    pub(super) fn as_json(self) -> Value {
        json!({"version": self.version, "archived":self.archived})
    }
}

pub(super) fn create(db: &Connection, owner: &str, version: i64) -> Result<()> {
    db.execute_batch(match version {
        1 => V1,
        2 => V2,
        _ => return Err(Error::Invalid),
    })?;
    db.execute(
        "INSERT INTO core_meta(version,owner) VALUES(?1,?2)",
        rusqlite::params![version, owner],
    )?;
    for sql in [
        events::SCHEMA,
        registry::SCHEMA,
        tasks::SCHEMA,
        ledger::SCHEMA,
    ] {
        db.execute_batch(sql)?;
    }
    if version == 2 {
        db.execute_batch(identity::SCHEMA)?;
    }
    Ok(())
}

// Compare SQLite's normalized DDL, including indexes, views and unexpected
// triggers. Use a fresh schema of the same version, independent of page layout.
// 比较 SQLite 实际记录的表、索引、视图及触发器定义，忽略物理页布局。
fn schema(db: &Connection) -> Result<Vec<(String, String, String, String)>> {
    let mut stmt=db.prepare("SELECT type,name,tbl_name,coalesce(sql,'') FROM sqlite_schema ORDER BY type,name LIMIT 128")?;
    let rows = stmt.query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)))?;
    Ok(rows.collect::<rusqlite::Result<Vec<_>>>()?)
}

pub(super) fn validate(db: &Connection, owner: &str) -> Result<Info> {
    let actual = schema(db)?;
    let version = match actual.iter().find(|(_, name, _, _)| name == "core_meta") {
        Some((_, _, _, sql)) if sql == V1.trim_end_matches(';') => 1,
        Some((_, _, _, sql)) if sql == V2.trim_end_matches(';') => 2,
        _ => return Err(Error::Corrupt),
    };
    let reference = Connection::open_in_memory()?;
    create(&reference, owner, version)?;
    if schema(&reference)? != actual
        || db.query_row("PRAGMA quick_check(1)", [], |r| r.get::<_, String>(0))? != "ok"
        || db.prepare("PRAGMA foreign_key_check")?.exists([])?
    {
        return Err(Error::Corrupt);
    }
    if !db.query_row(
        "SELECT count(*)=1 AND min(version)=? AND min(owner)=? FROM core_meta",
        rusqlite::params![version, owner],
        |r| r.get::<_, bool>(0),
    )? {
        return Err(Error::Denied);
    }
    let archived = version == 2
        && db.query_row("SELECT archived FROM core_meta", [], |r| {
            r.get::<_, bool>(0)
        })?;
    Ok(Info { version, archived })
}

// The caller stops old executors and holds an immediate transaction.
// 操作者先停旧执行器。库升级、撤权与未决处理共用一个立即事务。
pub(super) fn migrate(db: &Connection, owner: &str) -> Result<()> {
    if db.is_autocommit() || validate(db, owner)?.version != 1 {
        return Err(Error::Conflict);
    }
    restart::recover(db)?;
    db.execute_batch("DROP TABLE core_meta")?;
    db.execute_batch(V2)?;
    db.execute("INSERT INTO core_meta(version,owner) VALUES(2,?)", [owner])?;
    db.execute_batch(identity::SCHEMA)?;
    emit(db, "store.upgraded", owner)?;
    if validate(db, owner)? != Info::LIVE {
        return Err(Error::Corrupt);
    }
    Ok(())
}
