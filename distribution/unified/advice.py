"""Stopped at a simulated receipt. No transport, credential or UART access.
仅核对模拟回执，不访问通信、凭据或串口。
"""
from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
import json
import re
from time import monotonic_ns

from ..inference import report_service, runtime
from . import reports


_FRESH_NS = 30_000_000_000
_TARGET = runtime.Target("https://api.example.org/v1/chat/completions", "sample", "v1", 1000, 2000)


def _require(condition):
    if not condition:
        raise PermissionError("offline advice denied")


@dataclass(frozen=True, slots=True, repr=False)
class Observation:
    """Trusted host binding at publication. Report bytes alone cannot supply this.
    由可信宿主在发布时绑定，报告本身不能提供这些证明。
    """
    domain: str
    enrollment: str
    edge_device: str
    session: str
    number: int
    digest: str
    sampled_ns: int

    def __post_init__(self):
        for value, size in ((self.domain, 64), (self.enrollment, 64), (self.edge_device, 16),
                            (self.session, 32), (self.digest, 64)):
            _require(type(value) is str and len(value) == size and re.fullmatch("[0-9a-f]+", value))
        _require(type(self.number) is int and 1 <= self.number <= reports.MAX_REPORTS
                 and type(self.sampled_ns) is int and self.sampled_ns >= 0)


class Advice(Enum):
    REVIEW = "review_memory"
    MONITOR = "monitor"


@dataclass(frozen=True, slots=True, repr=False)
class Suggestion:
    observation: Observation
    config: str
    advice: Advice


def _provider_double(memory):
    return "review_memory" if memory == "low" else "monitor"


def _indicator_double(session, number, status):
    # In-memory simulation of ACK, readback and health. / 内存模拟确认、回读和健康状态。
    token = f"{session} {number:08x}"
    return (f"ACK {token} {status}", f"STATE {token} {status}", f"HEALTH {token} {status} OK")


class Review:
    """One event-loop owner per trusted read grant. No durable retry or real effects.
    每个可信读取授权仅供单个事件循环持有，无持久重试和真实操作。
    """

    def __init__(self, read_grant: Observation):
        _require(type(read_grant) is Observation)
        self._grant = read_grant
        self._last = read_grant.sampled_ns
        self._phase = "ready"
        self._suggestion = None
        self._status = None

    @property
    def phase(self):
        return self._phase

    def revoke(self):
        self._grant = None
        if self.phase not in ("uncertain", "matched"):
            self._phase = "revoked"

    def _check(self, observation):
        now = monotonic_ns()
        _require(type(observation) is Observation and observation == self._grant
                 and type(now) is int and self._last <= now < observation.sampled_ns + _FRESH_NS)
        self._last = now

    def propose(self, observation: Observation, raw: bytes, history: tuple) -> Suggestion:
        _require(self.phase == "ready")
        self._phase = "blocked"
        self._check(observation)
        _require(type(raw) is bytes and len(raw) <= reports.MAX_BYTES
                 and sha256(raw).hexdigest() == observation.digest)
        rows = reports.verify(raw, observation.domain, observation.enrollment, history)
        _require(len(rows) == observation.number)
        pressure = "low" if rows[-1]["edge_low"] else "normal"
        quote = report_service.run_report(_TARGET, pressure)
        _require(quote["scope"] == "offline" and type(quote["calls"]) is int and quote["calls"] == 0
                 and quote["fields"] == {"memory": pressure}
                 and type(quote["config"]) is str and re.fullmatch("[0-9a-f]{64}", quote["config"]))
        self._check(observation)
        result = _provider_double(pressure)
        self._check(observation)
        advice = Advice(report_service.validate_advice(result))
        self._suggestion = Suggestion(observation, quote["config"], advice)
        self._status = pressure.upper()
        self._phase = "review"
        return self._suggestion

    def grant_indicator(self, observation: Observation, suggestion: Suggestion, status: str):
        """Separate trusted operator decision for one simulated memory.indicate.
        可信操作者独立决定是否批准一次模拟指示。
        """
        _require(self.phase == "review")
        self._phase = "blocked"
        self._check(observation)
        _require(suggestion is self._suggestion and type(status) is str and status == self._status)
        self._phase = "granted"

    def deliver(self, observation: Observation):
        _require(self.phase == "granted")
        self._phase = "blocked"
        self._check(observation)
        token = f"{observation.session} {observation.number:08x}"
        status = self._status
        self._phase = "uncertain"
        actual = _indicator_double(observation.session, observation.number, status)
        self._check(observation)
        _require(type(actual) is tuple and all(type(item) is str for item in actual)
                 and actual == (f"ACK {token} {status}", f"STATE {token} {status}",
                                f"HEALTH {token} {status} OK"))
        self._phase = "matched"
        return actual


def _example(low):
    domain, enrollment = "a"*64, "b"*64
    row = ("desktop", 300, 50 if low else 210, (False, low))
    raw = reports.encode(domain, enrollment, (row,))
    scope = Observation(domain, enrollment, "c"*16, "d"*32, 1, sha256(raw).hexdigest(), monotonic_ns())
    return scope, raw, ("desktop",)


def run_demo():
    results = []
    for low in (True, False):
        observation, raw, history = _example(low)
        review = Review(observation)
        suggestion = review.propose(observation, raw, history)
        status = "LOW" if low else "NORMAL"
        review.grant_indicator(observation, suggestion, status)
        if not low:
            review.revoke()
        try:
            review.deliver(observation)
        except PermissionError:
            _require(not low and review.phase == "revoked")
        else:
            _require(low and review.phase == "matched")
        results.append(dict(memory=status, suggestion=suggestion.advice.value, simulated_indicator=review.phase))
    return dict(scope="offline", provider="double", external_calls=0, device_writes=0, results=results)


if __name__ == "__main__":
    print(json.dumps(run_demo(), sort_keys=True))
