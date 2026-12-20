//! The trusted operator supplies observations from an authenticated channel.
//! 受信操作者提交已认证通道的观测值。指纹本身不证明持有私钥。

use super::{emit, ensure, id, registry, Error, Result};
use rusqlite::{params, Connection, OptionalExtension};
use serde::Deserialize;
use serde_json::{json, Value};

// A fingerprint remains reserved after rotation or retirement, across both roles.
// 指纹轮换或主体退役后仍保留占用，用户和设备共用去重范围。
pub(super) const SCHEMA: &str = "
CREATE TABLE identity_history(
    principal TEXT NOT NULL REFERENCES principals(id),
    fingerprint TEXT PRIMARY KEY CHECK(
        length(CAST(fingerprint AS BLOB))=64 AND length(fingerprint)=64
        AND fingerprint NOT GLOB '*[^0-9a-f]*'),
    UNIQUE(principal,fingerprint)
) STRICT;
CREATE TABLE identities(
    principal TEXT PRIMARY KEY REFERENCES principals(id),
    epoch INTEGER NOT NULL CHECK(epoch>0),
    fingerprint TEXT NOT NULL,
    suspended INTEGER NOT NULL DEFAULT 0 CHECK(suspended IN (0,1)),
    FOREIGN KEY(principal,fingerprint) REFERENCES identity_history(principal,fingerprint)
) STRICT;
";

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Command {
    BindIdentity {
        id: String,
        fingerprint: String,
    },
    RotateIdentity {
        id: String,
        epoch: i64,
        fingerprint: String,
    },
    SuspendIdentity {
        id: String,
        epoch: i64,
    },
    ResumeIdentity {
        id: String,
        epoch: i64,
    },
    Identity {
        id: String,
    },
    VerifyIdentity {
        id: String,
        epoch: i64,
        fingerprint: String,
    },
}

fn valid(fingerprint: &str) -> bool {
    fingerprint.len() == 64
        && fingerprint
            .bytes()
            .all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

pub(super) fn verify(
    db: &Connection,
    principal: &str,
    epoch: i64,
    fingerprint: &str,
) -> Result<()> {
    id(principal)?;
    if !valid(fingerprint)
        || !db.query_row(
            "SELECT EXISTS(SELECT 1 FROM identities i JOIN principals p ON i.principal=p.id
         WHERE p.id=? AND p.active=1 AND i.suspended=0 AND i.epoch=? AND i.fingerprint=?)",
            params![principal, epoch, fingerprint],
            |row| row.get::<_, bool>(0),
        )?
    {
        return Err(Error::Denied);
    }
    Ok(())
}

fn inspect(db: &Connection, principal: &str) -> Result<Value> {
    id(principal)?;
    db.query_row(
        "SELECT p.kind,i.epoch,
          CASE WHEN p.active=0 THEN 'RETIRED' WHEN i.suspended=1 THEN 'SUSPENDED' ELSE 'ACTIVE' END
         FROM identities i JOIN principals p ON i.principal=p.id WHERE p.id=?",
        [principal],
        |row| {
            Ok(json!({
                "kind":row.get::<_,String>(0)?,
                "epoch":row.get::<_,i64>(1)?,
                "state":row.get::<_,String>(2)?
            }))
        },
    )
    .optional()?
    .ok_or(Error::Missing)
}

fn reserve(db: &Connection, principal: &str, fingerprint: &str) -> Result<()> {
    ensure(valid(fingerprint))?;
    registry::changed(db.execute(
        "INSERT INTO identity_history(principal,fingerprint)
         SELECT id,?2 FROM principals WHERE id=?1 AND active=1",
        [principal, fingerprint],
    )?)
}

pub(super) fn apply(db: &Connection, cmd: Command) -> Result<Value> {
    use Command::*;
    let suspend = matches!(&cmd, SuspendIdentity { .. });
    let (principal, event) = match cmd {
        Identity { id } => return inspect(db, &id),
        VerifyIdentity {
            id,
            epoch,
            fingerprint,
        } => {
            verify(db, &id, epoch, &fingerprint)?;
            return Ok(json!({}));
        }
        BindIdentity {
            id: principal,
            fingerprint,
        } => {
            id(&principal)?;
            reserve(db, &principal, &fingerprint)?;
            registry::changed(db.execute(
                "INSERT INTO identities(principal,epoch,fingerprint) VALUES(?,1,?)",
                [&principal, &fingerprint],
            )?)?;
            (principal, "bind_identity")
        }
        RotateIdentity {
            id: principal,
            epoch,
            fingerprint,
        } => {
            id(&principal)?;
            reserve(db, &principal, &fingerprint)?;
            registry::changed(db.execute(
                "UPDATE identities SET epoch=?1,fingerprint=?2
                 WHERE principal=?3 AND epoch=?4 AND suspended=0",
                params![
                    epoch.checked_add(1).ok_or(Error::Exhausted)?,
                    fingerprint,
                    principal,
                    epoch
                ],
            )?)?;
            (principal, "rotate_identity")
        }
        SuspendIdentity {
            id: principal,
            epoch,
        }
        | ResumeIdentity {
            id: principal,
            epoch,
        } => {
            id(&principal)?;
            registry::changed(db.execute(
                "UPDATE identities SET epoch=?1,suspended=?2
                 WHERE principal=?3 AND epoch=?4 AND suspended!=?2
                 AND EXISTS(SELECT 1 FROM principals WHERE id=?3 AND active=1)",
                params![
                    epoch.checked_add(1).ok_or(Error::Exhausted)?,
                    suspend,
                    principal,
                    epoch
                ],
            )?)?;
            if suspend {
                registry::stop_services(db, &principal)?;
            }
            (
                principal,
                if suspend {
                    "suspend_identity"
                } else {
                    "resume_identity"
                },
            )
        }
    };
    registry::revoke_principal(db, &principal)?;
    emit(db, event, &principal)?;
    Ok(json!({}))
}
