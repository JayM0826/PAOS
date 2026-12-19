"""One trusted host, one memory report. / 可信宿主的一次内存报告调度。"""

from contextlib import contextmanager
from threading import Lock
import time
from typing import NamedTuple

from distribution.forge.policy import LAB, MAX_KIB, Policy

PEERS = ("server-a", "server-b")
CAPABILITY = "SAMPLE/route-standard@1"
REQUIRED_KIB = 8192  # Full route-standard budget. / 标准路由的完整预算。
MIN_SCORE = 50
SCORES = tuple(100 * hits // 6 for hits in range(7))
CAP = 0  # No paid providers. / 禁止付费服务。
Offers = dict[str, tuple[int, int]]


class Service(NamedTuple):
    """Host-owned service and grant snapshot. Never read from guest offers.
    宿主持有的服务与授权快照，不从来宾报价中获取。"""
    peer: str
    profile: str = "full"
    capability: str = CAPABILITY
    listing: int = 1
    location: str = "personal_domain"
    execute: bool = True
    transfer: bool = True
    dependency: str = "required"
    standard: str = "status-v1"
    evidence: str = "lab-v1"
    current: bool = True
    score: int = 100  # Historical lab fixture, not live telemetry. / 历史实验样本。
    quota: int = 1
    priority: int = 1
    expected: int = 0
    ceiling: int = 0


SERVICES = tuple(Service(name) for name in PEERS)


class Candidate(NamedTuple):
    peer: str
    total_kib: int
    available_kib: int
    reason: str
    service: Service | None


class Decision(NamedTuple):
    """Restricted to the host running this invocation. / 仅限本次调用的宿主。"""
    state: str = "NEW"
    reason: str = ""
    selected: str = ""
    candidates: tuple[Candidate, ...] = ()
    held: int = 0
    dispatches: int = 0
    charge: int | None = None
    invocation: int = 1
    revision: str = "mesh-memory-v1"
    ceiling: int = CAP


def _shape(value, pin):
    # Exact record length too, even for tuple.__new__ constructed inputs.
    # 核对实际字段数量，避免绕过构造器的输入。
    return (type(value) is type(pin) and len(value) == len(pin)
            and all(type(a) is type(b) for a, b in zip(value, pin)))


def _eligibility(service, available):
    if not service.execute or not service.transfer:
        return "DENIED"
    if service.location != "personal_domain":
        return "PLACEMENT"
    if (service.profile != "full" or service.capability != CAPABILITY
            or service.listing != 1 or service.dependency != "required"):
        return "UNSUPPORTED"
    if (service.standard != "status-v1" or service.evidence != "lab-v1"
            or not service.current or service.score not in SCORES
            or service.score < MIN_SCORE):
        return "RATING"
    if not 0 <= service.expected <= service.ceiling <= CAP:
        return "COST"
    if service.quota != 1:
        return "QUOTA"
    if not 1 <= service.priority <= 255:
        return "PRIORITY"
    return "ELIGIBLE" if available >= REQUIRED_KIB else "MEMORY"


def _grants(policy, services):
    if not _shape(policy, LAB):
        raise ValueError("DENIED")
    if policy.reports != 1:
        raise ValueError("BUDGET")
    if policy != LAB:
        raise ValueError("DENIED")
    if type(services) is not tuple or not 1 <= len(services) <= len(PEERS):
        raise ValueError("DENIED")
    by_peer = {}
    for service in services:
        if (not _shape(service, SERVICES[0]) or service.peer not in PEERS
                or service.peer in by_peer):
            raise ValueError("DENIED")
        by_peer[service.peer] = service
    return by_peer


def _evaluate(offers, by_peer):
    if type(offers) is not dict or not 1 <= len(offers) <= len(PEERS):
        raise ValueError("INVALID_OFFER")
    snapshot = offers.copy()
    if not snapshot or any(type(key) is not str or key not in PEERS for key in snapshot):
        raise ValueError("INVALID_OFFER")
    candidates = []
    for peer, sample in sorted(snapshot.items()):
        if (type(sample) is not tuple or len(sample) != 2
                or any(type(x) is not int for x in sample)
                or not 1 <= sample[0] <= MAX_KIB or not 0 <= sample[1] <= sample[0]):
            raise ValueError("INVALID_OFFER")
        service = by_peer.get(peer)
        reason = _eligibility(service, sample[1]) if service else "DENIED"
        candidates.append(Candidate(peer, *sample, reason, service if reason == "ELIGIBLE" else None))
    return tuple(candidates)


def _winner(candidates):
    eligible = [c for c in candidates if c.service is not None]
    if not eligible:
        raise ValueError("NO_MATCH")
    # Both plans must already be free. / 所有入选方案均须免费。
    eligible.sort(key=lambda c: (c.service.priority, -c.available_kib, c.peer))
    first = eligible[0]
    if len(eligible) == 1:
        reason = "ONLY_ELIGIBLE"
    elif first.service.priority != eligible[1].service.priority:
        reason = "PRIORITY"
    elif first.available_kib != eligible[1].available_kib:
        reason = "AVAILABLE_KIB"
    else:
        reason = "PEER_ID"
    return first.peer, reason


def explain(offers: Offers) -> tuple[str, str]:
    """Default policy only, no grant or hold. / 复算默认策略，不授权或预留。"""
    return _winner(_evaluate(offers, _grants(LAB, SERVICES)))


def choose(offers: Offers) -> str:
    """Pure replay of the default host policy. / 仅回放默认策略，不授予执行权。"""
    return explain(offers)[0]


_UNCHANGED = object()


class Session:
    """One in-process report credit. No transport. / 进程内一份报告的额度，无传输功能。"""

    def __init__(self, *, policy: Policy = LAB, services: tuple[Service, ...] = SERVICES):
        self._policy = policy
        self._services = services
        self._lock = Lock()
        self._record = Decision()
        self._expires = time.monotonic_ns() + 240_000_000_000

    def __getstate__(self):
        raise ValueError("TRANSIENT_SESSION")

    def audit(self) -> Decision:
        with self._lock:
            return self._record

    def _stop(self, reason):
        if self._record.state in ("NEW", "RESERVED"):
            self._record = self._record._replace(state="REJECTED", reason=reason, held=0)
        elif self._record.state == "DISPATCHED":
            self._record = self._record._replace(state="UNKNOWN", reason=reason)

    @contextmanager
    def _step(self, expected):
        with self._lock:
            try:
                if (type(expected) is not str or expected not in ("NEW", "RESERVED", "DISPATCHED")
                        or self._record.state != expected):
                    raise ValueError("OUT_OF_ORDER")
                by_peer = _grants(self._policy, self._services)
                if expected != "NEW":
                    selected = self._record.selected
                    pin = next(c.service for c in self._record.candidates if c.peer == selected)
                    if by_peer.get(selected) != pin:
                        raise ValueError("STALE")
                end = self._lease if expected == "RESERVED" else self._expires
                if time.monotonic_ns() >= end:
                    raise ValueError("EXPIRED")
                yield by_peer
            except ValueError as error:
                self._stop(str(error))
                raise

    def require(self, expected_phase: str, peer: str | None = None) -> None:
        """Recheck before a relay step. This cannot consume the dispatch credit.
        中继步骤前复核，不消耗派发额度。"""
        with self._step(expected_phase) as by_peer:
            if peer is not None:
                service = by_peer.get(peer) if type(peer) is str else None
                if (not service or not service.execute or not service.transfer
                        or service.location != "personal_domain"
                        or (expected_phase != "NEW" and peer != self._record.selected)):
                    raise ValueError("DENIED")

    def reserve(self, offers: Offers) -> str:
        with self._step("NEW") as by_peer:
            candidates = _evaluate(offers, by_peer)
            self._record = self._record._replace(candidates=candidates)
            peer, reason = _winner(candidates)
            now = time.monotonic_ns()
            if now >= self._expires:
                raise ValueError("EXPIRED")
            self._lease = min(self._expires, now + 60_000_000_000)
            self._record = self._record._replace(state="RESERVED", reason=reason, selected=peer, held=1)
            return peer

    def dispatch(self, peer: str, offers: Offers, *, policy=_UNCHANGED, services=_UNCHANGED) -> None:
        """Final pre-write check after peer verification. / 对端复核后，写入前最后检查。"""
        with self._step("RESERVED") as by_peer:
            if policy is not _UNCHANGED or services is not _UNCHANGED:
                by_peer = _grants(self._policy if policy is _UNCHANGED else policy,
                                  self._services if services is _UNCHANGED else services)
            current = _evaluate(offers, by_peer)
            if type(peer) is not str or peer != self._record.selected or current != self._record.candidates:
                raise ValueError("STALE")
            if time.monotonic_ns() >= self._lease:
                raise ValueError("EXPIRED")
            self._record = self._record._replace(state="DISPATCHED", dispatches=1)

    def settle(self, peer: str, *, charge: int = 0) -> None:
        """Only the host that validated the result and ACK may call this.
        仅在宿主核验结果和回执后调用。"""
        with self._step("DISPATCHED"):
            if (type(peer) is not str or peer != self._record.selected
                    or type(charge) is not int or charge != CAP):
                raise ValueError("UNCONFIRMED")
            self._record = self._record._replace(state="SETTLED", held=0, charge=charge)

    def abort(self) -> None:
        with self._lock:
            self._stop("ABORTED")

    def revoke(self) -> None:
        with self._lock:
            self._stop("REVOKED")
