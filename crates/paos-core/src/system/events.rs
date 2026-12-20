//! Durable subscriptions: polling is at-least-once until explicit acknowledgment.
//! 持久订阅在确认前可重复读取；事件与产生它的写操作共同提交。
use super::{ensure, id, Error, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde::Deserialize;
use serde_json::{json, Value};

pub(super) const SCHEMA: &str = "
CREATE TABLE events(seq INTEGER PRIMARY KEY,kind TEXT NOT NULL,subject TEXT NOT NULL) STRICT;
CREATE TABLE subscribers(id TEXT PRIMARY KEY,acked INTEGER NOT NULL DEFAULT 0,
    delivered INTEGER NOT NULL DEFAULT 0,CHECK(acked>=0 AND acked<=delivered)) STRICT;
";
#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Command {
    Status {},
    Events { after: i64, limit: i64 },
    Subscribe { id: String },
    Poll { id: String, limit: i64 },
    Ack { id: String, seq: i64 },
}
fn page(db: &Connection, after: i64, limit: i64) -> Result<(Value, i64)> {
    ensure(after >= 0 && (1..=100).contains(&limit))?;
    let mut stmt =
        db.prepare("SELECT seq,kind,subject FROM events WHERE seq>?1 ORDER BY seq LIMIT ?2")?;
    let mut rows = stmt.query(params![after, limit])?;
    let mut page = Vec::new();
    let mut end = after;
    while let Some(row) = rows.next()? {
        end = row.get(0)?;
        page.push(
            json!({"seq":end,"kind":row.get::<_,String>(1)?,"subject":row.get::<_,String>(2)?}),
        );
    }
    Ok((json!({"events":page}), end))
}
pub(super) fn apply(db: &Connection, cmd: Command) -> Result<Value> {
    match cmd {
        Command::Status {} => {
            let mut status = json!({});
            for table in ["tasks", "services", "principals", "events", "accounts"] {
                let count: i64 =
                    db.query_row(&format!("SELECT COUNT(*) FROM {table}"), [], |row| {
                        row.get(0)
                    })?;
                status[table] = json!(count);
            }
            return Ok(status);
        }
        Command::Events { after, limit } => return Ok(page(db, after, limit)?.0),
        Command::Subscribe { id: key } => {
            id(&key)?;
            if db.execute("INSERT INTO subscribers(id) VALUES(?1)", [key])? != 1 {
                return Err(Error::Corrupt);
            }
        }
        Command::Poll { id: key, limit } => {
            id(&key)?;
            let after = db
                .query_row("SELECT acked FROM subscribers WHERE id=?1", [&key], |r| {
                    r.get(0)
                })
                .optional()?
                .ok_or(Error::Missing)?;
            let (out, end) = page(db, after, limit)?;
            if db.execute(
                "UPDATE subscribers SET delivered=max(delivered,?1) WHERE id=?2",
                params![end, key],
            )? != 1
            {
                return Err(Error::Corrupt);
            }
            return Ok(out);
        }
        Command::Ack { id: key, seq } => {
            id(&key)?;
            if db.execute(
                "UPDATE subscribers SET acked=?1 WHERE id=?2 AND acked<?1 AND delivered>=?1",
                params![seq, key],
            )? != 1
            {
                return Err(Error::Conflict);
            }
        }
    }
    Ok(json!({}))
}
