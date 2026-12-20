"""A single confirmed comparison in the booted system. / 启动系统中的单次授权比较。"""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import time

from distribution.fabric import jobs, runtime
from distribution.fabric.service import Service, log

from . import intelligence
from .frontend import QUERIES
from .state import Receipt, StateError, Store

ROOT = "/persist/session"


def event(message):
    print("ASSIST " + message, flush=True)


def console(*args, timeout):
    return subprocess.run(
        ["/usr/bin/python3", "-EsBu", "-m", "distribution.assistant.frontend", *args],
        stdin=subprocess.DEVNULL, cwd="/", close_fds=True, timeout=timeout, check=False,
    ).returncode


def render(phase, winner):
    if console(phase, winner, timeout=10) != 0:
        raise RuntimeError("display unavailable")
    event(f"{phase} {winner}")
    time.sleep(3)


def sample(role, frame):
    total, available = jobs.parse_sample(frame)
    event(f"{role.upper()} {total} {available}")
    return available


def server(service):
    def probe(request):
        runtime.expect("PROBE 1", request)
        frame = jobs.sample()
        sample("server", frame)
        return frame

    def classify(request):
        jobs.parse_sample(request)
        log(request)
        reply = jobs.classify(request)
        log(reply)
        return reply

    service.serve("probe", probe)
    service.serve("classify", classify)
    service.revoke("desktop")


def compare(service, store, code, cost, remaining):
    def call(peer, action, request, validate):
        if not store.authorized():
            raise PermissionError("expired task")
        return service.call(peer, action, request, validate, authorized=store.authorized)

    runtime.settle(service, {"edge", "server"})
    if not store.authorized():
        raise PermissionError("expired task")
    local = sample("desktop", jobs.sample())
    remote = sample("server", call("server", "probe", "PROBE 1", jobs.parse_sample))
    frame = call("edge", "sample", "READ 1", jobs.parse_sample)
    log(frame)
    total, edge = jobs.parse_sample(frame)
    status = "LOW" if 5 * edge < total else "NORMAL"
    result = call("server", "classify", frame,
                  lambda reply: runtime.expect("RESULT 1 " + status, reply))
    log(result)
    ack = call("edge", "display", result,
               lambda reply: runtime.expect("ACK 1 " + status, reply))
    log(ack)
    service.revoke("server")
    if not service.budget.complete() or not store.authorized():
        raise PermissionError("task not complete")
    # Insertion order breaks ties. The classifier never chooses a device.
    # 相同读数按桌面、边缘、服务器顺序选取。分类器没有选机权限。
    readings = {"desktop": local, "edge": edge, "server": remote}
    winner = max(readings, key=readings.get)
    return Receipt(code, local, edge, remote, status, winner, cost, remaining)


def desktop(service, store):
    status = console("confirm", timeout=90)
    if status not in QUERIES:
        raise PermissionError("confirmation required")
    code, query = QUERIES[status]
    event("APPROVED " + code)
    store.begin()
    cost, remaining = intelligence.route(query, ROOT, store.authorized)
    if (cost, remaining) != (350, 650):
        raise ValueError("unsettled comparison")
    event(f"SYSTEM {cost} {remaining}")
    receipt = compare(service, store, code, cost, remaining)
    store.commit(receipt)
    if store.authorized():
        raise PermissionError("grant remains active")
    event("COMMIT " + receipt.winner)
    if Path("/state/cut").exists():
        # The lab may terminate this VM here. Never display an unobserved result.
        # 仿真可在此切断来宾电源。超时也不得越过断电点。
        time.sleep(30)
        raise TimeoutError("missed power cut")
    render("RESULT", receipt.winner)


def resume(domain):
    store = Store(ROOT, domain)
    receipt = store.restore()
    if store.authorized():
        raise PermissionError("unexpected grant")
    event(f"RECEIPT {receipt.query} {receipt.desktop} {receipt.edge} {receipt.server} "
          f"{receipt.status} {receipt.winner} {receipt.cost} {receipt.remaining}")
    # Prove rejection with a fresh process-local capability set too.
    # 再由全新对象尝试重放，不能只靠当前实例的只读标志。
    replay = Store(ROOT, domain)
    try:
        replay.begin()
    except StateError:
        if not replay.authorized():
            event("DENIED replay")
            render("RESUME", receipt.winner)
            return
    raise PermissionError("replay accepted")


def main(role):
    if (os.getuid(), os.geteuid(), os.getgid(), os.getegid()) != (1101,) * 4 or os.getgroups():
        raise PermissionError("expected guest account")
    if role not in ("desktop", "server", "edge", "resume"):
        raise ValueError("unknown role")
    domain = sha256(Path("/state/ca.crt").read_bytes()).hexdigest()
    log(f"BOOT {role} {domain[:16]}")
    if role == "resume":
        # No discovery, provider or peer credentials on the recovery boot.
        # 恢复启动不建立发现、推理或对端连接。
        resume(domain)
    else:
        with closing(Service(role)) as service:
            Path("/state/peer.key").unlink()
            if role == "desktop":
                desktop(service, Store(ROOT, domain))
            elif role == "server":
                server(service)
            else:
                runtime.edge(service)
            if not service.budget.complete():
                raise RuntimeError("missing receipt")
    log("DONE " + role)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as error:
        log("STOPPED " + type(error).__name__)
        sys.exit(1)
