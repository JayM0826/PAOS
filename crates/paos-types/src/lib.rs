//! Narrow local pilot types, not complete v0.2 wire DTOs.
#![forbid(unsafe_code)]

use serde::{Deserialize, Serialize};
use std::fmt;

pub const DOMAIN: &str = "domain:demo";
pub const ISSUER: &str = "principal:demo-operator";
pub const ACTOR: &str = "principal:demo-agent";
pub const PROVIDER: &str = "principal:mock-sensor";
pub const CAPABILITY: &str = "cap:mock-temperature";
pub const VERSION: &str = "1.0.0";
pub const TASK: &str = "task:demo";
pub const CONTRACT: &str = include_str!("../../../spec/contract.json");

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum Code {
    InvalidArgument,
    Unauthenticated,
    PermissionDenied,
    Revoked,
    Expired,
    StaleEpoch,
    NotFound,
    Unsupported,
    Unavailable,
    VersionMismatch,
    ResourceExhausted,
    Conflict,
    Internal,
}

impl Code {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::InvalidArgument => "INVALID_ARGUMENT",
            Self::Unauthenticated => "UNAUTHENTICATED",
            Self::PermissionDenied => "PERMISSION_DENIED",
            Self::Revoked => "REVOKED",
            Self::Expired => "EXPIRED",
            Self::StaleEpoch => "STALE_EPOCH",
            Self::NotFound => "NOT_FOUND",
            Self::Unsupported => "UNSUPPORTED",
            Self::Unavailable => "UNAVAILABLE",
            Self::VersionMismatch => "VERSION_MISMATCH",
            Self::ResourceExhausted => "RESOURCE_EXHAUSTED",
            Self::Conflict => "CONFLICT",
            Self::Internal => "INTERNAL",
        }
    }
}

impl fmt::Display for Code {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}
impl std::error::Error for Code {}

pub type Result<T> = std::result::Result<T, Code>;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub id: String,
    pub domain_id: String,
    pub actor_id: String,
    pub grant_id: String,
    pub capability_id: String,
    pub capability_version: String,
    pub task_id: String,
    pub unit: String,
}

impl Request {
    pub fn demo(id: &str, grant_id: &str) -> Self {
        Self {
            id: id.into(),
            domain_id: DOMAIN.into(),
            actor_id: ACTOR.into(),
            grant_id: grant_id.into(),
            capability_id: CAPABILITY.into(),
            capability_version: VERSION.into(),
            task_id: TASK.into(),
            unit: "celsius".into(),
        }
    }
    pub fn validate(&self) -> Result<()> {
        for id in [
            &self.id,
            &self.domain_id,
            &self.actor_id,
            &self.grant_id,
            &self.capability_id,
            &self.task_id,
            &self.capability_version,
        ] {
            if !valid_id(id) {
                return Err(Code::InvalidArgument);
            }
        }
        if self.unit != "celsius" {
            return Err(Code::InvalidArgument);
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Grant {
    pub id: String,
    pub domain_id: String,
    pub issuer_id: String,
    pub subject_id: String,
    pub audience_id: String,
    pub capability_id: String,
    pub capability_version: String,
    pub task_id: String,
    pub epoch: i64,
    pub term: i64,
    pub not_before: i64,
    pub expires_at: i64,
    pub max_calls: i64,
    pub calls: i64,
    pub revoked: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Context {
    /// Derived from trusted local state, never from model-supplied request fields.
    pub authenticated_actor: String,
    pub domain_id: String,
    pub issuer_id: String,
    pub provider_id: String,
    pub capability_id: String,
    pub capability_version: String,
    pub task_id: String,
    pub epoch: i64,
    pub term: i64,
    pub now: i64,
    pub all_active: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Reading {
    pub temperature: f64,
    pub unit: String,
    pub simulated: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Receipt {
    pub invocation_id: String,
    pub run_id: String,
    pub result: Reading,
    pub replayed: bool,
}

pub fn valid_id(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 96
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b":._-".contains(&b))
}

/// Check the authoritative v0.2 transition table, not a second copy of it.
pub fn transition(machine: &str, from: &str, to: &str) -> Result<()> {
    let contract: serde_json::Value = serde_json::from_str(CONTRACT).map_err(|_| Code::Internal)?;
    let allowed = contract["state_machines"][machine][from]
        .as_array()
        .ok_or(Code::InvalidArgument)?;
    if allowed.iter().any(|s| s.as_str() == Some(to)) {
        Ok(())
    } else {
        Err(Code::Conflict)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn valid_and_invalid_ids() {
        assert!(valid_id("domain:demo"));
        for bad in ["", "../secret", "a b", "a/b", "a\n"] {
            assert!(!valid_id(bad));
        }
    }

    #[test]
    fn transitions_come_from_spec() {
        assert!(transition("run", "queued", "running").is_ok());
        assert_eq!(
            transition("run", "succeeded", "running"),
            Err(Code::Conflict)
        );
        assert!(transition("invocation", "pending", "succeeded").is_err());
    }
}
