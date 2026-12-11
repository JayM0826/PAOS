use paos_core::Core;
use paos_types::{valid_id, Code, Request, Result};
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::HashSet;
use std::fs::File;
use std::io::{ErrorKind, Read};
use std::path::Path;

const FORMAT: &str = "paos-local-plan-1";
const MAX_BYTES: u64 = 32 * 1024;
const MAX_STEPS: usize = 25;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    format: String,
    steps: Vec<Step>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Step {
    invocation_id: String,
    grant_id: String,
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
    if plan.format != FORMAT {
        return Err(Code::VersionMismatch);
    }
    if !(1..=MAX_STEPS).contains(&plan.steps.len()) {
        return Err(Code::InvalidArgument);
    }
    let mut ids = HashSet::with_capacity(plan.steps.len());
    if !plan.steps.iter().all(|step| {
        valid_id(&step.invocation_id)
            && valid_id(&step.grant_id)
            && ids.insert(step.invocation_id.as_str())
    }) {
        return Err(Code::InvalidArgument);
    }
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
    let mut completed = Vec::with_capacity(plan.steps.len());
    let mut failed = None;
    for (index, step) in plan.steps.iter().enumerate() {
        let request = Request::demo(&step.invocation_id, &step.grant_id);
        match super::now().and_then(|now| core.invoke_demo(&request, now)) {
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
    Ok(json!({
        "format": FORMAT,
        "mode": "LOCAL_SIMULATION_ONLY",
        "status": if failed.is_some() { "stopped" } else { "succeeded" },
        "completed": completed,
        "failed": failed,
    }))
}
