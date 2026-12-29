"""Offline log check for a stopped restarts.sh sequence. / 离线核验冷启与重连日志。

python3 -B -m distribution.unified.recovery_check SEQUENCE BUILD_PIN [LOG_SHA256]

Supplement beta_health with per-stream failure boundaries. The two trials
have independent identities. No volume access, shared clock, LAN proof or
automatic retry. The measured span separates completions, not outage times.
在 beta_health 之外逐流核对故障边界。两组身份独立，不访问卷，无共同时间轴，
不证明实网或自动重试。间隔是两次完成之间的时间，并非断网时长。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
import re
import sys

from cts import continuity

if sys.platform == "linux":
    from . import beta_health as health, reconcile


def _require(condition):
    if not condition:
        raise ValueError("invalid recovery logs")


def _boundary(desktop, edge, boot, routes, reconnect):
    # Validate the ordered routes before passing them to the shared parser.
    # 独立核对序号与路由，再用公共解析器检查完整日志。
    done = [line for line in desktop if line.startswith("RESIDENT DONE")]
    ids = (1, 2) if reconnect else (boot,)
    _require(len(done) == len(ids) and len(routes) == ids[0] - 1)
    for n, line in zip(ids, done):
        match = re.fullmatch(fr"RESIDENT DONE {n} (edge|desktop)", line)
        _require(match)
        routes.append(match[1])
    count, pairs = health._joint(desktop, edge, boot, routes, reconnect)
    # A health tick may expire a discovery without completing a task.
    # 健康检查可使发现失效，发现本身不代表任务完成。
    indices = [i for i, line in enumerate(edge) if line == "UNIFIED PEER PAIRED"]
    if reconnect:
        _require(any(line.startswith("UNIFIED EDGE HEALTH ")
                     for line in edge[indices[0]+1:indices[1]]))
    return count, pairs


def inspect(sequence, pin, expected=None):
    root = continuity.local_path(sequence)
    _require(sys.platform == "linux" and os.geteuid() != 0)
    digest = sha256()
    with ExitStack() as stack:
        checks = []

        def acquire(parent, name, directory=True):
            fd, unchanged = reconcile._open(stack, parent, name, directory=directory)
            checks.append(unchanged)
            return fd

        def read(parent, name, limit=2048):
            fd = acquire(parent, name, False)
            length = os.fstat(fd).st_size
            _require(0 < length <= limit)
            data = os.pread(fd, length+1, 0)
            _require(len(data) == length)
            digest.update(length.to_bytes(4, "big") + data)
            return data

        folder = acquire(reconcile._parent(stack, root, checks), root.name)
        health._names(folder, ("pair", "reconnect"))
        seen = set()
        expired = trailing = 0
        for name, count in (("pair", continuity.BOOTS), ("reconnect", 1)):
            reconnect = name == "reconnect"
            trial = acquire(folder, name)
            acquire(trial, "lock", False)
            launches = [f"launch-{i:02d}" for i in range(1, count+1)]
            health._names(trial, ["lock", "checkpoint.json", "volumes", *launches])
            state = reconcile._record(read(trial, "checkpoint.json"), False)
            _require(state["allowed"] and state["build"] == pin and state["boots"] == count)
            bindings = set(state["devices"].values()) | set(state["pins"].values())
            _require(seen.isdisjoint(bindings))
            seen.update(bindings)
            routes = []
            for boot, child in enumerate(launches, 1):
                launch = acquire(trial, child)
                logs = [health._events(read(launch, role + ".log", 16384),
                                       role, state["devices"][role], boot)
                        for role in ("desktop", "edge")]
                counters = _boundary(*logs, boot, routes, reconnect)
                # The directory still ticks before STOP. A final discovery does
                # not imply a pairing, task or expiry. _joint requires DONE.
                # 停止前仍可发现候选，单列计数，不视为配对、任务或过期。
                pending = int(logs[1][-2] == "UNIFIED PEER FOUND")
                trailing += pending
                expired += logs[1].count("UNIFIED PEER FOUND") - counters[1] - pending
                span = health._launch(read(launch, "evidence.json"), pin, boot, reconnect, *counters)
            _require(len(routes) == state["completed"])
        _require(all(check() for check in checks))
    _require(expected is None or expected == digest.hexdigest())
    return dict(schema="paos.recovery.logs.v1", build=pin, log_sha256=digest.hexdigest(),
                pinned=expected is not None, cold_completions=continuity.BOOTS,
                before=routes[0], after=routes[1], reconnect_completions=2,
                errors_between=1, completion_span_ms=span, pairings=counters[1],
                expired_discoveries=expired, trailing_discoveries=trailing,
                volumes_checked=False, physical="not_run", authenticity="unverified",
                automatic_retry=False)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) not in (2, 3):
        print("Usage: recovery_check SEQUENCE BUILD_PIN [LOG_SHA256]", file=sys.stderr)
        return 2
    try:
        result = inspect(*args)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, IndexError, RecursionError, OverflowError):
        print("Recovery logs unavailable / 无法核对恢复日志", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
