use paos_core::{validate_local_plan, Core, DuePlanCursor, LocalPlanStep, LOCAL_PLAN_FORMAT};
use paos_types::{valid_id, Code, Request, Result};
use serde::Deserialize;
use serde_json::{json, Value};
use std::fs::File;
use std::io::{ErrorKind, Read};
use std::path::Path;
use std::thread;
use std::time::Duration;

const MAX_BYTES: u64 = 32 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    format: String,
    plan_id: Option<String>,
    not_before_utc: Option<i64>,
    steps: Vec<LocalPlanStep>,
}

fn read_plan(path: &Path) -> Result<Plan> {
    let metadata = path.metadata().map_err(plan_io)?;
    if !metadata.is_file() {
        return Err(Code::InvalidArgument);
    }
    let mut bytes = Vec::new();
    File::open(path)
        .and_then(|file| file.take(MAX_BYTES + 1).read_to_end(&mut bytes))
        .map_err(plan_io)?;
    if bytes.len() as u64 > MAX_BYTES {
        return Err(Code::ResourceExhausted);
    }
    let json = bytes.strip_prefix(b"\xef\xbb\xbf").unwrap_or(&bytes);
    let plan: Plan = serde_json::from_slice(json).map_err(|_| Code::InvalidArgument)?;
    if plan.format != LOCAL_PLAN_FORMAT {
        return Err(Code::VersionMismatch);
    }
    if plan.plan_id.as_deref().is_some_and(|id| !valid_id(id))
        || (plan.plan_id.is_none() && plan.not_before_utc.is_some())
    {
        return Err(Code::InvalidArgument);
    }
    validate_local_plan(&plan.steps)?;
    Ok(plan)
}

fn plan_io(error: std::io::Error) -> Code {
    match error.kind() {
        ErrorKind::NotFound => Code::NotFound,
        ErrorKind::PermissionDenied => Code::PermissionDenied,
        _ => Code::Unavailable,
    }
}

pub fn run(database: &Path, path: &Path) -> Result<Value> {
    let plan = read_plan(path)?;
    let mut core = Core::open_existing(database)?;
    if let Some(id) = &plan.plan_id {
        core.bind_local_plan_with_start(id, &plan.steps, plan.not_before_utc, super::now()?)?;
    }
    Ok(execute(&mut core, plan.plan_id.as_deref(), &plan.steps))
}

pub fn stage(database: &Path, path: &Path) -> Result<Value> {
    let plan = read_plan(path)?;
    let id = plan.plan_id.ok_or(Code::InvalidArgument)?;
    Core::open_existing(database)?.bind_local_plan_with_start(
        &id,
        &plan.steps,
        plan.not_before_utc,
        super::now()?,
    )?;
    Ok(json!({
        "format": LOCAL_PLAN_FORMAT,
        "mode": "LOCAL_SIMULATION_ONLY",
        "plan_id": id,
        "status": "saved",
    }))
}

pub fn resume(database: &Path, id: &str) -> Result<Value> {
    if !valid_id(id) {
        return Err(Code::InvalidArgument);
    }
    let mut core = Core::open_existing(database)?;
    let steps = core.load_local_plan(id)?;
    Ok(execute(&mut core, Some(id), &steps))
}

pub fn run_due(database: &Path, limit: u16, after: Option<&DuePlanCursor>) -> Result<Value> {
    let mut core = Core::open_existing(database)?;
    Ok(dispatch_due(&mut core, limit, after)?.0)
}

pub fn watch_due(database: &Path, seconds: u64, limit: u16) -> Result<()> {
    if !(5..=3600).contains(&seconds) || !(1..=25).contains(&limit) {
        return Err(Code::InvalidArgument);
    }
    let mut cursor = None;
    let mut announced = false;
    loop {
        // Reopen on each pass so a removed database stops the watcher instead
        // of letting an idle process retain an obsolete open file.
        let mut core = Core::open_existing(database)?;
        if !announced {
            let ready = json!({
                "mode": "LOCAL_SIMULATION_ONLY",
                "status": "watching",
                "interval_seconds": seconds,
                "limit": limit,
            });
            super::write_stdout(&ready.to_string())?;
            announced = true;
        }
        let (report, next) = dispatch_due(&mut core, limit, cursor.as_ref())?;
        if report["plans"]
            .as_array()
            .is_some_and(|plans| !plans.is_empty())
        {
            super::write_stdout(&report.to_string())?;
        }
        cursor = next;
        drop(core);
        thread::sleep(Duration::from_secs(seconds));
    }
}

fn dispatch_due(
    core: &mut Core,
    limit: u16,
    after: Option<&DuePlanCursor>,
) -> Result<(Value, Option<DuePlanCursor>)> {
    let now = super::now()?;
    let page = core.due_local_plans(now, limit, after)?;
    let mut reports = Vec::with_capacity(page.plans.len());
    for entry in page.plans {
        let report = match core.load_local_plan(&entry.plan_id) {
            Ok(steps) => execute(core, Some(&entry.plan_id), &steps),
            Err(code) => {
                json!({"plan_id": entry.plan_id, "status": "stopped", "code": code.as_str()})
            }
        };
        reports.push(report);
    }
    let stopped = reports.iter().any(|report| report["status"] == "stopped");
    let report = json!({
        "mode": "LOCAL_SIMULATION_ONLY",
        "status": if stopped { "stopped" } else { "succeeded" },
        "evaluated_at_utc": now,
        "plans": reports,
        "next_cursor": page.next_cursor,
    });
    Ok((report, page.next_cursor))
}

fn execute(core: &mut Core, plan_id: Option<&str>, steps: &[LocalPlanStep]) -> Value {
    let mut completed = Vec::with_capacity(steps.len());
    let mut failed = None;
    for (index, step) in steps.iter().enumerate() {
        let request = Request::demo(&step.invocation_id, &step.grant_id);
        let receipt = match plan_id {
            Some(id) => core.invoke_local_plan_step_now(id, index, &request),
            None => super::now().and_then(|now| core.invoke_demo(&request, now)),
        };
        match receipt {
            Ok(receipt) => completed.push(receipt),
            Err(code) => {
                failed = Some(json!({
                    "step": index + 1,
                    "invocation_id": step.invocation_id,
                    "grant_id": step.grant_id,
                    "code": code.as_str(),
                }));
                break;
            }
        }
    }
    let mut report = json!({
        "format": LOCAL_PLAN_FORMAT,
        "mode": "LOCAL_SIMULATION_ONLY",
        "status": if failed.is_some() { "stopped" } else { "succeeded" },
        "completed": completed,
        "failed": failed,
    });
    if let Some(id) = plan_id {
        report["plan_id"] = json!(id);
    }
    report
}
