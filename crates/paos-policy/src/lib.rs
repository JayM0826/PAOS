//! Deterministic authorization for one built-in, read-only local pilot capability.
//! The OS account running the CLI is the trusted operator; no remote auth exists.
#![forbid(unsafe_code)]

use paos_types::{Code, Context, Grant, Request, Result};

/// Check scope, identity, state and time before even looking up a saved result.
/// Quota is reserved in the same DB transaction as the new effect.
pub fn authorize(req: &Request, ctx: &Context, grant: &Grant) -> Result<()> {
    req.validate()?;
    if req.actor_id != ctx.authenticated_actor {
        return Err(Code::Unauthenticated);
    }
    if !ctx.all_active
        || req.domain_id != ctx.domain_id
        || req.domain_id != grant.domain_id
        || req.grant_id != grant.id
        || req.actor_id != grant.subject_id
        || grant.issuer_id != ctx.issuer_id
        || grant.audience_id != ctx.provider_id
        || req.capability_id != ctx.capability_id
        || req.capability_id != grant.capability_id
        || req.task_id != ctx.task_id
        || req.task_id != grant.task_id
    {
        return Err(Code::PermissionDenied);
    }
    if grant.revoked {
        return Err(Code::Revoked);
    }
    if req.capability_version != ctx.capability_version
        || req.capability_version != grant.capability_version
    {
        return Err(Code::VersionMismatch);
    }
    if grant.epoch != ctx.epoch || grant.term != ctx.term {
        return Err(Code::StaleEpoch);
    }
    if ctx.now < grant.not_before || ctx.now >= grant.expires_at {
        return Err(Code::Expired);
    }
    Ok(())
}

pub fn require_new_call(grant: &Grant) -> Result<()> {
    if grant.max_calls <= 0 || grant.calls < 0 || grant.calls >= grant.max_calls {
        Err(Code::ResourceExhausted)
    } else {
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;

    #[test]
    fn shared_policy_vectors() {
        let suite: Value = serde_json::from_str(include_str!(
            "../../../pilot/policy-vectors.json"
        ))
        .unwrap();
        for case in suite["cases"].as_array().unwrap() {
            let req: Request = serde_json::from_value(case["request"].clone()).unwrap();
            let ctx: Context = serde_json::from_value(case["context"].clone()).unwrap();
            let grant: Grant = serde_json::from_value(case["grant"].clone()).unwrap();
            let result = authorize(&req, &ctx, &grant).and_then(|_| {
                if case["new_call"].as_bool().unwrap() {
                    require_new_call(&grant)
                } else {
                    Ok(())
                }
            });
            let actual = result.err().map_or("ALLOW", Code::as_str);
            assert_eq!(
                actual,
                case["expected"].as_str().unwrap(),
                "case {}",
                case["id"]
            );
        }
    }
}
