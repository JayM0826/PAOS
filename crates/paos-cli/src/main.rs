//! Local-only development CLI. All outputs are explicitly simulated.
#![forbid(unsafe_code)]

use paos_core::Core;
use paos_types::{Code, Request, Result};
use serde_json::{json, Value};
use std::env;
use std::io::{self, Write};
use std::path::Path;
use std::process::ExitCode;
use std::time::{SystemTime, UNIX_EPOCH};

const USAGE: &str = "PAOS local simulation (NOT a secure OS)\n\
Usage: paos <database-path> init | status | runs <limit> [after-run-id] | run-status <run-id> | cancel-run <run-id> | discover | audit <after-seq> <limit> | grant <id> <ttl-seconds> <max-calls> | invoke <grant-id> <request-id> | revoke <grant-id> | snapshot <new-file> | snapshot-info\n\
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
        ("init" | "status" | "discover" | "snapshot-info", 2)
            | ("grant", 5)
            | ("audit" | "invoke", 4)
            | ("revoke" | "run-status" | "cancel-run" | "snapshot", 3)
            | ("runs", 3 | 4)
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
    if command == "snapshot-info" {
        return Core::inspect_snapshot(path);
    }
    if let ("snapshot", [destination]) = (command, &args[2..]) {
        return Core::create_snapshot(path, destination);
    }
    if command == "discover" {
        return Core::discover(path);
    }
    if let ("run-status", [run_id]) = (command, &args[2..]) {
        return Core::read_run_status(path, run_id);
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
        ("cancel-run", [id]) => {
            core.cancel_local_run(id, now()?)?;
            Ok(json!({"mode":"LOCAL_SIMULATION_ONLY","run_id":id,"run_status":"canceled"}))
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

fn execute(args: &[String]) -> Result<()> {
    if args.is_empty() || (args.len() == 1 && matches!(args[0].as_str(), "--help" | "-h")) {
        return write_stdout(USAGE);
    }

    let result = run(args)?;
    let response = serde_json::to_string_pretty(&result).map_err(|_| Code::Internal)?;
    write_stdout(&response)
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    match execute(&args) {
        Ok(()) => ExitCode::SUCCESS,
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
