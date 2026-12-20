"""Private Rust Core session for one enrolled lab task.
供已登记的实验任务使用的私有 Rust Core 会话。
"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import select
import subprocess
import time

from ..fabric.jobs import parse_sample
from ..inference.budget import BudgetUncertain

CLI = "/bin/paos"
_TASK = "comparison"
_ACTOR = "operator"
_ACCOUNT = "memory"
_SERVICES = {
    "infer": "desktop",
    "local": "desktop",
    "server": "server",
    "edge": "edge",
    "classify": "server",
    "display": "edge",
}


class CoreError(RuntimeError):
    """Invalid record or unavailable authority. / 记录不符或授权不可用。"""


class Denied(CoreError):
    """An explicit denial from a live Core. / 正在运行的核心明确拒绝。"""


def _require(condition):
    if not condition:
        raise CoreError("invalid Core response")


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Client:
    """One private pipe per role. No retries on uncertain outcomes.
    每个角色一对私有管道。结果未知时禁止重试。
    """
    def __init__(self, path, domain, *, read_only=False):
        _require(Path(path).is_absolute() and re.fullmatch("[a-f0-9]{64}", domain))
        self.args = [CLI, "system-read" if read_only else "system-init", path, domain]
        self.proc = None

    def __enter__(self):
        _require(self.proc is None)
        self.proc = subprocess.Popen(
            self.args, env={}, cwd="/", close_fds=True, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        return self

    def __exit__(self, exc_type, *_):
        self.proc.stdin.close()
        try:
            status = self.proc.wait(timeout=5)
            if exc_type is None:
                _require(status == 0 and not self.proc.stdout.read(1))
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            raise CoreError("Core exit timeout") from None
        finally:
            self.proc.stdout.close()

    def _exchange(self, command):
        # Only local, bounded requests. Never send a peer frame as a command.
        # 仅允许有长度上限的本地请求，不把对端报文当作命令。
        data = _encode(command).encode("ascii") + b"\n"
        _require(len(data) <= 4096 and self.proc.stdin.write(data) == len(data))
        deadline = time.monotonic() + 10
        answer = bytearray()
        while not answer.endswith(b"\n"):
            delay = deadline - time.monotonic()
            _require(delay > 0 and select.select([self.proc.stdout], [], [], delay)[0])
            part = os.read(self.proc.stdout.fileno(), 4096)
            _require(part and len(answer) + len(part) <= 16384)
            answer.extend(part)
        _require(answer.count(b"\n") == 1)
        return json.loads(answer)

    def call(self, op, **fields):
        try:
            response = self._exchange(dict(op=op, **fields))
        except (OSError, CoreError, ValueError):
            # Never consume a late answer as the response to another operation.
            # 迟到的应答不能用作下一次调用的回执。
            self.proc.kill()
            raise CoreError("Core connection failed") from None
        if response == {"error": "denied"}:
            raise Denied("Core denied request")
        _require(type(response) is dict and set(response) == {"ok"})
        return response["ok"]


class Ledger:
    """Adapt inference reservation callbacks to the active Rust step.
    将推理预算回调绑定到活动的 Rust 步骤。
    """
    def __init__(self, client):
        self.client = client

    def remaining(self):
        return self.client.call("balance", account=_ACCOUNT)["remaining"]

    def details(self, invocation):
        return self.client.call("hold", account=_ACCOUNT, invocation=invocation)

    def state(self, invocation):
        return self.details(invocation)["state"]

    def _update(self, op, invocation, binding, **extra):
        try:
            reply = self.client.call(op, account=_ACCOUNT, task=_TASK, index=0,
                                     invocation=invocation, binding=binding, **extra)
            _require(reply == {})
        except Denied:
            raise
        except CoreError:
            # A lost reply can hide a committed hold. Do not cancel or retry it.
            # 丢失回复时预留可能已提交，禁止自动取消或重试。
            raise BudgetUncertain("Core ledger update unconfirmed") from None

    def reserve(self, invocation, binding, ceiling):
        self._update("reserve", invocation, binding, ceiling=ceiling)

    def start(self, invocation, binding):
        self._update("start_hold", invocation, binding)

    def cancel(self, invocation, binding):
        self._update("cancel_hold", invocation, binding)

    def settle(self, invocation, binding, actual):
        self._update("settle", invocation, binding, actual=actual)

    def summary(self, code):
        _require(code in ("compare", "show") and self.remaining() == 650)
        names = [f"assistant.eval.{n}" for n in range(1, 7)] + ["assistant." + code]
        bindings = []
        for name in names:
            item = self.details(name)
            _require(item["state"] == "SETTLED" and item["task"] == _TASK and item["index"] == 0
                     and item["ceiling"] == 320 and item["actual"] == 50
                     and re.fullmatch("[0-9a-f]{64}", item["binding"]))
            bindings.append(item["binding"])
        _require(len(set(bindings)) == len(names))
        return _encode([code, "system", sha256(_encode(bindings).encode()).hexdigest()])


@dataclass(frozen=True)
class Receipt:
    query: str
    desktop: int
    edge: int
    server: int
    status: str
    winner: str
    cost: int
    remaining: int


class Comparison:
    def __init__(self, client, anchor):
        self.client = client
        self.ledger = Ledger(client)
        self.anchor = anchor
        self.index = 0
        self.active = False
        self.observed = None

    def _verify(self, name, pin):
        _require(self.client.call("verify_identity", id=name, epoch=1, fingerprint=pin) == {})

    def observe(self, peer, der):
        # Evidence only. The authenticated channel supplies the leaf after Fabric admission.
        # 仅供核验。由通过 Fabric 准入的连接提供叶证书。
        _require(self.active and self.observed is None and self.index >= 2
                 and peer == tuple(_SERVICES.values())[self.index] and type(der) is bytes and der)
        name, pin = "seen." + peer, sha256(der).hexdigest()
        if self.index in (2, 3):
            _require(self.client.call("bind_identity", id=name, fingerprint=pin) == {})
        self._verify(name, pin)
        self.observed = peer

    def prepare(self):
        send = self.client.call
        for device in ("anchor", "seen.server", "seen.edge"):
            send("enroll", id=device, kind="device")
        _require(send("bind_identity", id="anchor", fingerprint=self.anchor) == {})
        self._verify("anchor", self.anchor)
        send("enroll", id=_ACTOR, kind="user")
        for device in ("desktop", "edge", "server"):
            send("enroll", id=device, kind="device")
        steps = []
        for service, device in _SERVICES.items():
            grant = "permit." + service
            send("register", id=service, device=device, capability="memory." + service)
            send("start_service", id=service)
            send("grant", id=grant, actor=_ACTOR, task=_TASK, service=service)
            steps.append(dict(service=service, grant=grant))
        send("account", id=_ACCOUNT, actor=_ACTOR, limit=1000)
        send("submit", id=_TASK, actor=_ACTOR, priority=1, steps=steps)

    def claim(self, name):
        claim = self.client.call("claim", id=_TASK)
        _require(claim == {"service": name, "index": self.index} and type(claim["index"]) is int)
        self.active = True

    def authorized(self):
        return self.client.call("check", id=_TASK, index=self.index) == {}

    def finish(self, result):
        if self.index >= 2:
            _require(self.observed == tuple(_SERVICES.values())[self.index])
        self.client.call("finish", id=_TASK, index=self.index, result=result)
        self.active = False
        self.observed = None
        self.index += 1

    def restore(self):
        # Cross-check every stored decision against the underlying observations.
        # 逐步复核决定与原始读数，绝不调用推理、采样或对端。
        self._verify("anchor", self.anchor)
        for name in ("anchor", "seen.server", "seen.edge"):
            identity = self.client.call("identity", id=name)
            _require(identity == {"kind": "device", "state": "ACTIVE", "epoch": 1}
                     and type(identity["epoch"]) is int)
        row = self.client.call("inspect", id=_TASK, receipts=True)
        _require(row["state"] == "DONE" and row["next"] == len(_SERVICES)
                 and len(row["steps"]) == len(_SERVICES))
        outputs = []
        for index, (step, name) in enumerate(zip(row["steps"], _SERVICES, strict=True)):
            _require(step["service"] == name and step["index"] == index)
            outputs.append(step["result"])
        approved, local, remote, sensor, classification, final = outputs
        code = json.loads(approved)[0]
        _require(approved == self.ledger.summary(code))
        total, edge = parse_sample(sensor)
        status = "LOW" if edge * 5 < total else "NORMAL"
        readings = {"desktop": parse_sample(local)[1], "edge": edge, "server": parse_sample(remote)[1]}
        receipt = Receipt(code, **readings, status=status, winner=max(readings, key=readings.get),
                          cost=350, remaining=650)
        _require(classification == "RESULT 1 " + status and row["result"] == final
                 and final == ack_record(receipt, "ACK 1 " + status))
        try:
            self.client.call("check", id=_TASK, index=len(_SERVICES) - 1)
        except Denied:
            return receipt
        raise CoreError("completed step still granted")


def ack_record(receipt, ack):
    return _encode({"receipt": asdict(receipt), "ack": ack})


@contextmanager
def session(root, domain, anchor, *, read_only=False):
    db = Path(root) / "core.db"
    with Client(db, domain, read_only=read_only) as client:
        info = client.call("store_info")
        _require(info == {"version": 2, "archived": False}
                 and type(info["version"]) is int and info["archived"] is False)
        task = Comparison(client, anchor)
        if not read_only:
            task.prepare()
        try:
            yield task
        except Exception:
            # Preserve the existing exception and any unknown charge. A lost pipe
            # may leave RUNNING, which also cannot be claimed again.
            # 保留原错误与未决预留。管道断开可能留下运行中状态，禁止重领。
            if task.active and client.proc.poll() is None:
                try:
                    client.call("interrupt", id=_TASK, index=task.index)
                except CoreError:
                    pass
            raise
