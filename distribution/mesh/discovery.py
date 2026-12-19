"""Discover candidates on four dedicated local serial channels.
在四条专用本地串口上发现候选节点。
"""
from collections.abc import Callable
import json
import sys
from threading import Lock
import time
from types import MappingProxyType
from typing import NamedTuple


LEASE_SECONDS = 240


class Slot(NamedTuple):
    profile: str
    role: str
    capability: str
    greeting: str


# Only the host supplies the slot. Both servers send the same bytes.
# 槽位仅由宿主指定。两台服务器发送的内容完全相同。
SLOTS = MappingProxyType({
    "edge": Slot("edge", "collector", "READ@1", "READY EDGE"),
    "server-a": Slot("full", "server", "SAMPLE/route-standard@1", "READY SERVER"),
    "server-b": Slot("full", "server", "SAMPLE/route-standard@1", "READY SERVER"),
    "micro": Slot("micro", "indicator", "SHOW@1", "READY MICRO"),
})


def _check_slot(peer: str) -> None:
    if type(peer) is not str or len(peer) > 8 or peer not in SLOTS:
        raise ValueError("UNKNOWN_SLOT")


class Registry:
    """One host run. Observations confer no authority. / 限单次宿主运行，发现不授予权限。"""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic):
        if not callable(clock):
            raise ValueError("INVALID_CLOCK")
        self._clock = clock
        self._last = 0.0
        # Keep expired slots and revocations (None) to prevent renewal by replay.
        # 保留过期槽位及撤销标记（None），阻止重放续期。
        self._seen: dict[str, float | None] = {}
        self._lock = Lock()

    def _now(self) -> float:
        now = self._clock()
        # Bound the clock to finite seconds with whole-second precision.
        # 限制时钟范围，排除非有限值和丢失整秒精度的数值。
        if (type(now) is not int and type(now) is not float) or not self._last <= now < 2**53:
            raise ValueError("INVALID_CLOCK")
        self._last = now
        return now

    def observe(self, peer: str, greeting: str) -> None:
        """Check the untrusted frame after delimiting. / 校验分帧后的不可信报文。"""
        _check_slot(peer)
        if type(greeting) is not str or len(greeting) > 12 or greeting != SLOTS[peer].greeting:
            raise ValueError("INVALID_GREETING")
        with self._lock:
            if peer in self._seen:
                raise ValueError("SLOT_ALREADY_USED")
            self._seen[peer] = self._now()

    def ready(self) -> tuple[str, ...]:
        """Snapshot only. Recheck after waits. / 仅返回快照，等待后须复核。"""
        with self._lock:
            now = self._now()
            return tuple(sorted(peer for peer, start in self._seen.items()
                                if start is not None and now < start + LEASE_SECONDS))

    def require(self, peer: str) -> None:
        """Check local freshness only. / 仅复核本地观测是否有效。"""
        _check_slot(peer)
        if peer not in self.ready():
            raise ValueError("UNAVAILABLE")

    def revoke(self, peer: str) -> None:
        """Exclude even an unseen slot for this run. / 本轮永久排除指定槽位，包括尚未就绪的槽位。"""
        _check_slot(peer)
        with self._lock:
            self._seen[peer] = None


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit(2)
    registry = Registry()
    for slot, frame in (("server-b", "READY SERVER"), ("micro", "READY MICRO"),
                        ("edge", "READY EDGE"), ("server-a", "READY SERVER")):
        registry.observe(slot, frame)
    before = registry.ready()
    registry.revoke("server-a")
    print(json.dumps({"simulation_only": True, "slots": {p: SLOTS[p]._asdict() for p in before},
                      "observed": before,
                      "after_revocation": registry.ready()}, sort_keys=True))
