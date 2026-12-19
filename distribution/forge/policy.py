"""One trusted offline lab exchange. / 可信本地实验的一次性离线交互。"""
import json
import sys
from threading import Lock
import time
from typing import NamedTuple


class Service(NamedTuple):
    endpoint: str
    target: str
    role: str
    image: str
    capability: str


# Relay keys and local capability revisions, never inferred from a Profile.
# 使用固定中继端点和实验能力版本。运行规格本身不授予权限。
ROUTE = (
    Service("desktop", "qemu-x86_64", "desktop", "desktop.gz", "REQUEST@1"),
    Service("edge", "qemu-x86_64", "collector", "edge.gz", "READ@1"),
    Service("server", "qemu-x86_64", "server", "server.gz", "SAMPLE/route-standard@1"),
    Service("micro", "mps2-an385", "indicator", "indicator.elf", "SHOW@1"),
)
MAX_KIB = 768 * 1024  # Fixed guest RAM in constellation/machines.py. / 来宾实际内存上限。


class Policy(NamedTuple):
    """Trusted fixture. Variants can only restrict it. / 仅允许收紧实验策略。"""
    requester: str = "desktop"
    domain: str = "forge-lab"
    task: int = 1
    epoch: int = 1
    term: int = 1
    read_memory: bool = True
    sample_to_server: bool = True
    result_to_desktop: bool = True
    status_to_micro: bool = True
    reports: int = 1


LAB = Policy()
# Recheck each protected dispatch, including the later read by the reopened panel.
# 各次发送以及桌面恢复后的读取都须单独复核权限。
_NEXT = {"edge": "server", "server": "decision", "micro": "awaiting_ack",
         "desktop": "restore", "restore": "delivery"}


def select(services: tuple[Service, ...]) -> tuple[Service, ...]:
    """Select the unique pinned route or stop. / 按固定身份选路，缺失或歧义时停止。"""
    if type(services) is not tuple or len(services) > 8:
        raise ValueError("NO_MATCH")
    by_endpoint = {}
    for item in services:
        if (type(item) is not Service or len(item) != len(Service._fields)
                or any(type(value) is not str or not 1 <= len(value) <= 64 for value in item)
                or item.endpoint in by_endpoint):
            raise ValueError("NO_MATCH")
        by_endpoint[item.endpoint] = item
    selected = tuple(by_endpoint.get(pin.endpoint) for pin in ROUTE)
    if selected != ROUTE:
        raise ValueError("NO_MATCH")
    return selected


class Session:
    """One report credit in this process. No transport. / 进程内单次额度，无传输功能。"""

    def __init__(self, *, services=ROUTE, policy=LAB):
        self._services = services
        self._policy = policy
        self._deadline = time.monotonic_ns() + 240_000_000_000
        self._state = ("new", "")
        self._lock = Lock()

    def __getstate__(self):
        # A shallow copy would duplicate the allowance. / 浅复制会复制剩余额度。
        raise ValueError("TRANSIENT_SESSION")

    def _take(self, expected):
        # Consume before validation. Any error closes the exchange, even a bad ACK.
        # 校验前消耗当前步骤，错误回执也会终止会话。
        phase, status = self._state
        self._state = ("closed", "")
        if phase == "revoked":
            raise ValueError("REVOKED")
        if phase != expected:
            raise ValueError("OUT_OF_ORDER")
        if time.monotonic_ns() >= self._deadline:
            raise ValueError("EXPIRED")
        policy = self._policy
        if (type(policy) is not Policy or len(policy) != len(LAB)
                or any(type(a) is not type(b) for a, b in zip(policy, LAB))):
            raise ValueError("DENIED")
        if policy.reports != 1:
            raise ValueError("BUDGET")
        if policy != LAB:
            raise ValueError("DENIED")
        select(self._services)
        return status

    def start(self) -> None:
        """Preflight before the relay sends READ. / 发送 READ 前预检。"""
        with self._lock:
            self._take("new")
            self._state = ("edge", "")

    def authorize(self, action: str) -> None:
        """Call after any waits, immediately before dispatch. / 等待结束、实际发送前调用。"""
        with self._lock:
            if type(action) is not str or action not in _NEXT:
                self._state = ("closed", "")
                raise ValueError("NO_MATCH")
            status = self._take(action)
            self._state = (_NEXT[action], status)

    def decide(self, total: int, available: int, status: str) -> str:
        with self._lock:
            self._take("decision")
            if (type(total) is not int or type(available) is not int
                    or not 1 <= total <= MAX_KIB or not 0 <= available <= total):
                raise ValueError("INVALID_SAMPLE")
            expected = "LOW" if 5 * available < total else "NORMAL"
            if type(status) is not str or status != expected:
                raise ValueError("INVALID_RESULT")
            self._state = ("micro", expected)
            return f"SHOW 1 {expected}"

    def confirm(self, line: str) -> dict:
        """Micro ACK only. Withhold publication until delivered(). / 暂存回执，交付后方可发布。"""
        with self._lock:
            status = self._take("awaiting_ack")
            if type(line) is not str or line != f"ACK 1 {status}":
                raise ValueError("UNCONFIRMED")
            self._state = ("desktop", "")
            return {"task": 1, "status": status, "ack": line}

    def delivered(self) -> None:
        """Finish only after the relay verifies Desktop readback. / 中继核验桌面回读后结束。"""
        with self._lock:
            self._take("delivery")

    def revoke(self) -> None:
        with self._lock:
            self._state = ("revoked", "")

    def abort(self) -> None:
        """Discard an uncertain exchange without retry. / 结果不明时终止，禁止重试。"""
        with self._lock:
            self._state = ("closed", "")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit(2)
    # Synthetic boundary case only. / 只演示合成边界样本。
    route = select(ROUTE)
    session = Session(services=route)
    session.start()
    session.authorize("edge")
    session.authorize("server")
    command = session.decide(100, 20, "NORMAL")
    session.authorize("micro")
    receipt = session.confirm("ACK 1 NORMAL")
    session.authorize("desktop")
    session.authorize("restore")
    session.delivered()
    print(json.dumps({"simulation_only": True, "route": [item._asdict() for item in route],
                      "command": command, "receipt": receipt}, sort_keys=True))
