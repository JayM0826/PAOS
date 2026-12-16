//! Local-only development CLI. All outputs are explicitly simulated.
#![forbid(unsafe_code)]

mod plan;
mod task_center;

use paos_core::{Core, DuePlanCursor};
use paos_types::{Code, Request, Result};
use serde_json::{json, Value};
use std::env;
use std::io::{self, Write};
use std::path::Path;
use std::process::ExitCode;
use std::time::{SystemTime, UNIX_EPOCH};

const USAGE: &str = "PAOS local simulation (NOT a secure OS)\n\
Usage: paos <database-path> init | status | storage-init <reserve-bytes> | storage-upgrade | storage-status | storage-recover <recovery-id> <reserve-bytes> | runs <limit> [after-run-id] | run-status <run-id> | run-history <run-id> <limit> [after-seq] | run-events <run-id> <limit> [after-seq] | task-center [after-run-id | --after-plan plan-id] | cancel-run <run-id> | discover | audit <after-seq> <limit> | audit-export | grant <id> <ttl-seconds> <max-calls> | invoke <grant-id> <request-id> | run-plan <plan.json> | stage-plan <plan.json> | resume-plan <plan-id> | run-due <limit> [after-utc after-plan-id] | watch-due <interval-seconds> <limit> | cancel-plan <plan-id> | plan-status <plan-id> | revoke <grant-id> | snapshot <new-file> | snapshot-info | snapshot-compare <candidate-snapshot>\n\
The OS account owning the development database is the trusted operator.\n\
No network, real hardware, payments, scripts or secrets are supported.";

fn now() -> Result<i64> {
    let seconds = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| Code::Internal)?
        .as_secs();
    i64::try_from(seconds).map_err(|_| Code::Internal)
}

fn run(args: &[String]) -> Result<Value> {
    let (path, command) = match args {
        [path, command, ..] => (path, command.as_str()),
        _ => return Err(Code::InvalidArgument),
    };
    let valid = matches!(
        (command, args.len()),
        (
            "init" | "status" | "storage-status" | "discover" | "snapshot-info",
            2
        ) | ("storage-init", 3)
            | ("storage-recover", 4)
            | ("grant", 5)
            | ("audit" | "invoke", 4)
            | (
                "revoke"
                    | "run-status"
                    | "cancel-run"
                    | "cancel-plan"
                    | "snapshot"
                    | "snapshot-compare"
                    | "run-plan"
                    | "stage-plan"
                    | "resume-plan"
                    | "plan-status",
                3
            )
            | ("runs", 3 | 4)
            | ("run-history", 4 | 5)
            | ("run-events", 4 | 5)
            | ("run-due", 3 | 5)
    );
    if !valid || path == ":memory:" {
        return Err(Code::InvalidArgument);
    }
    // Never silently create a DB for commands other than explicit init.
    if command != "init" && !Path::new(path).is_file() {
        return Err(Code::NotFound);
    }
    if command == "status" {
        return Core::read_status(path);
    }
    if command == "storage-status" {
        return Core::storage_status(path);
    }
    if let [bytes] = &args[2..] {
        if command == "storage-init" {
            let bytes = bytes.parse::<u64>().map_err(|_| Code::InvalidArgument)?;
            return Core::enable_ext4_reserve(path, bytes);
        }
    }
    if let [recovery_id, bytes] = &args[2..] {
        if command == "storage-recover" {
            let bytes = bytes.parse::<u64>().map_err(|_| Code::InvalidArgument)?;
            return Core::recover_ext4_storage(path, recovery_id, bytes);
        }
    }
    if let ("run-plan", [file]) = (command, &args[2..]) {
        return plan::run(Path::new(path), Path::new(file));
    }
    if let ("stage-plan", [file]) = (command, &args[2..]) {
        return plan::stage(Path::new(path), Path::new(file));
    }
    if let ("resume-plan", [id]) = (command, &args[2..]) {
        return plan::resume(Path::new(path), id);
    }
    if let ("run-due", [limit, after @ ..]) = (command, &args[2..]) {
        let limit = limit.parse::<u16>().map_err(|_| Code::InvalidArgument)?;
        let after = match after {
            [] => None,
            [utc, id] => Some(DuePlanCursor {
                not_before_utc: utc.parse().map_err(|_| Code::InvalidArgument)?,
                plan_id: id.clone(),
            }),
            _ => return Err(Code::InvalidArgument),
        };
        return plan::run_due(Path::new(path), limit, after.as_ref());
    }
    if let ("plan-status", [id]) = (command, &args[2..]) {
        return Core::read_local_plan_status(path, id);
    }
    if command == "snapshot-info" {
        return Core::inspect_snapshot(path);
    }
    if let ("snapshot", [destination]) = (command, &args[2..]) {
        return Core::create_snapshot(path, destination);
    }
    if let ("snapshot-compare", [candidate]) = (command, &args[2..]) {
        if !Path::new(candidate).is_file() {
            return Err(Code::NotFound);
        }
        return Core::compare_snapshots(path, candidate);
    }
    if command == "discover" {
        return Core::discover(path);
    }
    if let ("run-status", [run_id]) = (command, &args[2..]) {
        return Core::read_run_status(path, run_id);
    }
    if let ("run-history", [run_id, limit, after @ ..]) = (command, &args[2..]) {
        let limit = limit.parse::<u16>().map_err(|_| Code::InvalidArgument)?;
        let after_seq = after
            .first()
            .map_or(Ok(0), |cursor| cursor.parse::<i64>())
            .map_err(|_| Code::InvalidArgument)?;
        return Core::read_run_history(path, run_id, after_seq, limit);
    }
    if let ("runs", [limit, after @ ..]) = (command, &args[2..]) {
        let limit = limit.parse::<u16>().map_err(|_| Code::InvalidArgument)?;
        return Core::read_runs(path, after.first().map(String::as_str), limit);
    }
    if let ("audit", [after_seq, limit]) = (command, &args[2..]) {
        let after_seq = after_seq
            .parse::<i64>()
            .map_err(|_| Code::InvalidArgument)?;
        let limit = limit.parse::<u16>().map_err(|_| Code::InvalidArgument)?;
        return Core::read_audit_page(path, after_seq, limit);
    }
    if command == "init" {
        return Core::initialize_demo(path)?.status();
    }
    let mut core = Core::open_existing(path)?;
    match (command, &args[2..]) {
        ("grant", [id, ttl, max]) => {
            let ttl = ttl.parse::<i64>().map_err(|_| Code::InvalidArgument)?;
            let max = max.parse::<i64>().map_err(|_| Code::InvalidArgument)?;
            core.issue_demo_grant(id, now()?, ttl, max)?;
            Ok(json!({"mode":"LOCAL_SIMULATION_ONLY","grant_id":id,"status":"active"}))
        }
        ("invoke", [grant, id]) => {
            let receipt = core.invoke_demo(&Request::demo(id, grant), now()?)?;
            serde_json::to_value(receipt).map_err(|_| Code::Internal)
        }
        ("revoke", [id]) => {
            core.revoke_demo_grant(id, now()?)?;
            Ok(json!({"mode":"LOCAL_SIMULATION_ONLY","grant_id":id,"status":"revoked"}))
        }
        ("run-events", [run_id, limit, after @ ..]) => {
            let limit = limit.parse::<u16>().map_err(|_| Code::InvalidArgument)?;
            let after_sequence = after
                .first()
                .map_or(Ok(0), |cursor| cursor.parse::<i64>())
                .map_err(|_| Code::InvalidArgument)?;
            core.read_run_events(run_id, after_sequence, limit)
        }
        ("cancel-run", [id]) => {
            core.cancel_local_run(id, now()?)?;
            Ok(json!({"mode":"LOCAL_SIMULATION_ONLY","run_id":id,"run_status":"canceled"}))
        }
        ("cancel-plan", [id]) => {
            core.cancel_local_plan(id, now()?)?;
            Ok(json!({"mode":"LOCAL_SIMULATION_ONLY","plan_id":id,"status":"canceled"}))
        }
        _ => Err(Code::InvalidArgument),
    }
}

fn write_stdout(text: &str) -> Result<()> {
    let mut stdout = io::stdout().lock();
    writeln!(stdout, "{text}")
        .and_then(|_| stdout.flush())
        .map_err(|_| Code::Unavailable)
}

fn execute(args: &[String]) -> Result<ExitCode> {
    if args.is_empty() || (args.len() == 1 && matches!(args[0].as_str(), "--help" | "-h")) {
        write_stdout(USAGE)?;
        return Ok(ExitCode::SUCCESS);
    }

    match args {
        [path, command] if command == "audit-export" => {
            if path == ":memory:" {
                return Err(Code::InvalidArgument);
            }
            if !Path::new(path).is_file() {
                return Err(Code::NotFound);
            }
            Core::write_audit_export(path, io::stdout().lock())?;
            return Ok(ExitCode::SUCCESS);
        }
        [path, command, after @ ..] if command == "task-center" => {
            let (after_run, after_plan) = match after {
                [] => (None, None),
                [run_id] if run_id != "--after-plan" => (Some(run_id.as_str()), None),
                [flag, plan_id] if flag == "--after-plan" => (None, Some(plan_id.as_str())),
                _ => return Err(Code::InvalidArgument),
            };
            if path == ":memory:" {
                return Err(Code::InvalidArgument);
            }
            if !Path::new(path).is_file() {
                return Err(Code::NotFound);
            }
            let page = Core::read_task_center_page(path, after_run, after_plan)?;
            write_stdout(&task_center::render(page)?)?;
            return Ok(ExitCode::SUCCESS);
        }
        [path, command, interval, limit] if command == "watch-due" => {
            if path == ":memory:" {
                return Err(Code::InvalidArgument);
            }
            if !Path::new(path).is_file() {
                return Err(Code::NotFound);
            }
            let interval = interval.parse::<u64>().map_err(|_| Code::InvalidArgument)?;
            let limit = limit.parse::<u16>().map_err(|_| Code::InvalidArgument)?;
            plan::watch_due(Path::new(path), interval, limit)?;
            return Ok(ExitCode::SUCCESS);
        }
        _ => {}
    }
    let result = run(args)?;
    let response = serde_json::to_string_pretty(&result).map_err(|_| Code::Internal)?;
    write_stdout(&response)?;
    let rejected = match args[1].as_str() {
        "snapshot-compare" => result["continuous"] != true,
        "run-plan" | "resume-plan" | "run-due" => result["status"] == "stopped",
        _ => false,
    };
    if rejected {
        return Ok(ExitCode::FAILURE);
    }
    Ok(ExitCode::SUCCESS)
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    match execute(&args) {
        Ok(status) => status,
        Err(code) => {
            let _ = writeln!(
                io::stderr().lock(),
                "{}",
                json!({"error":code.as_str(),"mode":"LOCAL_SIMULATION_ONLY"})
            );
            ExitCode::FAILURE
        }
    }
}
