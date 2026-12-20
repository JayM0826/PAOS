//! Local development CLI. Only PC Live's internal pc-status reports guest observations.
//! 本地开发命令行。只有 PC Live 内部命令 pc-status 报告来宾系统观测值。
#![forbid(unsafe_code)]

mod corpus;
mod intent;
#[cfg(test)]
mod intent_eval;
mod model;
mod pc_net;
mod pc_storage;
mod placement;
mod plan;
mod rating;
mod route;
#[cfg(test)]
mod route_tests;
#[cfg(target_os = "linux")]
mod system;
#[cfg(feature = "task-center-html")]
mod task_center;

use paos_core::{Core, DuePlanCursor};
use paos_types::{Code, Request, Result};
use serde_json::{json, Value};
use std::env;
use std::io::{self, Read, Write};
use std::path::Path;
use std::process::ExitCode;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

fn usage() -> String {
    let mut text = String::from(
        "PAOS local simulation (NOT a secure OS)\n\
Local operator: paos intent-manifest | intent-hex | route-standard | route-precise | route-limited\n\
Except for the manifest, these commands read hex-encoded UTF-8 from stdin (96 bytes before encoding).\n\
Usage: paos <database-path> init | status | storage-init <reserve-bytes> | storage-upgrade | storage-status | storage-recover <recovery-id> <reserve-bytes> | runs <limit> [after-run-id] | run-status <run-id> | run-history <run-id> <limit> [after-seq] | run-events <run-id> <limit> [after-seq] | ",
    );
    #[cfg(feature = "task-center-html")]
    text.push_str("task-center [after-run-id | --after-plan plan-id] | ");
    text.push_str(
        "cancel-run <run-id> | discover | audit <after-seq> <limit> | audit-export | grant <id> <ttl-seconds> <max-calls> | invoke <grant-id> <request-id> | run-plan <plan.json> | stage-plan <plan.json> | resume-plan <plan-id> | run-due <limit> [after-utc after-plan-id] | watch-due <interval-seconds> <limit> | cancel-plan <plan-id> | plan-status <plan-id> | revoke <grant-id> | snapshot <new-file> | snapshot-info | snapshot-compare <candidate-snapshot>\n\
The OS account owning the development database is the trusted operator.\n\
No network, real hardware, payments, scripts or secrets are supported.",
    );
    text
}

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
            "init" | "status" | "storage-status" | "storage-upgrade" | "discover" | "snapshot-info",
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
    if command == "storage-upgrade" {
        return Core::upgrade_ext4_storage(path);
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
    if let ("run-history" | "run-events", [run_id, limit, after @ ..]) = (command, &args[2..]) {
        let limit = limit.parse::<u16>().map_err(|_| Code::InvalidArgument)?;
        let after_seq = after
            .first()
            .map_or(Ok(0), |cursor| cursor.parse::<i64>())
            .map_err(|_| Code::InvalidArgument)?;
        if command == "run-events" {
            return Core::read_run_events_at(path, run_id, after_seq, limit);
        }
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
            let receipt = core.invoke_demo_now(&Request::demo(id, grant))?;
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

fn read_frame(input: impl Read) -> io::Result<String> {
    // Require EOF after the frame. One extra byte distinguishes overflow.
    const MAX_HEX: usize = 2 * 96;
    let mut frame = String::with_capacity(MAX_HEX + 1);
    input
        .take((MAX_HEX + 1) as u64)
        .read_to_string(&mut frame)?;
    if frame.len() > MAX_HEX {
        return Err(io::ErrorKind::InvalidData.into());
    }
    Ok(frame)
}

fn local_command(command: &str, input: impl Read) -> Result<Value> {
    let route = match command {
        "intent-manifest" => return Ok(placement::manifest()),
        "intent-hex" => None,
        "route-standard" => Some(("standard", 8192)),
        "route-precise" => Some(("precise", 8192)),
        "route-limited" => Some(("standard", 1024)),
        _ => return Err(Code::InvalidArgument),
    };
    let frame = read_frame(input).map_err(|_| Code::InvalidArgument)?;
    let text = intent::decode_hex(&frame).map_err(|_| Code::InvalidArgument)?;
    let start = Instant::now();
    let stop = || start.elapsed() >= Duration::from_secs(2);
    // Only the trusted local operator simulation permits these built-in routes.
    let prediction = match route {
        Some((operation, budget)) => route::dispatch(&text, operation, budget, true, &stop),
        None => intent::infer(&text, "context", 8192, &stop),
    }
    .map_err(|_| Code::Unavailable)?;
    if stop() {
        return Err(Code::Unavailable);
    }
    Ok(prediction)
}

// Finish both reads before emitting a single line. Discard all source diagnostics.
// 两次读取均成功后才输出一行，丢弃所有来源诊断信息。
fn pc_status(
    mut out: impl Write,
    network: impl FnOnce() -> std::result::Result<u32, &'static str>,
    storage: impl FnOnce() -> std::result::Result<(u32, u32, u64), &'static str>,
) -> Result<()> {
    let interfaces = network().map_err(|_| Code::Unavailable)?;
    let (mounts, swaps, state_kib) = storage().map_err(|_| Code::Unavailable)?;
    writeln!(
        out,
        "PC STATUS interfaces={interfaces} mounts={mounts} swaps={swaps} state_kib={state_kib}"
    )
    .and_then(|_| out.flush())
    .map_err(|_| Code::Unavailable)
}

fn execute(args: &[String]) -> Result<ExitCode> {
    if args.is_empty() || (args.len() == 1 && matches!(args[0].as_str(), "--help" | "-h")) {
        write_stdout(&usage())?;
        return Ok(ExitCode::SUCCESS);
    }

    match args {
        [command] if command == "pc-status" => {
            pc_status(io::stdout().lock(), pc_net::observe, pc_storage::observe)?;
            return Ok(ExitCode::SUCCESS);
        }
        // Never interpret the reserved command as a database path or subcommand.
        // 禁止将保留命令解释为数据库路径或数据库子命令。
        [path, command, ..] if path == "pc-status" || command == "pc-status" => {
            return Err(Code::InvalidArgument);
        }
        [command] => {
            let prediction = local_command(command, io::stdin().lock())?;
            write_stdout(&prediction.to_string())?;
            return Ok(ExitCode::SUCCESS);
        }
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
        #[cfg(feature = "task-center-html")]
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
    let Ok(args) = env::args_os()
        .skip(1)
        .map(|arg| arg.into_string())
        .collect::<std::result::Result<Vec<_>, _>>()
    else {
        return ExitCode::FAILURE;
    };
    #[cfg(target_os = "linux")]
    if matches!(
        args.first().map(String::as_str),
        Some("system-init" | "system-open" | "system-read" | "system-upgrade")
    ) {
        return system::run(&args);
    }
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

#[cfg(test)]
mod entry_tests {
    use super::*;

    #[test]
    fn pc_status_writes_exact_ascii_from_both_observers() {
        let mut out = Vec::new();
        pc_status(&mut out, || Ok(0), || Ok((0, 0, 65536))).unwrap();
        assert_eq!(
            out,
            b"PC STATUS interfaces=0 mounts=0 swaps=0 state_kib=65536\n"
        );
        out.clear();
        pc_status(&mut out, || Ok(2), || Ok((3, 4, 8192))).unwrap();
        assert_eq!(
            out,
            b"PC STATUS interfaces=2 mounts=3 swaps=4 state_kib=8192\n"
        );
    }

    #[test]
    fn pc_status_never_emits_partial_values_or_source_errors() {
        let mut out = Vec::new();
        assert!(matches!(
            pc_status(&mut out, || Err("private name"), || unreachable!()),
            Err(Code::Unavailable)
        ));
        assert!(matches!(
            pc_status(&mut out, || Ok(1), || Err("private path")),
            Err(Code::Unavailable)
        ));
        assert!(out.is_empty());
    }

    #[test]
    fn pc_status_rejects_other_arguments_before_database_routes() {
        for args in [
            vec!["pc-status", "audit-export"],
            vec!["pc-status", "task-center", "1"],
            vec!["pc-status", "--help"],
            vec!["guest.db", "pc-status"],
        ] {
            let args: Vec<_> = args.into_iter().map(String::from).collect();
            assert!(matches!(execute(&args), Err(Code::InvalidArgument)));
        }
    }

    #[test]
    fn frame_requires_eof_and_reads_only_one_overflow_byte() {
        let full = "61".repeat(96);
        assert_eq!(read_frame(full.as_bytes()).unwrap(), full);
        let oversized = format!("{full}62");
        let mut input = oversized.as_bytes();
        assert!(read_frame(&mut input).is_err());
        assert_eq!(input, b"2");
        assert!(read_frame(&[0xff][..]).is_err());
    }

    #[test]
    fn intent_rejects_trailing_data_and_controls() {
        for frame in ["", "61\n", "6100", "61 62", "6A"] {
            assert!(matches!(
                local_command("intent-hex", frame.as_bytes()),
                Err(Code::InvalidArgument)
            ));
        }
    }

    #[test]
    fn intent_uses_context_budget_without_echoing_input() {
        let result = local_command(
            "intent-hex",
            b"73686f77206d656d6f7279207573616765".as_slice(),
        )
        .unwrap();
        assert_eq!(result["profile"], "context");
        assert_eq!(result["budget_kib"], 8192);
        assert_eq!(result["label"], "system");
        assert!(!result.to_string().contains("show memory usage"));
    }

    #[test]
    fn manifest_and_routes_use_fixed_local_settings() {
        assert_eq!(
            local_command("intent-manifest", io::empty()).unwrap(),
            placement::manifest()
        );
        let frame = b"73686f77206d656d6f7279207573616765".as_slice();
        for (command, operation) in [("route-standard", "standard"), ("route-precise", "precise")] {
            let reply = local_command(command, frame).unwrap();
            assert_eq!(reply["operation"], operation);
            assert_eq!(reply["budget_kib"], 8192);
            assert_eq!(reply["mode"], "LOCAL_ROUTE");
            assert!(!reply.to_string().contains("show memory usage"));
        }
        assert_eq!(
            local_command("route-limited", frame).unwrap(),
            json!({
                "mode":"LOCAL_ROUTE", "operation":"standard", "budget_kib":1024,
                "reason":"NO_MATCH", "dispatches":0, "charge":0
            })
        );
        for command in ["route-standard", "route-precise", "route-limited"] {
            assert!(matches!(
                local_command(command, b"61\n".as_slice()),
                Err(Code::InvalidArgument)
            ));
        }
    }
}
