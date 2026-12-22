"""Read-only consistency check for two stopped Unified trials.
离线核验两组已停止的统一运行记录。只判断一致性，不背书真实性。
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys


BOOTS, TASKS = 21, 49
SPAN_MS, MAX_GAP_MS = 28_800_000, 720_000
MAX_BYTES = 2048
CHECKPOINT = {"allowed", "boots", "build", "completed", "devices", "pins"}
COUNTERS = {"boots", "completed", "reports", "tasks", "denials", "health", "pairings", "span_ms"}
EVIDENCE = COUNTERS | {"mode", "allowed", "offsets_ms", "build"}


class Invalid(ValueError):
    """Fixed diagnostics, without input fields or paths. / 固定诊断，不输出字段值和路径。"""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def local_path(value):
    raw = os.fspath(value)
    path = Path(raw)
    require(path.is_absolute() and ".." not in path.parts and raw == str(path)
            and not raw.startswith(("//", "\\\\")) and len(path.parts) > 1
            and (os.name != "posix" or path.parts[1] not in {"dev", "proc", "sys", "run"}),
            "expected an absolute local path")
    return path


def stamp(info):
    # Reads may update atime. / 读取可能改变访问时间。
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def ordinary(path, directory=False, *, tracked=None):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(info.st_mode) and not getattr(info, "st_reparse_tag", 0), "unsafe path")
    if tracked is not None:
        tracked[path] = stamp(info)
    return info


def read(path, fields, tracked):
    info = ordinary(path, tracked=tracked)
    require(info.st_nlink == 1 and 0 < info.st_size <= MAX_BYTES, "invalid record file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        require(stamp(info) == stamp(os.fstat(stream.fileno())), "record replaced")
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) == info.st_size, "record changed")
    # Match run.write byte for byte, including order and LF. Duplicate keys cannot round trip.
    # 对照 run.write 的排序和换行逐字节检查，重复键无法通过。
    data = json.loads(raw.decode("ascii"))
    require(type(data) is dict and data.keys() == fields
            and raw == (json.dumps(data, sort_keys=True) + "\n").encode("ascii"), "invalid record format")
    return data, raw


def checkpoint(root, build, count, tracked):
    state, _ = read(root / "checkpoint.json", CHECKPOINT, tracked)
    require(state["build"] == build, "different build declaration")
    require(state["allowed"] is True and type(state["boots"]) is int and state["boots"] == count
            and type(state["completed"]) is int
            and state["completed"] == (TASKS if count == 1 else count), "invalid final counters")
    for field, size in (("devices", 16), ("pins", 64)):
        pair = state[field]
        require(type(pair) is dict and pair.keys() == {"desktop", "edge"}
                and all(type(x) is str and re.fullmatch("[a-f0-9]{%d}" % size, x)
                        for x in pair.values()) and len(set(pair.values())) == 2,
                "invalid checkpoint pair")
    return state


def launch(data, mode, boot):
    tasks = TASKS if mode == "endurance" else 1
    require(data["mode"] == mode and data["allowed"] is True, "wrong mode or admission")
    require(all(type(data[key]) is int for key in COUNTERS)
            and data["boots"] == boot and data["tasks"] == tasks
            and data["reports"] == data["completed"] == boot * tasks and data["denials"] == 0,
            "inconsistent launch counters")
    require(0 <= data["health"] <= 32 and 1 <= data["pairings"] <= min(tasks, 32, data["health"] + 1),
            "invalid health or pairing counters")
    stamps = data["offsets_ms"]
    require(type(stamps) is list and len(stamps) == tasks and all(type(t) is int for t in stamps)
            and stamps[0] == 0 and stamps[-1] == data["span_ms"], "invalid completion offsets")
    if mode == "endurance":
        # run.Trial waits until each release time and allows 900 s for startup and overhead.
        # 首次完成后按计划释放后续任务，总时限额外留出 900 秒。
        require(SPAN_MS <= stamps[-1] <= SPAN_MS + 900_000
                and all(t >= i * (SPAN_MS // (TASKS - 1)) for i, t in enumerate(stamps))
                and all(0 < b - a <= MAX_GAP_MS for a, b in zip(stamps, stamps[1:])),
                "invalid endurance schedule")
    return stamps


def layout(root, count):
    names = {f"launch-{index:02d}" for index in range(1, count + 1)}
    with os.scandir(root) as items:
        for index, item in enumerate(items):
            require(index < 128, "unexpected directory entries")
            key = item.name.casefold()
            require(key not in {"pending", "next"}, "unfinished trial")
            require(key != "checkpoint.json" or item.name == key, "ambiguous checkpoint")
            if key.startswith("launch-"):
                require(item.name in names, "unexpected launch")
                names.remove(item.name)
    require(not names, "incomplete trial")


def trial(root, build, mode, digest, tracked):
    count = BOOTS if mode == "once" else 1
    for directory in reversed(root.parents):
        ordinary(directory, directory=True)
    ordinary(root, directory=True, tracked=tracked)
    layout(root, count)
    state = checkpoint(root, build, count, tracked)
    for boot in range(1, count + 1):
        folder = root / f"launch-{boot:02d}"
        ordinary(folder, directory=True, tracked=tracked)
        data, raw = read(folder / "evidence.json", EVIDENCE, tracked)
        require(data["build"] == build, "different launch build")
        stamps = launch(data, mode, boot)
        digest.update(raw)
    return state, stamps


def verify(restarts, endurance, build):
    """Check only stopped local snapshots. / 仅适用于停止写入的本地快照。"""
    require(type(build) is str and re.fullmatch("[a-f0-9]{64}", build), "invalid build digest")
    digest = hashlib.sha256()
    try:
        cold, long_run = local_path(restarts), local_path(endurance)
        require(not cold.is_relative_to(long_run) and not long_run.is_relative_to(cold),
                "overlapping trials")
        tracked = {}
        first, _ = trial(cold, build, "once", digest, tracked)
        second, stamps = trial(long_run, build, "endurance", digest, tracked)
        # A change to an early boot during the second read invalidates both results.
        # 读取第二组时，首组中任何启动记录发生变化都会使整个结果失效。
        require(all(stamp(path.lstat()) == original for path, original in tracked.items()),
                "trial changed")
    except Invalid:
        raise
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        raise Invalid("missing, unreadable or malformed record") from None
    for field in ("devices", "pins"):
        require(set(first[field].values()).isdisjoint(second[field].values()), "reused trial binding")
    return dict(schema="paos.continuity.local.v1", consistency="matched", authenticity="unverified",
                system_cases_run=0, declared_build=build, evidence_sha256=digest.hexdigest(),
                cold=dict(boots=BOOTS, restarts=BOOTS - 1, reports=BOOTS),
                endurance=dict(tasks=len(stamps), span_ms=stamps[-1],
                               max_gap_ms=max(b - a for a, b in zip(stamps, stamps[1:]))))


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # Never echo paths or unexpected labels. / 禁止回显路径和意外标签。
        raise Invalid("invalid arguments")


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("restart_pair")
    parser.add_argument("endurance_root")
    parser.add_argument("--build", required=True, action="append", metavar="MANIFEST_SHA256")
    try:
        args = parser.parse_args(argv)
        require(len(args.build) == 1, "invalid arguments")
        summary = verify(args.restart_pair, args.endurance_root, args.build[0])
    except Invalid as exc:
        print(f"continuity: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
