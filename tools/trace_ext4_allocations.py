#!/usr/bin/env python3
"""Capture phase-marked ext4 allocation events from a disposable test image."""

import argparse
import json
import os
import platform
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
import uuid


TRACE_RECORD = re.compile(
    r"^\s*.*-(?P<pid>\d+)\s+\[\s*\d+\].*?\s"
    r"(?P<timestamp>\d+\.\d+):\s+(?P<event>[\w:]+):\s?(?P<payload>.*)$"
)
PHASE_MARKER = re.compile(
    r"PAOS_EXT4_PHASE pid=(\d+) tid=(\d+) phase=([a-z0-9-]+)"
)


def write_control(path, value):
    path.write_text(value, encoding="ascii")


def tracefs_root():
    for line in Path("/proc/mounts").read_text(encoding="ascii").splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[2] == "tracefs":
            return Path(fields[1]), False

    root = Path("/sys/kernel/tracing")
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["mount", "-t", "tracefs", "nodev", str(root)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return root, True


def event_fields(event_dir):
    fields = set()
    for line in (event_dir / "format").read_text(encoding="ascii").splitlines():
        match = re.search(r"\bfield:[^;]+\s+(\w+);", line)
        if match:
            fields.add(match.group(1))
    return fields


def configure_instance(root, mount):
    allocation_dir = root / "events" / "ext4" / "ext4_allocate_blocks"
    free_dir = root / "events" / "ext4" / "ext4_free_blocks"
    required = {
        "ext4_allocate_blocks": {"dev", "ino", "len"},
        "ext4_free_blocks": {"dev", "ino", "count"},
    }
    for event_dir, fields in (
        (allocation_dir, required["ext4_allocate_blocks"]),
        (free_dir, required["ext4_free_blocks"]),
    ):
        if not event_dir.is_dir():
            raise RuntimeError(f"required ext4 tracepoint is unavailable: {event_dir}")
        missing = fields - event_fields(event_dir)
        if missing:
            raise RuntimeError(
                f"{event_dir.name} tracepoint lacks required fields: {sorted(missing)}"
            )

    instance_name = f"paos-ext4-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    instance = root / "instances" / instance_name
    instance.mkdir()
    marker_fd = None
    try:
        write_control(instance / "current_tracer", "nop")
        clocks = (instance / "trace_clock").read_text(encoding="ascii")
        if "mono" not in {token.strip("[]") for token in clocks.split()}:
            raise RuntimeError("the trace instance does not provide the monotonic clock")
        write_control(instance / "trace_clock", "mono")
        cpu_count = max(1, os.cpu_count() or 1)
        buffer_kb = max(256, min(8192, 65536 // cpu_count))
        write_control(instance / "buffer_size_kb", str(buffer_kb))
        write_control(instance / "trace", "\n")
        major, minor = os.major(mount.stat().st_dev), os.minor(mount.stat().st_dev)
        kernel_device_number = (major << 20) | minor
        device_filter = f"dev == {kernel_device_number}"
        for event_name in ("ext4_allocate_blocks", "ext4_free_blocks"):
            event_dir = instance / "events" / "ext4" / event_name
            write_control(event_dir / "filter", device_filter)
            write_control(event_dir / "enable", "1")
        marker_fd = os.open(instance / "trace_marker", os.O_WRONLY)
        write_control(instance / "tracing_on", "1")
        return instance, marker_fd, major, minor, device_filter
    except Exception:
        if marker_fd is not None:
            os.close(marker_fd)
        try:
            write_control(instance / "tracing_on", "0")
        except OSError:
            pass
        for event_name in ("ext4_allocate_blocks", "ext4_free_blocks"):
            try:
                write_control(
                    instance / "events" / "ext4" / event_name / "enable", "0"
                )
            except OSError:
                pass
        try:
            instance.rmdir()
        except OSError:
            pass
        raise


def read_trace_stats(instance):
    problems = []
    for stats_path in sorted((instance / "per_cpu").glob("cpu*/stats")):
        for line in stats_path.read_text(encoding="ascii").splitlines():
            match = re.match(r"(overrun|commit overrun|dropped events):\s*(\d+)", line)
            if match and int(match.group(2)):
                problems.append(f"{stats_path.parent.name} {match.group(1)}={match.group(2)}")
    if not list((instance / "per_cpu").glob("cpu*/stats")):
        raise RuntimeError("tracefs did not expose per-CPU loss counters")
    return problems


def serve_phase_markers(listener, stopping, marker_fd, errors):
    while not stopping.is_set():
        try:
            connection, _ = listener.accept()
        except socket.timeout:
            continue
        except OSError as error:
            if not stopping.is_set():
                errors.append(f"trace marker listener failed: {error}")
            return

        with connection:
            try:
                connection.settimeout(2)
                payload = b""
                while chunk := connection.recv(256):
                    payload += chunk
                    if len(payload) > 256 or stopping.is_set():
                        raise RuntimeError("oversized or late ext4 phase marker")
                marker = payload.decode("ascii")
                if not PHASE_MARKER.fullmatch(marker):
                    raise RuntimeError("test process sent an invalid ext4 phase marker")
                record = payload + b"\n"
                if os.write(marker_fd, record) != len(record):
                    raise RuntimeError("tracefs accepted only part of an ext4 phase marker")
                connection.sendall(b"\x06")
            except Exception as error:
                errors.append(str(error))
                try:
                    connection.sendall(b"\x15")
                except OSError:
                    pass
                return


def summarize_trace(trace, target_device):
    active_phase = {}
    active_counts = {}
    source_pid_by_tid = {}
    intervals = []
    marker_count = 0
    allocation_events = 0
    free_events = 0

    def close_interval(tid, next_phase, end_timestamp):
        old_phase = active_phase[tid]
        counts = active_counts.pop(tid)
        intervals.append(
            {
                "pid": source_pid_by_tid[tid],
                "tid": tid,
                "from_phase": old_phase,
                "to_phase": next_phase,
                "start_trace_seconds": counts.pop("start_trace_seconds"),
                "end_trace_seconds": end_timestamp,
                **counts,
            }
        )

    for line in trace.splitlines():
        match = TRACE_RECORD.match(line)
        if not match:
            continue
        pid = int(match.group("pid"))
        event = match.group("event").strip().split(":")[-1]
        payload = match.group("payload")
        marker = PHASE_MARKER.search(payload)
        if event == "tracing_mark_write" and marker:
            source_pid = int(marker.group(1))
            tid = int(marker.group(2))
            phase = marker.group(3)
            marker_count += 1
            if tid in active_phase and source_pid_by_tid[tid] == source_pid:
                close_interval(tid, phase, match.group("timestamp"))
            source_pid_by_tid[tid] = source_pid
            active_phase[tid] = phase
            active_counts[tid] = {
                "start_trace_seconds": match.group("timestamp"),
                "allocated_blocks": 0,
                "allocation_events": 0,
                "freed_blocks": 0,
                "free_events": 0,
            }
            continue

        device = re.search(r"\bdev\s+(\d+),(\d+)\b", payload)
        if not device or (int(device.group(1)), int(device.group(2))) != target_device:
            continue
        if pid not in active_phase:
            continue
        if event == "ext4_allocate_blocks":
            length = re.search(r"\blen\s+(\d+)\b", payload)
            if not length:
                raise RuntimeError("ext4 allocation event omitted its block length")
            active_counts[pid]["allocated_blocks"] += int(length.group(1))
            active_counts[pid]["allocation_events"] += 1
            allocation_events += 1
        elif event == "ext4_free_blocks":
            count = re.search(r"\bcount\s+(\d+)\b", payload)
            if not count:
                raise RuntimeError("ext4 free event omitted its block count")
            active_counts[pid]["freed_blocks"] += int(count.group(1))
            active_counts[pid]["free_events"] += 1
            free_events += 1

    pairs = {}
    for interval in intervals:
        key = (interval["from_phase"], interval["to_phase"])
        summary = pairs.setdefault(
            key,
            {
                "interval_count": 0,
                "gross_allocated_blocks": 0,
                "max_observed_gross_blocks_per_interval": 0,
                "allocation_events": 0,
                "gross_freed_blocks": 0,
                "free_events": 0,
            },
        )
        summary["interval_count"] += 1
        summary["gross_allocated_blocks"] += interval["allocated_blocks"]
        summary["max_observed_gross_blocks_per_interval"] = max(
            summary["max_observed_gross_blocks_per_interval"], interval["allocated_blocks"]
        )
        summary["allocation_events"] += interval["allocation_events"]
        summary["gross_freed_blocks"] += interval["freed_blocks"]
        summary["free_events"] += interval["free_events"]

    return {
        "phase_marker_count": marker_count,
        "target_device_allocation_event_count": allocation_events,
        "target_device_free_event_count": free_events,
        "intervals": intervals,
        "phase_pairs": [
            {
                "from_phase": key[0],
                "to_phase": key[1],
                **value,
            }
            for key, value in sorted(pairs.items())
        ],
    }


def drop_privileges(username, uid, gid):
    """Discard real, effective and saved root IDs before running caller code or writing reports."""
    if uid <= 0 or gid <= 0:
        raise RuntimeError("expected an ordinary invoking user and group")
    os.initgroups(username, gid)
    os.setresgid(gid, gid, gid)
    os.setresuid(uid, uid, uid)
    if os.getresuid() != (uid,) * 3 or os.getresgid() != (gid,) * 3:
        raise RuntimeError("failed to permanently drop trace supervisor privileges")


def save_reports(prefix, trace, summary):
    """Never resolve the prefix or replace an existing report, including dangling links."""
    if os.geteuid() == 0:
        raise RuntimeError("refusing to write reports as root")
    trace_path = prefix.with_name(prefix.name + ".trace")
    summary_path = prefix.with_name(prefix.name + ".json")
    # Check the pair before creating either. Exclusive opens enforce this even on a race.
    for path in (trace_path, summary_path):
        if os.path.lexists(path):
            raise FileExistsError(f"report path already exists: {path}")
    with (trace_path.open("x", encoding="utf-8") as raw,
          summary_path.open("x", encoding="utf-8") as report):
        raw.write(trace)
        json.dump(summary, report, ensure_ascii=False, indent=2)
        report.write("\n")
    print(f"PAOS_EXT4_TRACE_SUMMARY {summary_path}")
    print(f"PAOS_EXT4_TRACE_RAW {trace_path}")


def main():
    import pwd

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mount", required=True, type=Path)
    parser.add_argument("--mount-profile", required=True, choices=("default", "noatime"))
    parser.add_argument("--artifact-prefix", required=True, type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("provide a command after --")
    if os.geteuid() != 0:
        raise RuntimeError("run this fixture-only trace supervisor through sudo")
    uid_text, gid_text = os.environ.get("SUDO_UID"), os.environ.get("SUDO_GID")
    if not uid_text or not gid_text:
        raise RuntimeError("SUDO_UID and SUDO_GID are required to run tests as the invoking user")
    uid, gid = int(uid_text), int(gid_text)
    if uid <= 0 or gid <= 0:
        raise RuntimeError("expected an ordinary invoking user and group")
    user = pwd.getpwuid(uid)
    mount = args.mount.resolve(strict=True)
    if not mount.is_dir():
        raise RuntimeError(f"ext4 fixture is not a directory: {mount}")
    mount_options = subprocess.run(
        ["findmnt", "--noheadings", "--output", "OPTIONS", "--target", str(mount)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip().split(",")
    if not mount_options or mount_options == [""]:
        raise RuntimeError("findmnt returned no mount options for the ext4 fixture")
    if args.mount_profile == "noatime" and "noatime" not in mount_options:
        raise RuntimeError("requested noatime profile is absent from mounted options")
    # Keep all privileged socket operations in a fresh root-owned directory.
    # The caller-supplied report path is only used after tracefs cleanup and demotion.
    with tempfile.TemporaryDirectory(prefix="paos-trace-", dir="/tmp") as private:
        trace, stats_problems, major, minor, device_filter, marker_errors, returncode = capture(
            mount, command, user, uid, gid, Path(private) / "markers.sock"
        )
    drop_privileges(user.pw_name, uid, gid)
    os.umask(0o077)
    observation = summarize_trace(trace, (major, minor))
    summary = {
        "schema": "paos-ext4-allocation-observation-v2",
        "fixture_mount": str(mount),
        "mount_profile": args.mount_profile,
        "mount_options": mount_options,
        "device_major": major,
        "device_minor": minor,
        "kernel_event_filter": device_filter,
        "filesystem_block_bytes": os.statvfs(mount).f_frsize,
        "kernel_release": platform.release(),
        "architecture": platform.machine(),
        "trace_clock": "mono",
        "buffer_loss": stats_problems,
        "measurement_scope": (
            "Observed ext4 block-allocation/free tracepoints on the disposable fixture, "
            "attributed only to the task that emitted each phase marker and to intervals "
            "between markers. Allocation-event counts include failed attempts when the "
            "kernel emits a zero-length event; allocated block totals sum reported lengths. "
            "Other tasks such as asynchronous writeback are not attributed. These are "
            "observations, not total filesystem peaks or universal upper bounds."
        ),
        **observation,
    }
    save_reports(args.artifact_prefix, trace, summary)

    errors = []
    if returncode:
        errors.append(f"test command exited with status {returncode}")
    errors.extend(marker_errors)
    if stats_problems:
        errors.append("trace buffer lost events: " + ", ".join(stats_problems))
    if returncode == 0:
        if observation["phase_marker_count"] != 63:
            errors.append(
                "expected 63 phase trace markers, got "
                f"{observation['phase_marker_count']}"
            )
        if len(observation["intervals"]) != 54:
            errors.append(
                f"expected 54 phase intervals, got {len(observation['intervals'])}"
            )
        if observation["target_device_allocation_event_count"] == 0:
            errors.append("no target-device ext4 allocation events were captured")
        pair_counts = {
            (item["from_phase"], item["to_phase"]): item["interval_count"]
            for item in observation["phase_pairs"]
        }
        required_interval_counts = {
            ("reserve-temp-created", "reserve-fallocated"): 5,
            ("recovery-before-transaction", "recovery-transaction-committed"): 3,
            ("recovery-before-commit-enospc", "recovery-write-full-rolled-back"): 2,
            ("degraded-sidecar-marker-verified", "degraded-database-audit-committed"): 2,
        }
        for pair, expected_count in required_interval_counts.items():
            actual_count = pair_counts.get(pair, 0)
            if actual_count != expected_count:
                errors.append(
                    f"expected {expected_count} intervals for {pair}, got {actual_count}"
                )
        reserve_window = next(
            (
                item
                for item in observation["phase_pairs"]
                if (item["from_phase"], item["to_phase"])
                == ("reserve-temp-created", "reserve-fallocated")
            ),
            None,
        )
        if reserve_window and reserve_window["gross_allocated_blocks"] == 0:
            errors.append("the reserve fallocate interval contained no allocation blocks")
    if errors:
        raise RuntimeError("; ".join(errors))
    return 0


def capture(mount, command, user, uid, gid, marker_path):
    trace_root, mounted_here = tracefs_root()
    instance = None
    marker_fd = None
    marker_listener = None
    marker_thread = None
    marker_stopping = threading.Event()
    marker_errors = []
    try:
        instance, marker_fd, major, minor, device_filter = configure_instance(
            trace_root, mount
        )
        marker_listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        marker_listener.bind(str(marker_path))
        os.chmod(marker_path, 0o600)
        os.chown(marker_path, uid, gid)
        marker_path.parent.chmod(0o711)
        marker_listener.listen(16)
        marker_listener.settimeout(0.2)

        env = os.environ.copy()
        env["PAOS_EXT4_TRACE_MARKER_SOCKET"] = str(marker_path)
        env["USER"] = user.pw_name
        env["LOGNAME"] = user.pw_name

        process = subprocess.Popen(
            command,
            cwd=Path.cwd(),
            env=env,
            preexec_fn=lambda: drop_privileges(user.pw_name, uid, gid),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        marker_thread = threading.Thread(
            target=serve_phase_markers,
            args=(marker_listener, marker_stopping, marker_fd, marker_errors),
            name="paos-ext4-trace-markers",
        )
        marker_thread.start()
        stdout, stderr = process.communicate()
        marker_stopping.set()
        marker_listener.close()
        marker_thread.join(timeout=5)
        if marker_thread.is_alive():
            marker_errors.append("trace marker listener did not stop after the test process")
        sys.stdout.buffer.write(stdout)
        sys.stderr.buffer.write(stderr)
        sys.stdout.flush()
        sys.stderr.flush()
        write_control(instance / "tracing_on", "0")
        trace = (instance / "trace").read_text(encoding="ascii", errors="replace")
        stats_problems = read_trace_stats(instance)
        return trace, stats_problems, major, minor, device_filter, marker_errors, process.returncode
    finally:
        marker_stopping.set()
        if marker_listener is not None:
            marker_listener.close()
        if marker_thread is not None and marker_thread.is_alive():
            marker_thread.join(timeout=5)
        if marker_fd is not None:
            os.close(marker_fd)
        if instance is not None:
            try:
                write_control(instance / "tracing_on", "0")
            except OSError:
                pass
            for event_name in ("ext4_allocate_blocks", "ext4_free_blocks"):
                try:
                    write_control(
                        instance / "events" / "ext4" / event_name / "enable", "0"
                    )
                except OSError:
                    pass
            try:
                instance.rmdir()
            except OSError:
                pass
        if mounted_here:
            subprocess.run(["umount", str(trace_root)], check=False)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError, ValueError) as error:
        print(f"ext4 trace capture failed: {error}", file=sys.stderr)
        raise SystemExit(1)
