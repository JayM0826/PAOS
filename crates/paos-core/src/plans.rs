use super::{audit, db, history, require_demo_operator, require_one, Core, TrackedTransaction};
use paos_types::{valid_id, Code, Request, Result, DOMAIN, ISSUER};
use rusqlite::{params, Connection, OptionalExtension, TransactionBehavior};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::HashSet;
use std::path::Path;

pub const LOCAL_PLAN_FORMAT: &str = "paos-local-plan-1";
const MAX_UTC_SECONDS: i64 = 253_402_300_799;

#[derive(Deserialize, PartialEq, Eq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct LocalPlanStep {
    pub invocation_id: String,
    pub grant_id: String,
}

#[derive(Serialize)]
pub struct DuePlanCursor {
    pub not_before_utc: i64,
    pub plan_id: String,
}

pub struct DuePlanPage {
    pub plans: Vec<DuePlanCursor>,
    pub next_cursor: Option<DuePlanCursor>,
}

#[derive(Deserialize, Serialize)]
#[serde(untagged, deny_unknown_fields)]
enum SavedPlan {
    Active(Vec<LocalPlanStep>),
    Canceled {
        canceled_steps: Vec<LocalPlanStep>,
    },
    Scheduled {
        steps: Vec<LocalPlanStep>,
        not_before_utc: i64,
        canceled: bool,
    },
}

impl SavedPlan {
    fn steps(&self) -> &[LocalPlanStep] {
        match self {
            Self::Active(steps)
            | Self::Scheduled { steps, .. }
            | Self::Canceled {
                canceled_steps: steps,
            } => steps,
        }
    }

    fn is_canceled(&self) -> bool {
        matches!(
            self,
            Self::Canceled { .. } | Self::Scheduled { canceled: true, .. }
        )
    }

    fn not_before_utc(&self) -> Option<i64> {
        match self {
            Self::Scheduled { not_before_utc, .. } => Some(*not_before_utc),
            _ => None,
        }
    }

    fn into_steps(self) -> Vec<LocalPlanStep> {
        match self {
            Self::Active(steps)
            | Self::Scheduled { steps, .. }
            | Self::Canceled {
                canceled_steps: steps,
            } => steps,
        }
    }
}

pub fn validate_local_plan(steps: &[LocalPlanStep]) -> Result<()> {
    if !(1..=25).contains(&steps.len()) {
        return Err(Code::InvalidArgument);
    }
    let mut ids = HashSet::with_capacity(steps.len());
    if !steps.iter().all(|step| {
        valid_id(&step.invocation_id)
            && valid_id(&step.grant_id)
            && ids.insert(step.invocation_id.as_str())
    }) {
        return Err(Code::InvalidArgument);
    }
    Ok(())
}

fn saved_definition(conn: &Connection, id: &str) -> Result<Option<String>> {
    db(conn
        .query_row(
            "SELECT definition FROM local_plans WHERE id=?1",
            [id],
            |row| row.get(0),
        )
        .optional())
}

fn saved_plan(definition: &str) -> Result<SavedPlan> {
    let plan: SavedPlan = serde_json::from_str(definition).map_err(|_| Code::Internal)?;
    validate_local_plan(plan.steps()).map_err(|_| Code::Internal)?;
    if plan
        .not_before_utc()
        .is_some_and(|due| !(0..=MAX_UTC_SECONDS).contains(&due))
    {
        return Err(Code::Internal);
    }
    Ok(plan)
}

pub(super) fn retain_plan(before: &str, after: &str) -> bool {
    let (Ok(before), Ok(after)) = (saved_plan(before), saved_plan(after)) else {
        return false;
    };
    before.steps() == after.steps()
        && before.not_before_utc() == after.not_before_utc()
        && (!before.is_canceled() || after.is_canceled())
}

pub(super) fn verified_plan_prefix(
    conn: &Connection,
    id: &str,
    index: usize,
    req: &Request,
    now: i64,
) -> Result<Vec<LocalPlanStep>> {
    let definition = saved_definition(conn, id)?.ok_or(Code::NotFound)?;
    let plan = saved_plan(&definition)?;
    let step = plan.steps().get(index).ok_or(Code::Conflict)?;
    if plan.is_canceled() || *req != Request::demo(&step.invocation_id, &step.grant_id) {
        return Err(Code::Conflict);
    }
    if plan.not_before_utc().is_some_and(|due| now < due) {
        return Err(Code::Unavailable);
    }
    // Reject gaps before considering authorization, preserving the existing
    // conflict semantics. Inspect results only after grant checks in invoke.
    if index > 0 && bound_count(conn, &plan.steps()[..index])? != index {
        return Err(Code::Conflict);
    }
    let mut prefix = plan.into_steps();
    prefix.truncate(index);
    Ok(prefix)
}

impl Core {
    /// Bind a plan ID to its complete ordered definition before running any steps.
    pub fn bind_local_plan(&mut self, id: &str, steps: &[LocalPlanStep], now: i64) -> Result<()> {
        self.bind_local_plan_with_start(id, steps, None, now)
    }

    /// Bind the ordered definition and, when supplied, an immutable UTC start boundary.
    pub fn bind_local_plan_with_start(
        &mut self,
        id: &str,
        steps: &[LocalPlanStep],
        not_before_utc: Option<i64>,
        now: i64,
    ) -> Result<()> {
        if !valid_id(id)
            || now < 0
            || not_before_utc.is_some_and(|due| !(0..=MAX_UTC_SECONDS).contains(&due))
        {
            return Err(Code::InvalidArgument);
        }
        validate_local_plan(steps)?;
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Core::verify_write_profile(&self.storage, &tx)?;
        require_demo_operator(&tx)?;
        let existing = saved_definition(&tx, id)?;
        match existing {
            Some(bound) => {
                let plan = saved_plan(&bound)?;
                if plan.steps() != steps || plan.not_before_utc() != not_before_utc {
                    return Err(Code::Conflict);
                }
            }
            None => {
                let definition = match not_before_utc {
                    Some(due) => serde_json::to_string(&json!({
                        "steps": steps, "not_before_utc": due, "canceled": false,
                    })),
                    None => serde_json::to_string(steps),
                }
                .map_err(|_| Code::Internal)?;
                require_one(tx.execute(
                    "INSERT INTO local_plans VALUES (?1,?2)",
                    params![id, definition],
                ))?;
                audit(&tx, now, ISSUER, DOMAIN, id, "plan.bind", "ALLOW")?;
            }
        }
        db(tx.commit())
    }

    /// Stop future dispatches for this plan while retaining its receipts and audit history.
    pub fn cancel_local_plan(&mut self, id: &str, now: i64) -> Result<()> {
        if !valid_id(id) || now < 0 {
            return Err(Code::InvalidArgument);
        }
        let _admission = self.write_admission()?;
        let tx = TrackedTransaction::new(db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Immediate))?);
        Core::verify_write_profile(&self.storage, &tx)?;
        require_demo_operator(&tx)?;
        let definition = saved_definition(&tx, id)?.ok_or(Code::NotFound)?;
        let plan = saved_plan(&definition)?;
        if !plan.is_canceled() {
            if confirmed_count(&tx, plan.steps())? == plan.steps().len() {
                return Err(Code::Conflict);
            }
            // The terminal representation also makes older named-plan executors
            // reject the definition before they reach any invocation.
            let canceled = match plan {
                SavedPlan::Active(steps) => SavedPlan::Canceled {
                    canceled_steps: steps,
                },
                SavedPlan::Scheduled {
                    steps,
                    not_before_utc,
                    ..
                } => SavedPlan::Scheduled {
                    steps,
                    not_before_utc,
                    canceled: true,
                },
                SavedPlan::Canceled { .. } => return Err(Code::Internal),
            };
            let canceled = serde_json::to_string(&canceled).map_err(|_| Code::Internal)?;
            require_one(tx.execute(
                "UPDATE local_plans SET definition=?1 WHERE id=?2",
                params![canceled, id],
            ))?;
            audit(&tx, now, ISSUER, DOMAIN, id, "plan.cancel", "ALLOW")?;
        }
        db(tx.commit())
    }

    /// Load the bound steps for explicit execution by the current pilot operator.
    pub fn load_local_plan(&mut self, id: &str) -> Result<Vec<LocalPlanStep>> {
        if !valid_id(id) {
            return Err(Code::InvalidArgument);
        }
        let tx = db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Deferred))?;
        require_demo_operator(&tx)?;
        let definition = saved_definition(&tx, id)?.ok_or(Code::NotFound)?;
        let steps = saved_plan(&definition)?.into_steps();
        db(tx.commit())?;
        Ok(steps)
    }

    /// Select a bounded page of due, unfinished plans for the current operator.
    pub fn due_local_plans(
        &mut self,
        now: i64,
        limit: u16,
        after: Option<&DuePlanCursor>,
    ) -> Result<DuePlanPage> {
        if now < 0
            || !(1..=25).contains(&limit)
            || after.is_some_and(|cursor| {
                !(0..=MAX_UTC_SECONDS).contains(&cursor.not_before_utc)
                    || !valid_id(&cursor.plan_id)
            })
        {
            return Err(Code::InvalidArgument);
        }
        let tx = db(self
            .conn
            .transaction_with_behavior(TransactionBehavior::Deferred))?;
        require_demo_operator(&tx)?;
        let (after_time, after_id) = after.map_or((-1, ""), |cursor| {
            (cursor.not_before_utc, cursor.plan_id.as_str())
        });
        let limit = usize::from(limit);
        let mut plans = Vec::with_capacity(limit);
        let mut next_cursor = None;
        {
            let mut query = db(tx.prepare(
                "WITH timed AS (
                    SELECT id, definition, json_extract(definition,'$.not_before_utc') AS due
                    FROM local_plans
                    WHERE json_type(definition,'$.not_before_utc')='integer'
                      AND json_type(definition,'$.canceled')='false'
                 )
                 SELECT id, definition, due FROM timed
                 WHERE due<=?1 AND (due,id)>(?2,?3) ORDER BY due,id",
            ))?;
            let mut rows = db(query.query(params![now, after_time, after_id]))?;
            while let Some(row) = db(rows.next())? {
                let plan = saved_plan(db(row.get_ref(1))?.as_str().map_err(|_| Code::Internal)?)?;
                if confirmed_count(&tx, plan.steps())? == plan.steps().len() {
                    continue;
                }
                if plans.len() == limit {
                    let last: &DuePlanCursor = &plans[limit - 1];
                    next_cursor = Some(DuePlanCursor {
                        not_before_utc: last.not_before_utc,
                        plan_id: last.plan_id.clone(),
                    });
                    break;
                }
                plans.push(DuePlanCursor {
                    not_before_utc: db(row.get(2))?,
                    plan_id: db(row.get(0))?,
                });
            }
        }
        db(tx.commit())?;
        Ok(DuePlanPage { plans, next_cursor })
    }

    /// Track the confirmed prefix directly from committed invocation rows.
    pub fn read_local_plan_status(path: impl AsRef<Path>, id: &str) -> Result<Value> {
        if !valid_id(id) {
            return Err(Code::InvalidArgument);
        }
        let mut conn = history::history_reader(path)?;
        let tx = db(conn.transaction_with_behavior(TransactionBehavior::Deferred))?;
        let source = history::history_source(&tx)?;
        if !super::snapshot::has_table(&tx, "local_plans")? {
            return Err(Code::NotFound);
        }
        let definition = saved_definition(&tx, id)?.ok_or(Code::NotFound)?;
        let plan = saved_plan(&definition)?;
        let mut status = plan_summary(&tx, id, &plan)?;
        status["format"] = json!(LOCAL_PLAN_FORMAT);
        status["mode"] = json!("LOCAL_SIMULATION_ONLY");
        status["source"] = json!(source);
        status["steps"] = json!(plan.steps());
        db(tx.commit())?;
        Ok(status)
    }
}

pub(super) fn plan_page(
    conn: &Connection,
    after: Option<&str>,
) -> Result<(Vec<Value>, Option<String>)> {
    const LIMIT: u16 = 100;
    if !super::snapshot::has_table(conn, "local_plans")? {
        return Ok((Vec::new(), None));
    }
    let mut query =
        db(conn.prepare("SELECT id,definition FROM local_plans WHERE id>?1 ORDER BY id LIMIT ?2"))?;
    let entries = db(
        query.query_map(params![after.unwrap_or(""), LIMIT + 1], |row| {
            Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
        }),
    )?;
    let mut entries = db(entries.collect::<rusqlite::Result<Vec<_>>>())?;
    let limit = usize::from(LIMIT);
    let next = (entries.len() > limit).then(|| entries[limit - 1].0.clone());
    entries.truncate(limit);
    let summaries = entries
        .iter()
        .map(|(id, definition)| plan_summary(conn, id, &saved_plan(definition)?))
        .collect::<Result<Vec<_>>>()?;
    Ok((summaries, next))
}

fn plan_summary(conn: &Connection, id: &str, plan: &SavedPlan) -> Result<Value> {
    let steps = plan.steps();
    let confirmed_steps = confirmed_count(conn, steps)?;
    let start = plan.not_before_utc();
    let original = match start {
        Some(due) => serde_json::to_vec(&json!({"steps": steps, "not_before_utc": due})),
        None => serde_json::to_vec(steps),
    }
    .map_err(|_| Code::Internal)?;
    let canceled = plan.is_canceled();
    Ok(json!({
        "plan_id": id,
        "definition_sha256": format!("{:x}", Sha256::digest(original)),
        "step_count": steps.len(),
        "confirmed_steps": confirmed_steps,
        "next_step": (!canceled && confirmed_steps < steps.len()).then_some(confirmed_steps + 1),
        "canceled": canceled,
        "not_before_utc": start,
    }))
}

pub(super) fn check_bound_steps(conn: &Connection, steps: &[LocalPlanStep]) -> Result<()> {
    if steps.is_empty() {
        return Ok(());
    }
    let journal = history::journal_required(conn)?;
    let mut results = db(conn.prepare("SELECT result_json FROM invocations WHERE id=?1"))?;
    for step in steps {
        let raw: String = db(results.query_row([&step.invocation_id], |row| row.get(0)))?;
        super::decode_demo_reading(&raw)?;
        if journal {
            history::require_committed_run(conn, &format!("run:{}", step.invocation_id))?;
        }
    }
    Ok(())
}

fn confirmed_count(conn: &Connection, steps: &[LocalPlanStep]) -> Result<usize> {
    let count = bound_count(conn, steps)?;
    check_bound_steps(conn, &steps[..count])?;
    Ok(count)
}

fn bound_count(conn: &Connection, steps: &[LocalPlanStep]) -> Result<usize> {
    let mut confirmed_steps = 0;
    {
        // A daemon-bound receipt can have the same derived run ID as a
        // named step. It cannot confirm a step on the direct CLI route.
        let mut check = db(conn.prepare(
                "SELECT EXISTS(SELECT 1 FROM invocations i JOIN runs r ON r.id=i.run_id
                 WHERE i.id=?1 AND i.grant_id=?2 AND i.domain_id=?3 AND i.actor_id=?4
                   AND i.capability_id=?5 AND i.capability_version=?6 AND i.task_id=?7 AND i.unit=?8
                   AND i.run_id='run:' || i.id AND i.status='succeeded' AND r.status='succeeded'
                   AND NOT EXISTS(SELECT 1 FROM local_invocation_bindings b WHERE b.invocation_id=i.id))",
            ))?;
        for step in steps {
            let r = Request::demo(&step.invocation_id, &step.grant_id);
            let committed: bool = db(check.query_row(
                params![
                    r.id,
                    r.grant_id,
                    r.domain_id,
                    r.actor_id,
                    r.capability_id,
                    r.capability_version,
                    r.task_id,
                    r.unit
                ],
                |row| row.get(0),
            ))?;
            if !committed {
                break;
            }
            confirmed_steps += 1;
        }
    }
    Ok(confirmed_steps)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn corrupted_prefix_cannot_unlock_a_named_step() {
        for fault in [
            "UPDATE invocations SET result_json=replace(result_json,'true','false')",
            "DROP TRIGGER lifecycle_events_no_update;
             UPDATE lifecycle_events SET correlation_id='inv:next' WHERE sequence=3",
        ] {
            let mut core = Core::open(":memory:").unwrap();
            core.bootstrap_demo().unwrap();
            core.issue_demo_grant("grant:both", 100, 30, 2).unwrap();
            let first = Request::demo("inv:first", "grant:both");
            let next = Request::demo("inv:next", "grant:both");
            let steps = [&first, &next].map(|r| LocalPlanStep {
                invocation_id: r.id.clone(),
                grant_id: r.grant_id.clone(),
            });
            core.bind_local_plan("plan:two", &steps, 100).unwrap();
            core.invoke(&first, None, Some(("plan:two", 0)), || Ok(101))
                .unwrap();
            core.conn.execute_batch(fault).unwrap();
            let before = core.status().unwrap();
            assert_eq!(
                core.invoke(&next, None, Some(("plan:two", 1)), || Ok(102)),
                Err(Code::Internal)
            );
            assert_eq!(core.status().unwrap(), before);
            assert_eq!(confirmed_count(&core.conn, &steps), Err(Code::Internal));
            core.revoke_demo_grant("grant:both", 103).unwrap();
            assert_eq!(
                core.invoke(&next, None, Some(("plan:two", 1)), || Ok(104)),
                Err(Code::Revoked)
            );
        }
    }

    #[test]
    fn prior_grants_must_still_allow_replay_before_advancing_a_named_plan() {
        for (revoke, expected) in [(false, Code::Expired), (true, Code::Revoked)] {
            let mut core = Core::open(":memory:").unwrap();
            core.bootstrap_demo().unwrap();
            core.issue_demo_grant("grant:first", 100, 10, 1).unwrap();
            core.issue_demo_grant("grant:next", 100, 60, 2).unwrap();
            let first = Request::demo("inv:first", "grant:first");
            let next = Request::demo("inv:next", "grant:next");
            let last = Request::demo("inv:last", "grant:next");
            let steps = [&first, &next, &last].map(|r| LocalPlanStep {
                invocation_id: r.id.clone(),
                grant_id: r.grant_id.clone(),
            });
            core.bind_local_plan("plan:prior", &steps, 100).unwrap();
            let step = |i| Some(("plan:prior", i));
            core.invoke(&first, None, step(0), || Ok(101)).unwrap();
            core.invoke(&next, None, step(1), || Ok(102)).unwrap();
            let now = if revoke {
                core.revoke_demo_grant("grant:first", 103).unwrap();
                104
            } else {
                110
            };
            let before = core.status().unwrap();
            // A direct Core caller must not bypass the CLI's earlier replay checks.
            for (index, request) in [(2, &last), (1, &next)] {
                assert_eq!(
                    core.invoke(request, None, step(index), || Ok(now)),
                    Err(expected)
                );
                let audited: bool = core
                    .conn
                    .query_row(
                        "SELECT request_id=?1 AND action='invocation.deny' AND outcome=?2
                     FROM audit ORDER BY seq DESC LIMIT 1",
                        params![request.id, expected.as_str()],
                        |row| row.get(0),
                    )
                    .unwrap();
                assert!(audited);
            }
            let after = core.status().unwrap();
            for key in ["runs", "completed_invocations", "consumed_calls"] {
                assert_eq!(before[key], after[key]);
            }
            assert_eq!(
                after["audit_records"],
                before["audit_records"].as_u64().unwrap() + 2
            );
        }
    }

    #[test]
    fn timed_plan_accepts_only_at_or_after_utc_start_with_current_grants() {
        let mut core = Core::open(":memory:").unwrap();
        core.bootstrap_demo().unwrap();
        core.issue_demo_grant("grant:timed", 100, 4, 1).unwrap();
        let request = Request::demo("inv:timed", "grant:timed");
        let steps = [LocalPlanStep {
            invocation_id: request.id.clone(),
            grant_id: request.grant_id.clone(),
        }];
        core.bind_local_plan_with_start("plan:timed", &steps, Some(102), 100)
            .unwrap();
        let before = core.status().unwrap();
        assert!(matches!(
            core.invoke(&request, None, Some(("plan:timed", 0)), || Ok(101)),
            Err(Code::Unavailable)
        ));
        assert_eq!(core.status().unwrap(), before);
        assert!(
            !core
                .invoke(&request, None, Some(("plan:timed", 0)), || Ok(102))
                .unwrap()
                .replayed
        );
        assert!(
            core.invoke(&request, None, Some(("plan:timed", 0)), || Ok(103))
                .unwrap()
                .replayed
        );
        assert!(matches!(
            core.invoke(&request, None, Some(("plan:timed", 0)), || Ok(104)),
            Err(Code::Expired)
        ));
        assert_eq!(core.status().unwrap()["consumed_calls"], 1);
    }

    #[test]
    fn daemon_bound_receipt_does_not_advance_named_plan_but_normal_plan_does() {
        let mut core = Core::open(":memory:").unwrap();
        core.bootstrap_demo().unwrap();
        core.issue_demo_grant("grant:daemon", 100, 4, 1).unwrap();
        core.issue_demo_grant("grant:plan", 100, 4, 1).unwrap();
        let daemon_request = Request::demo("inv:daemon", "grant:daemon");
        core.prepare_local_run("run:inv:daemon").unwrap();
        core.invoke_local(
            &daemon_request,
            "run:inv:daemon",
            crate::DEMO_INSTANCE,
            "key:daemon",
            101,
        )
        .unwrap();

        let plan_request = Request::demo("inv:plan", "grant:plan");
        let steps = [
            LocalPlanStep {
                invocation_id: daemon_request.id.clone(),
                grant_id: daemon_request.grant_id.clone(),
            },
            LocalPlanStep {
                invocation_id: plan_request.id.clone(),
                grant_id: plan_request.grant_id.clone(),
            },
        ];
        core.bind_local_plan("plan:binding", &steps, 100).unwrap();
        assert_eq!(confirmed_count(&core.conn, &steps).unwrap(), 0);
        let before = core.status().unwrap();
        assert_eq!(
            core.invoke(&plan_request, None, Some(("plan:binding", 1)), || Ok(102)),
            Err(Code::Conflict)
        );
        assert_eq!(core.status().unwrap(), before);

        let normal = [LocalPlanStep {
            invocation_id: plan_request.id.clone(),
            grant_id: plan_request.grant_id.clone(),
        }];
        core.bind_local_plan("plan:normal", &normal, 100).unwrap();
        assert!(
            !core
                .invoke(&plan_request, None, Some(("plan:normal", 0)), || Ok(102))
                .unwrap()
                .replayed
        );
        assert_eq!(confirmed_count(&core.conn, &normal).unwrap(), 1);
        assert_eq!(core.status().unwrap()["consumed_calls"], 2);
    }
}
