"""Measure a sequential PAOS local-daemon workload and emit JSON."""

import argparse
import json
from math import ceil
import os
from pathlib import Path
import platform
import sys
import tempfile
import time

from verify_linux_quickstart import require, run, running_daemon


SAMPLES = 100


def timing_summary(durations_ns):
    ordered = sorted(durations_ns)
    return {
        "count": len(ordered),
        **{
            f"p{percentile}_ms": ordered[ceil(len(ordered) * percentile / 100) - 1]
            / 1_000_000
            for percentile in (50, 95, 99)
        },
        "samples_ns": durations_ns,
    }


def measure_pilot(cli, locald, directory):
    db = directory / "pilot.db"
    socket = directory / "paos.sock"
    grant = "grant:measure"
    run(cli, db, "init")
    for index in range(SAMPLES):
        run(locald, "prepare", db, f"run:measure-{index}")
    run(cli, db, "grant", grant, "600", str(SAMPLES))

    calls = [
        (locald, "call", socket, grant, f"run:measure-{index}",
         f"inv:measure-{index}", f"key:measure-{index}")
        for index in range(SAMPLES)
    ]
    fresh, replay = [], []
    receipts = []
    with running_daemon(locald, db, socket) as daemon:
        for call in calls:
            started = time.perf_counter_ns()
            receipt = run(*call)
            fresh.append(time.perf_counter_ns() - started)
            require(receipt["replayed"] is False and receipt["result"]["simulated"] is True
                    and receipt["result"]["temperature"] == 25.3
                    and receipt["run_id"] == call[-3] and receipt["invocation_id"] == call[-2],
                    "unexpected fresh receipt")
            receipts.append(receipt)

        for call, first in zip(calls, receipts, strict=True):
            started = time.perf_counter_ns()
            receipt = run(*call)
            replay.append(time.perf_counter_ns() - started)
            require(receipt == {**first, "replayed": True}, "replayed receipt differs")

        run(cli, db, "revoke", grant)
        denied = run(*calls[0], expected=1)
        require(denied["code"] == "REVOKED", "revoked replay was not denied")
        status = run(cli, db, "status")
        require(status["completed_invocations"] == SAMPLES, "unexpected completion count")
        require(status["consumed_calls"] == SAMPLES, "replays or denial consumed quota")

        memory = Path(f"/proc/{daemon.pid}/status").read_text(encoding="utf-8")
        peak_kib = int(next(line.split()[1] for line in memory.splitlines()
                            if line.startswith("VmHWM:")))
        require(peak_kib > 0, "daemon peak RSS was not recorded")

    return {
        "workload": "Sequential client processes, fresh calls followed by receipt replays",
        "measurement": "Wall time from client spawn through JSON decode",
        "percentile_method": "nearest rank",
        "fresh_invocations": timing_summary(fresh),
        "receipt_replays": timing_summary(replay),
        "daemon_peak_rss_kib": peak_kib,
        "consumed_calls": status["consumed_calls"],
        "completed_invocations": status["completed_invocations"],
        "revoked_replay": denied["code"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin_dir", type=Path)
    args = parser.parse_args()
    require(sys.platform == "linux" and os.geteuid() != 0, "run as an ordinary Linux user")
    bin_dir = args.bin_dir.resolve()
    cli, locald = bin_dir / "paos", bin_dir / "paos-locald"
    require(cli.is_file() and locald.is_file(), "provide a directory with both PAOS binaries")
    with tempfile.TemporaryDirectory(prefix="paos-perf-", dir="/tmp") as directory:
        result = measure_pilot(cli, locald, Path(directory).resolve())
    result["environment"] = {
        "architecture": platform.machine(),
        "kernel": platform.release(),
        "distribution": platform.freedesktop_os_release().get("PRETTY_NAME"),
        "logical_cpus_available": len(os.sched_getaffinity(0)),
        "python": platform.python_version(),
        "revision": os.environ.get("GITHUB_SHA"),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
