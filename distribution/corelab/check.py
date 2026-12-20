"""Exercise the trusted local Rust Core through its command stream.
通过本机受信任的命令流独立验证 Rust Core。
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
import select
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from time import monotonic

from distribution.inference.hardware import _executable


_TIMEOUT = 15
_MAX_REPLY = 128 * 1024
_REFUSALS = ("denied", "invalid", "conflict", "missing", "exhausted")


def _require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def _unique(fields):
    out = dict(fields)
    _require(len(out) == len(fields), "duplicate response field")
    return out


def _non_integer(_):
    raise RuntimeError("unexpected non-integer number")


def _reply(raw):
    _require(0 < len(raw) <= _MAX_REPLY and raw.endswith(b"\n") and raw.count(b"\n") == 1,
             "unexpected Core framing")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                            parse_float=_non_integer, parse_constant=_non_integer)
    except (ValueError, RecursionError):
        raise RuntimeError("invalid Core response") from None
    _require(isinstance(result, dict) and len(result) == 1, "ambiguous Core response")
    # An unavailable or corrupt store cannot satisfy a negative test.
    # 数据库异常不能作为策略拒绝的证据。
    _require(isinstance(result.get("ok"), dict) or result.get("error") in _REFUSALS,
             "unexpected Core outcome")
    return result


class Session:
    """One CLI process against a private test store. / 一条连接只使用一个进程。"""

    def __init__(self, cli, db, *, mode="system-init", owner="domain.lab"):
        _require(sys.platform == "linux" and os.geteuid() != 0, "use an ordinary Linux account")
        _require(mode in ("system-init", "system-open", "system-read", "system-upgrade"), "unsupported mode")
        _executable(str(cli))
        self.args = [str(cli), mode, str(db), owner]

    def __enter__(self):
        self.proc = subprocess.Popen(self.args, cwd="/", env={}, bufsize=0,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        return self

    def __exit__(self, exc, *_):
        p = self.proc
        try:
            if exc is not None:
                p.kill()
            else:
                p.stdin.close()
                _require(p.wait(timeout=_TIMEOUT) == 0 and not p.stdout.read(1),
                         "unexpected Core exit or extra response")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdin.close()
            p.stdout.close()

    def request(self, obj):
        line = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode() + b"\n"
        _require(len(line) <= 4096 and self.proc.stdin.write(line) == len(line),
                 "Core command was not sent")
        deadline = monotonic() + _TIMEOUT
        data = bytearray()
        while b"\n" not in data:
            remaining = deadline - monotonic()
            _require(remaining > 0 and select.select([self.proc.stdout], [], [], remaining)[0],
                     "no Core response before deadline")
            chunk = self.proc.stdout.read(8192)
            _require(chunk and len(data) + len(chunk) <= _MAX_REPLY, "missing or large Core response")
            data.extend(chunk)
        return _reply(data)

    def call(self, op, **fields):
        result = self.request(dict(op=op, **fields))
        if "ok" not in result:
            raise RuntimeError(f"{op} unexpectedly rejected ({result['error']})")
        return result["ok"]

    def reject(self, op, **fields):
        result = self.request(dict(op=op, **fields))
        _require("error" in result, f"{op} unexpectedly accepted")
        return result["error"]


def _single(winners, refusal):
    indexes = [i for i, reply in enumerate(winners) if "ok" in reply]
    _require(len(winners) == 2 and len(indexes) == 1
             and winners[1 - indexes[0]] == {"error": refusal},
             "expected one accepted request and a specific rejection")
    return indexes[0]


def _race(cli, db, refusal, first, second):
    """Synchronize independent clients, with no ordering assumption.
    两个独立进程同步发起请求，任一进程都可以获胜。
    """
    barrier = Barrier(2, timeout=_TIMEOUT)

    def send(session, request):
        barrier.wait()
        return session.request(request)

    with ExitStack() as stack:
        clients = [stack.enter_context(Session(cli, db, mode="system-open")) for _ in range(2)]
        for client in clients:
            client.call("status")
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(send, c, r) for c, r in zip(clients, (first, second))]
            return _single([f.result() for f in futures], refusal)


def _empty(s):
    status = s.call("status")
    for key in ("principals", "services", "tasks", "accounts", "events"):
        _require(type(status[key]) is int and status[key] == 0, "unexpected seed data")


def _bootstrap(s):
    s.reject("status", extra=1)
    s.reject("enroll", id="invalid/id", kind="user")
    s.call("subscribe", id="observer")
    s.call("enroll", id="alice", kind="user")
    s.call("enroll", id="bob", kind="user")
    s.reject("enroll", id="alice", kind="user")
    s.reject("register", id="bad", device="alice", capability="sensor")
    for service in ("sample", "analyze"):
        device = "node." + service
        s.call("enroll", id=device, kind="device")
        s.call("register", id=service, device=device, capability="cap." + service)
        s.reject("grant", id="invalid", actor="alice", service=service, task="idle")
        s.call("start_service", id=service)
    s.call("account", id="budget", actor="alice", limit=100)
    s.call("account", id="other", actor="bob", limit=100)
    _require(s.call("list_services")["services"] == [
        dict(id=name, device="node." + name, capability="cap." + name, state="RUNNING")
        for name in ("analyze", "sample")
    ], "service discovery disagrees with enrollment")


def _queue(s, task, priority, *services):
    steps = []
    for i, service in enumerate(services):
        grant = f"g.{task}.{i}"
        s.call("grant", id=grant, actor="alice", task=task, service=service)
        steps.append(dict(service=service, grant=grant))
    s.reject("submit", id=task, actor="bob", steps=steps, priority=priority)
    s.call("submit", id=task, actor="alice", steps=steps, priority=priority)


def _dispatch(cli, db):
    with Session(cli, db) as s:
        _empty(s)
    with Session(cli, db, mode="system-open") as s:
        _empty(s)
        _bootstrap(s)
        _queue(s, "slow", 1, "sample")
        _queue(s, "first", 9, "sample", "analyze")
        _queue(s, "second", 9, "sample")
        s.reject("claim", id="slow")
        s.reject("claim", id="second")
        s.call("cancel", id="slow")
        s.reject("claim", id="slow")
    # No fresh initialization or domain substitution, even for a read.
    # 不得在现有路径重建数据库，也不得跨域读取。
    for mode, owner, expected in (("system-init", "domain.lab", "conflict"),
                                  ("system-read", "foreign", "denied")):
        result = subprocess.run([cli, mode, db, owner], input=b'{"op":"status"}' + b"\n",
                                env={}, cwd="/", timeout=_TIMEOUT, capture_output=True)
        _require(result.returncode == 1 and not result.stdout
                 and _reply(result.stderr) == {"error": expected}, "unsafe reopen")
    claim = {"op": "claim", "id": "first"}
    _race(cli, db, "denied", claim, claim)
    with Session(cli, db, mode="system-open") as s:
        s.call("check", id="first", index=0)
        s.reject("finish", id="first", index=1, result="out of order")
        s.call("claim", id="second")
        s.call("check", id="second", index=0)
        s.call("check", id="first", index=0)


def _balance(s, expected):
    amount = s.call("balance", account="budget")["remaining"]
    _require(type(amount) is int and amount == expected, "wrong available balance")


def _budget(cli, db):
    keys = [dict(account="budget", task=task, index=0, invocation="bill." + task, binding="a" * 64)
            for task in ("first", "second")]
    winner = _race(cli, db, "exhausted", *(dict(op="reserve", ceiling=80, **k) for k in keys))
    key = keys[winner]
    with Session(cli, db, mode="system-open") as s:
        _balance(s, 20)
        s.reject("reserve", **dict(keys[1 - winner], account="other"), ceiling=1)
        s.reject("start_hold", **dict(key, binding="b" * 64))
        s.call("start_hold", **key)
        s.reject("finish", id=key["task"], index=0, result="unsettled")
        s.reject("settle", **key, actual=81)
        s.call("settle", **key, actual=30)
        events = s.call("status")["events"]
        s.call("settle", **key, actual=30)
        _require(s.call("status")["events"] == events, "duplicate settlement event")
        s.reject("settle", **key, actual=29)
        _balance(s, 70)
        s.call("finish", id="second", index=0, result="ok")
        s.call("finish", id="first", index=0, result="measured")
        _require(s.call("claim", id="first") == {"service": "analyze", "index": 1},
                 "wrong second step")
        s.reject("check", id="first", index=0)
        s.call("finish", id="first", index=1, result="完成")
        s.reject("claim", id="first")
        s.reject("revoke", id="g.first.1")
    return key["invocation"]


def _lifecycle(s):
    _queue(s, "stale", 9, "analyze")
    s.call("fail_service", id="analyze")
    s.reject("claim", id="stale")
    s.call("recover_service", id="analyze")
    s.reject("claim", id="stale")
    _queue(s, "replacement", 1, "analyze")
    s.call("claim", id="replacement")
    s.call("finish", id="replacement", index=0, result="recovered")
    s.call("cancel", id="stale")
    s.reject("uninstall", id="analyze")
    s.call("grant", id="before.stop", actor="alice", service="analyze", task="paused")
    s.call("stop_service", id="analyze")
    s.reject("submit", id="paused", actor="alice", priority=0,
             steps=[dict(service="analyze", grant="before.stop")])
    s.call("uninstall", id="analyze")
    s.reject("start_service", id="analyze")
    s.reject("register", id="analyze", device="node.sample", capability="cap.other")
    _queue(s, "revoked", 2, "sample")
    s.call("claim", id="revoked")
    s.call("revoke", id="g.revoked.0")
    s.reject("check", id="revoked", index=0)
    s.reject("finish", id="revoked", index=0, result="late")
    s.call("interrupt", id="revoked")


class _LostClient(Exception):
    pass


def _restart(cli, db):
    key = dict(account="budget", task="interrupted", index=0,
               invocation="unresolved", binding="c" * 64)
    try:
        with Session(cli, db, mode="system-open") as s:
            _lifecycle(s)
            _queue(s, "interrupted", 1, "sample")
            s.call("claim", id="interrupted")
            s.call("reserve", **key, ceiling=60)
            s.call("start_hold", **key)
            # Force process loss after durable start. No provider is called.
            # 在记录调用开始后终止进程。测试不调用服务商。
            raise _LostClient
    except _LostClient:
        pass

    with Session(cli, db, mode="system-open") as s:
        _balance(s, 10)
        s.reject("claim", id="interrupted")
        s.reject("cancel_hold", **key)
        s.reject("start_hold", **key)
        s.call("interrupt", id="interrupted")
        s.call("retire", id="node.sample")
        s.reject("enroll", id="node.sample", kind="device")
        s.reject("register", id="retired", device="node.sample", capability="cap.other")
        s.reject("claim", id="interrupted")
        s.reject("claim", id="revoked")
        s.reject("finish", id="interrupted", index=0, result="late")
        first = s.call("poll", id="observer", limit=3)["events"]
        _require(len(first) == 3, "missing delivery")
        s.reject("ack", id="observer", seq=first[-1]["seq"] + 1)
        s.call("ack", id="observer", seq=first[0]["seq"])

    with Session(cli, db, mode="system-open") as s:
        repeated = s.call("poll", id="observer", limit=2)["events"]
        _require(repeated == first[1:], "acknowledged cursor lost across restart")
        s.call("ack", id="observer", seq=repeated[-1]["seq"])
        s.reject("ack", id="observer", seq=first[0]["seq"])
    return first


def _verify(cli, db, first, paid):
    # Recover using only CLI queries. Never inspect SQLite internals.
    # 仅使用只读命令核验恢复结果，不依赖数据库内部表结构。
    with Session(cli, db, mode="system-read") as s:
        s.reject("enroll", id="third", kind="user")
        _balance(s, 10)
        bill = s.call("hold", account="budget", invocation=paid)
        _require(bill["state"] == "SETTLED" and bill["ceiling"] == 80 and bill["actual"] == 30,
                 "settlement was lost or altered")
        hold = s.call("hold", account="budget", invocation="unresolved")
        _require(hold["state"] == "STARTED" and hold["ceiling"] == 60 and hold["actual"] is None,
                 "unknown liability was released or settled")
        states = {"first": "DONE", "second": "DONE", "slow": "CANCELLED",
                  "replacement": "DONE", "stale": "CANCELLED",
                  "revoked": "UNKNOWN", "interrupted": "UNKNOWN"}
        for name, state in states.items():
            _require(s.call("inspect", id=name)["state"] == state, "wrong recovered state")
        done = s.call("inspect", id="first", receipts=True)
        _require(done["result"] == "完成" and done["steps"] == [
            {"index": 0, "service": "sample", "result": "measured"},
            {"index": 1, "service": "analyze", "result": "完成"},
        ], "missing receipts after uninstall")
        status = s.call("status")
        _require(status["tasks"] == len(states) and status["accounts"] == 2
                 and status["principals"] == 4 and status["services"] == 2,
                 "unexpected durable inventory")
        events = s.call("events", after=0, limit=3)["events"]
        events.extend(s.call("events", after=3, limit=100)["events"])
        _require(len(events) == status["events"] and events[:3] == first
                 and [e["seq"] for e in events] == list(range(1, len(events) + 1)),
                 "missing or repeated events")
        finished = [e["subject"] for e in events if e["kind"] == "task.completed"]
        _require(finished == ["second", "first", "replacement"], "unexpected completion")
        return {"scope": "trusted-local-core", "events": len(events), "tasks": states,
                "settled_units": bill["actual"], "unresolved_units": hold["ceiling"], "remaining": 10,
                "successful_claims_in_race": 1, "successful_reservations_in_race": 1}


def run(cli):
    with TemporaryDirectory() as tmp:
        db = Path(tmp).resolve() / "core.db"
        _dispatch(cli, db)
        paid = _budget(cli, db)
        first = _restart(cli, db)
        return _verify(cli, db, first, paid)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("cli", type=Path)
    args = parser.parse_args()
    try:
        report = run(args.cli)
    except RuntimeError as exc:
        parser.exit(1, f"Core check failed / 核心验证失败 · {exc}\n")
    except (KeyError, TypeError, IndexError, ValueError, OSError,
            subprocess.SubprocessError) as exc:
        parser.exit(1, f"Core check failed / 核心验证失败 · {type(exc).__name__}\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
