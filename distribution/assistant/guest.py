"""A single confirmed comparison in the booted system. / 启动系统中的单次授权比较。"""
from contextlib import closing, contextmanager
from hashlib import sha256
import os
from pathlib import Path
import ssl
import subprocess
import sys
import time

from distribution.fabric import jobs, runtime
from distribution.fabric.service import Service, log

from . import core, intelligence
from .frontend import QUERIES
from .core import Receipt

ROOT = "/persist/session"
CA = Path("/state/ca.crt")


def enrollment():
    # Keep the original byte-level lab domain. Identity bindings use DER.
    # 保留原始文件摘要作为实验域标识。身份绑定使用 DER 摘要。
    raw = CA.read_bytes()
    der = ssl.PEM_cert_to_DER_cert(raw.decode("ascii"))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=der)
    if (context.get_ca_certs(binary_form=True) != [der]
            or ssl.DER_cert_to_PEM_cert(der).encode("ascii") != raw):
        raise PermissionError("expected one lab CA")
    return sha256(raw).hexdigest(), sha256(der).hexdigest()


class ObservedTrust:
    """Observe each admitted channel before application data.
    每次连接通过准入后、发送业务数据前采集证书。
    """
    def __init__(self, trust, store):
        self.trust = trust
        self.store = store

    def allowed(self, peer):
        return self.trust.allowed(peer)

    def revoke(self, peer):
        self.trust.revoke(peer)

    @contextmanager
    def client(self, raw, peer):
        with self.trust.client(raw, peer) as channel:
            self.store.observe(peer, channel.getpeercert(binary_form=True))
            yield channel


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
    def call(step, peer, action, request, validate):
        # A previous TLS exchange can outlast discovery. Refresh both directions
        # before claiming each step. Never retry a claim or a service call.
        # 上轮 TLS 交互期间发现记录可能过期。每步领取前刷新双向发现，领取与调用均不重试。
        runtime.settle(service, {peer})
        store.claim(step)
        if not store.authorized():
            raise PermissionError("expired task")
        return service.call(peer, action, request, validate, authorized=store.authorized)

    store.claim("local")
    if not store.authorized():
        raise PermissionError("expired task")
    own = jobs.sample()
    local = sample("desktop", own)
    store.finish(own)
    remote_frame = call("server", "server", "probe", "PROBE 1", jobs.parse_sample)
    remote = sample("server", remote_frame)
    store.finish(remote_frame)
    frame = call("edge", "edge", "sample", "READ 1", jobs.parse_sample)
    log(frame)
    total, edge = jobs.parse_sample(frame)
    status = "LOW" if 5 * edge < total else "NORMAL"
    store.finish(frame)
    result = call("classify", "server", "classify", frame,
                  lambda reply: runtime.expect("RESULT 1 " + status, reply))
    log(result)
    store.finish(result)
    ack = call("display", "edge", "display", result,
               lambda reply: runtime.expect("ACK 1 " + status, reply))
    log(ack)
    service.revoke("server")
    if not service.budget.complete() or not store.authorized():
        raise PermissionError("task not complete")
    # Insertion order breaks ties. The classifier never chooses a device.
    # 相同读数按桌面、边缘、服务器顺序选取。分类器没有选机权限。
    readings = {"desktop": local, "edge": edge, "server": remote}
    winner = max(readings, key=readings.get)
    receipt = Receipt(code, local, edge, remote, status, winner, cost, remaining)
    store.finish(core.ack_record(receipt, ack))
    return receipt


def desktop(service, domain, anchor):
    status = console("confirm", timeout=90)
    if status not in QUERIES:
        raise PermissionError("confirmation required")
    code, query = QUERIES[status]
    event("APPROVED " + code)
    with core.session(ROOT, domain, anchor) as store:
        store.claim("infer")
        cost, remaining = intelligence.route(query, ROOT, store.authorized, ledger=store.ledger)
        if (cost, remaining) != (350, 650):
            raise ValueError("unsettled comparison")
        store.finish(store.ledger.summary(code))
        event(f"SYSTEM {cost} {remaining}")
        trust = service.trust
        service.trust = ObservedTrust(trust, store)
        try:
            receipt = compare(service, store, code, cost, remaining)
        finally:
            service.trust = trust
        if store.restore() != receipt:
            raise core.CoreError("receipt mismatch")
    event("COMMIT " + receipt.winner)
    if Path("/state/cut").exists():
        # The lab may terminate this VM here. Never display an unobserved result.
        # 仿真可在此切断来宾电源。超时也不得越过断电点。
        time.sleep(30)
        raise TimeoutError("missed power cut")
    render("RESULT", receipt.winner)


def resume(domain, anchor):
    with core.session(ROOT, domain, anchor, read_only=True) as store:
        receipt = store.restore()
    event(f"RECEIPT {receipt.query} {receipt.desktop} {receipt.edge} {receipt.server} "
          f"{receipt.status} {receipt.winner} {receipt.cost} {receipt.remaining}")
    event("DENIED replay")
    render("RESUME", receipt.winner)


def main(role):
    if (os.getuid(), os.geteuid(), os.getgid(), os.getegid()) != (1101,) * 4 or os.getgroups():
        raise PermissionError("expected guest account")
    if role not in ("desktop", "server", "edge", "resume"):
        raise ValueError("unknown role")
    domain, anchor = enrollment()
    log(f"BOOT {role} {domain[:16]}")
    if role == "resume":
        # No discovery, provider or peer credentials on the recovery boot.
        # 恢复启动不建立发现、推理或对端连接。
        resume(domain, anchor)
    else:
        with closing(Service(role)) as service:
            Path("/state/peer.key").unlink()
            if role == "desktop":
                desktop(service, domain, anchor)
            else:
                from .peer_core import run_peer
                run_peer(service, domain, server if role == "server" else runtime.edge)
            if not service.budget.complete():
                raise RuntimeError("missing receipt")
    log("DONE " + role)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as error:
        log("STOPPED " + type(error).__name__)
        sys.exit(1)
