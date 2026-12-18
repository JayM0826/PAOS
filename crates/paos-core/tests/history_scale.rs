//! Run with cargo test --locked -p paos-core --test history_scale -- --nocapture.
//! Grow the number of independent pilot runs, keeping each stream at seven events.
//! 增加独立模拟运行数，每条流固定七个事件。耗时仅供观察，不设通过阈值。

use paos_core::Core;
use paos_types::Request;
use serde_json::Value;
use std::path::{Path, PathBuf};
use std::time::{Instant, SystemTime, UNIX_EPOCH};

const RUNS: usize = 100;
const GRANT: &str = "grant:scale";

struct Scratch(PathBuf);

impl Drop for Scratch {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

// Reuse the same open Core and run ID at both sizes. Time only the public
// read, including validation and JSON construction, excluding assertions.
fn median_page_us(core: &mut Core, original: &Value, after: usize) -> u128 {
    let run = original["run_id"].as_str().unwrap();
    let read = |core: &mut Core| core.read_run_events(run, after as i64, 1).unwrap();
    let expected = read(core);
    assert_eq!(expected["high_water"], 7);
    assert_eq!(expected["events"].as_array().unwrap().len(), 1);
    assert_eq!(expected["events"][0], original["events"][after]);
    if after == 0 {
        assert_eq!(expected["next_cursor"], 1);
    } else {
        assert!(expected["next_cursor"].is_null());
    }
    for _ in 0..5 {
        assert_eq!(read(core), expected);
    }
    let mut times = [0; 31];
    for time in &mut times {
        let start = Instant::now();
        let page = read(core);
        *time = start.elapsed().as_micros();
        assert_eq!(page, expected);
    }
    times.sort_unstable();
    times[times.len() / 2]
}

fn measure(core: &mut Core, original: &Value, runs: usize, db: &Path, snapshot: &Path) {
    let first = median_page_us(core, original, 0);
    let last = median_page_us(core, original, 6);
    let start = Instant::now();
    let summary = Core::create_snapshot(db, snapshot).unwrap();
    let export = start.elapsed().as_micros();
    assert_eq!(summary, Core::inspect_snapshot(snapshot).unwrap());
    for key in ["runs", "completed_invocations", "consumed_calls"] {
        assert_eq!(summary["status"][key], runs, "{key}");
    }
    println!(
        "runs={runs} events={} samples_per_page=31 first_median_us={first} last_median_us={last} snapshot_once_us={export}",
        runs * 7
    );
}

#[test]
fn same_run_before_and_after_unrelated_histories_and_replay() {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let dir = std::env::temp_dir().join(format!("paos-history-{}-{nonce}", std::process::id()));
    std::fs::create_dir(&dir).unwrap();
    let scratch = Scratch(dir);
    let db = scratch.0.join("pilot.db");
    let before = scratch.0.join("before.db");
    let after = scratch.0.join("after.db");
    let mut core = Core::initialize_demo(&db).unwrap();
    core.issue_demo_grant(GRANT, 100, 300, RUNS as i64).unwrap();

    let request = Request::demo("inv:scale-0", GRANT);
    let receipt = core.invoke_demo(&request, 101).unwrap();
    assert!(!receipt.replayed);
    let original = core.read_run_events(&receipt.run_id, 0, 7).unwrap();
    assert_eq!(original["events"].as_array().unwrap().len(), 7);
    measure(&mut core, &original, 1, &db, &before);

    for n in 1..RUNS {
        let invocation = format!("inv:scale-{n}");
        let other = core
            .invoke_demo(&Request::demo(&invocation, GRANT), 102)
            .unwrap();
        assert!(!other.replayed);
        let stream = core.read_run_events(&other.run_id, 0, 7).unwrap();
        assert_eq!(stream["history_complete"], true);
        assert_eq!(stream["high_water"], 7);
        assert_eq!(stream["events"].as_array().unwrap().len(), 7);
        assert_eq!(stream["events"][2]["payload"]["invocation_id"], invocation);
    }

    let replay = core.invoke_demo(&request, 103).unwrap();
    assert!(replay.replayed);
    assert_eq!(replay.run_id, receipt.run_id);
    assert_eq!(replay.result, receipt.result);
    assert_eq!(
        core.read_run_events(&receipt.run_id, 0, 7).unwrap(),
        original
    );
    measure(&mut core, &original, RUNS, &db, &after);
    assert_eq!(
        Core::compare_snapshots(&before, &after).unwrap()["continuous"],
        true
    );
}
