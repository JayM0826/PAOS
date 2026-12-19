"""Run selected PAOS host suites in parallel. / 并行运行指定的 PAOS 宿主测试。"""

import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = ("forge", "indicator", "constellation", "pc")
SUITES = (*DEFAULTS, "mesh")
MIB = 1024**2
cancelled = 0


def request_stop(signum, frame):
    # Defer until a newly launched child has been registered.
    # 等待刚启动的子进程登记完毕，再统一停止。
    global cancelled
    cancelled = signum


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def linux_limits(cpus, proc=Path("/proc"), mount=Path("/sys/fs/cgroup")):
    available = re.search(r"^MemAvailable:\s+(\d+) kB$", read(proc / "meminfo"), re.M)
    memory = int(available[1]) // 1024 if available else None

    # A parent cgroup may have a tighter limit. / 上层 cgroup 的限制可能更严格。
    groups = [mount]
    current = re.search(r"^0::/(.*)$", read(proc / "self/cgroup"), re.M)
    if current and ".." not in current[1].split("/"):
        for part in current[1].split("/"):
            if part:
                groups.append(groups[-1] / part)
    for group in groups:
        quota = re.fullmatch(r"(\d+) (\d+)", read(group / "cpu.max"))
        if quota and int(quota[2]):
            cpus = min(cpus, max(1, int(quota[1]) // int(quota[2])))
        limit = read(group / "memory.max")
        if limit.isdecimal():
            used = read(group / "memory.current")
            free = max(0, int(limit) - int(used)) // MIB if used.isdecimal() else 0
            if memory is not None:
                memory = min(memory, free)
    return cpus, memory


def host_limits():
    cpus = os.cpu_count() or 1
    if sys.platform == "linux":
        try:
            cpus = min(cpus, len(os.sched_getaffinity(0)))
        except OSError:
            cpus = 1
        return linux_limits(cpus)
    if os.name == "nt":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                        ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                        ("other", ctypes.c_uint64 * 5)]

        status = MemoryStatus(ctypes.sizeof(MemoryStatus))
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return cpus, status.available // MIB
    return cpus, None


def job_count(requested, suites, cpus, memory_mib):
    # Scheduling estimate only. / 仅用于估算并行度。
    memory_slots = max(1, ((memory_mib or 0) - 512) // 512)
    return max(1, min(requested, len(suites), cpus, memory_slots))


def launch(name, work):
    suite = ROOT / "distribution" / name
    if not suite.is_dir() or suite.is_symlink():
        raise ValueError(f"expected directory distribution/{name}")
    tmp = work / name
    tmp.mkdir(mode=0o700)
    env = dict(os.environ, TMPDIR=str(tmp), TEMP=str(tmp), TMP=str(tmp),
               PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    with (work / f"{name}.log").open("xb") as log:
        return subprocess.Popen(
            [sys.executable, "-B", "-m", "distribution.local.worker", name],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            env=env, start_new_session=os.name == "posix",
        )


def stop(process):
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        elif process.poll() is None:
            # Windows portability runs only. / 仅用于 Windows 移植性检查。
            try:
                tool = Path(os.environ["SystemRoot"]) / "System32/taskkill.exe"
                if not tool.is_absolute():
                    raise ValueError("missing system directory")
                subprocess.run([tool, "/F", "/T", "/PID", str(process.pid)], timeout=5,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, check=True)
            except (KeyError, ValueError, OSError, subprocess.SubprocessError):
                process.kill()
    except ProcessLookupError:
        pass
    process.wait()


def outcome(name, work, code, fail_on_skip):
    # Require both the exit status and a complete unittest result.
    # 进程退出码和 unittest 的完整结果必须同时满足要求。
    result = json.loads(read(work / name / "result.json"))
    if (not isinstance(result, dict) or result.keys() != {"tests", "skipped", "status"}
            or result["status"] not in ("passed", "failed", "empty", "skipped")
            or any(type(result[k]) is not int or result[k] < 0 for k in ("tests", "skipped"))):
        raise ValueError("invalid worker result")
    if code:
        result["status"] = "failed"
    elif result["status"] == "passed":
        if not result["tests"]:
            result["status"] = "empty"
        elif result["skipped"] and fail_on_skip:
            result["status"] = "skipped"
    return result


def run(suites, jobs, timeout, fail_on_skip, work):
    pending = list(suites)
    active = {}
    rows = {}
    try:
        while pending or active:
            while pending and len(active) < jobs and not cancelled:
                name = pending.pop(0)
                started = time.monotonic()
                try:
                    active[name] = (launch(name, work), started)
                except (OSError, ValueError) as exc:
                    rows[name] = dict(status="error", reason=str(exc))
            if cancelled:
                raise SystemExit(128 + cancelled)
            delay = 0.05
            for name, (child, started) in list(active.items()):
                elapsed = time.monotonic() - started
                if elapsed >= timeout:
                    stop(child)
                    row = dict(status="timeout")
                elif child.poll() is None:
                    delay = min(delay, timeout - elapsed)
                    continue
                else:
                    try:
                        row = outcome(name, work, child.returncode, fail_on_skip)
                    except ValueError:
                        row = dict(status="error", reason="missing or invalid worker result")
                rows[name] = dict(row, seconds=round(elapsed, 3), returncode=child.returncode)
                del active[name]
            if active and (not pending or len(active) == jobs):
                time.sleep(delay)
    finally:
        for child, _ in active.values():
            stop(child)

    for name in suites:
        row = rows[name]
        if row["status"] != "passed":
            print(f"[{name}] {row['status']} {row.get('reason', '')}", file=sys.stderr)
            path = work / f"{name}.log"
            if path.exists():
                with path.open("rb") as log:
                    log.seek(max(0, path.stat().st_size - 16384))
                    print(log.read(16384).decode("utf-8", "replace"), file=sys.stderr)
    return [dict(name=name, **rows[name]) for name in suites]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--suite", action="append", choices=SUITES,
                        help="repeat to select suites (default: all available)")
    parser.add_argument("-j", "--jobs", type=int, default=len(SUITES),
                        help="upper bound on simultaneous suites")
    parser.add_argument("--timeout", type=int, default=300, help="seconds per suite (default: 300)")
    parser.add_argument("--fail-on-skip", action="store_true", help="fail even on partial skips")
    parser.add_argument("--json", action="store_true", help="write one JSON report to stdout")
    args = parser.parse_args(argv)
    suites = args.suite
    if suites is None:
        suites = list(DEFAULTS)
        if os.path.lexists(ROOT / "distribution/mesh"):
            suites.append("mesh")
    if len(set(suites)) != len(suites):
        parser.error("select each suite only once")
    if args.jobs < 1 or not 1 <= args.timeout <= 3600:
        parser.error("jobs must be positive and timeout must be 1..3600 seconds")
    cpus, memory = host_limits()
    jobs = job_count(args.jobs, suites, cpus, memory)
    started = time.monotonic()
    rows = []
    error = None
    try:
        with tempfile.TemporaryDirectory(prefix="paos-") as folder:
            rows = run(suites, jobs, args.timeout, args.fail_on_skip, Path(folder).resolve())
    except OSError as exc:
        error = f"temporary workspace: {exc}"
        print(error, file=sys.stderr)
    if cancelled:
        raise SystemExit(128 + cancelled)
    report = dict(jobs=jobs, cpu_limit=cpus, available_mib=memory, suites=rows,
                  seconds=round(time.monotonic() - started, 3),
                  tests=sum(row.get("tests", 0) for row in rows),
                  skipped=sum(row.get("skipped", 0) for row in rows),
                  failed_suites=sum(row["status"] != "passed" for row in rows))
    if error:
        report["error"] = error
    if args.json:
        print(json.dumps(report))
    else:
        print(f"jobs={jobs} cpu_limit={cpus} available_mib={memory}")
        for row in rows:
            print(" ".join(f"{key}={value}" for key, value in row.items()))
        print("tests={tests} skipped={skipped} failed_suites={failed_suites} seconds={seconds}".format(**report))
    return int(bool(report["failed_suites"] or error))


if __name__ == "__main__":
    signal.signal(signal.SIGINT, request_stop)
    if os.name == "posix":
        signal.signal(signal.SIGTERM, request_stop)
    sys.exit(main())
