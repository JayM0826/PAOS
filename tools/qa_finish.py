"""Finalize a single fresh virtual run. / 核对单次全新虚拟运行并写入完成标记。"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
from runpy import run_path
import sys


# Under -I, load only the standalone checker in the same archived tree.
# 隔离模式下只从同一导出树加载独立诊断模块。
_CHECKER = Path(__file__).resolve().parents[1] / "distribution/unified/reconcile.py"
locked_diagnosis = run_path(str(_CHECKER))["locked_diagnosis"]


def require(ok):
    if not ok:
        raise ValueError("inconsistent run evidence")


def _summary(job, commit, pin, mode):
    def read(name):
        return (job / name).read_text(encoding="utf-8")

    count = {"smoke": 2, "reconnect": 2, "endurance": 49}[mode]
    require(re.fullmatch("[0-9a-f]{40}", commit) and re.fullmatch("[0-9a-f]{64}", pin))
    require(all(read(key) == value + "\n" for key, value in
                (("commit", commit), ("pin", pin), ("mode", mode))))
    state = json.loads(read("pair/checkpoint.json"))
    rows = read("results.jsonl").splitlines()
    last = json.loads(rows[-1])
    require(last == json.loads(read("pair/launch-01/evidence.json")))
    require(state["build"] == last.get("build") == pin and last["mode"] == mode)
    for record in (state, last):
        for key, n in (("boots", 1), ("completed", count)):
            require(type(record[key]) is int and record[key] == n)
        require(record["allowed"] is (mode != "smoke"))
    require(last["tasks"] == last["reports"] == count)
    stamps = last["offsets_ms"]
    require(len(stamps) == count and stamps[0] == 0 and stamps[-1] == last["span_ms"])
    if mode == "endurance":
        require(stamps[-1] >= 28800000 and all(0 < b-a <= 720000 for a, b in zip(stamps, stamps[1:])))
        require([json.loads(row) for row in rows[:-1]] ==
                [dict(task=i, offset_ms=s) for i, s in enumerate(stamps, 1)])
    else:
        require(len(rows) == 1)
    return {k: last[k] for k in ("mode", "tasks", "reports", "span_ms")}


def finish(job, commit, pin, mode):
    import fcntl

    pair, temp, marker = job / "pair", job / ".pass.tmp", job / "PASS"
    with ExitStack() as stack:
        require(not os.path.lexists(marker))
        with locked_diagnosis(pair, pin) as report:
            require(report["state"] == "checkpoint_match" and report["automatic_retry"] is False)
            # Keep both writer exclusions through publication, even after the
            # checker's final path checks. / 退出复检后仍阻止启动器和配发模块写入。
            for path in (pair / "lock", pair / "volumes"):
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOATIME
                guard = os.open(path, flags)
                stack.callback(os.close, guard)
                fcntl.flock(guard, fcntl.LOCK_SH | fcntl.LOCK_NB)
            summary = _summary(job, commit, pin, mode)
            with temp.open("x", encoding="ascii") as stream:
                stream.write(f"{commit} {pin} {mode}\n")
                stream.flush()
                os.fsync(stream.fileno())
            # A broken stream or failed context exit must never publish PASS.
            # 输出失败或上下文退出复检失败都不能发布 PASS。
            print(json.dumps(summary), flush=True)
        require(not any(os.path.lexists(path) for path in (pair / "pending", pair / "next", marker)))
        fd = os.open(job, os.O_DIRECTORY | os.O_RDONLY)
        stack.callback(os.close, fd)
        os.replace(temp, marker)
        try:
            os.fsync(fd)
        except OSError:
            marker.unlink()
            raise


if __name__ == "__main__":
    try:
        finish(Path(sys.argv[1]), *sys.argv[2:])
    except (OSError, IndexError, KeyError, TypeError, ValueError, RuntimeError, OverflowError):
        sys.exit("Incomplete run evidence / 运行证据不完整")
