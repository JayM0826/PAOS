"""Route one approved intent classification. / 调度一次经过授权的意图分类。"""

from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import json
import os
import re
import ssl
import time

from . import hardware, provider, ratings, schedule
from .budget import BudgetUncertain, Ledger

_IDENTIFIER = re.compile(r"[A-Za-z0-9._-]{1,64}")


def _fingerprint(*values):
    return hashlib.sha256(json.dumps(values, separators=(",", ":")).encode("ascii")).hexdigest()


def _require(condition):
    if not condition:
        raise ValueError("inference gate closed")


@dataclass(frozen=True, slots=True, repr=False)
class Target:
    """Operator quote in micro-USD per 1,000 tokens. / 每千 token 的微美元报价。"""
    endpoint: str
    model: str
    revision: str
    input_rate: int
    output_rate: int
    input_limit: int = 256
    max_tokens: int = 32
    cli: str = ""

    def __post_init__(self):
        _require(all(type(v) is str for v in (self.endpoint, self.model, self.revision, self.cli))
                 and _IDENTIFIER.fullmatch(self.revision))
        _require(all(type(r) is int and 0 <= r <= 10**12 for r in (self.input_rate, self.output_rate)))
        _require(type(self.input_limit) is int and 1 <= self.input_limit <= 1_000_000
                 and type(self.max_tokens) is int and 1 <= self.max_tokens <= provider.MAX_OUTPUT)
        if self.cli:
            _require(not self.endpoint and self.model == "context"
                     and len(self.cli) <= 4096 and os.path.isabs(self.cli)
                     and not (self.input_rate or self.output_rate))
        else:
            provider.validate_model(self.model)
            _require(0 < len(self.endpoint) <= 512 and self.endpoint.startswith("https://"))

    @property
    def config(self) -> str:
        return _fingerprint("status-route-v1", ratings.STANDARD, self.endpoint, self.model,
                            self.revision, self.input_rate, self.output_rate, self.input_limit,
                            self.max_tokens, self.cli, provider.SYSTEM if not self.cli else "intent-hex")

    @property
    def ceiling(self) -> int:
        return self.cost(self.input_limit, self.max_tokens)

    def cost(self, inputs: int, outputs: int) -> int:
        _require(type(inputs) is int and 1 <= inputs <= self.input_limit
                 and type(outputs) is int and 1 <= outputs <= self.max_tokens)
        return (inputs * self.input_rate + outputs * self.output_rate + 999) // 1000


@dataclass(frozen=True, slots=True, repr=False)
class Entry:
    target: Target
    report: ratings.Report
    available: bool = True

    def candidate(self) -> schedule.Candidate:
        t = self.target
        _require(type(t) is Target)
        t.__post_init__()
        # Rank on the complete ceiling without predicting the completion size.
        # 不预测实际生成长度，按完整报价上限作保守排序。
        return schedule.Candidate(t.config, t.revision, "local" if t.cli else "cloud",
                                  self.report, t.ceiling, t.ceiling, self.available)


@dataclass(frozen=True, slots=True)
class Result:
    state: str
    config: str = ""
    label: str = ""
    charge: int | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    policy_revision: str = ""
    reason: str = ""


def _clock():
    return int(time.time())


def _hardware():
    try:
        snapshot = hardware.probe()
        return snapshot if hardware.admits(snapshot) else None
    except (OSError, ValueError):
        return None


def _grants(target, policy, context):
    _require(type(target) is Target and type(policy) is schedule.Policy)
    target.__post_init__()
    policy._validate()
    _require(policy.execute and target.ceiling <= policy.cap)
    if target.cli:
        _require(policy.local_opt_in and hardware.admits(_hardware()))
    else:
        _require(target.config in policy.transfers and (not target.ceiling or policy.spend))
        provider.validate_endpoint(target.endpoint, context=context)


def _binding(invocation, prompt, target, policy, evidence):
    return _fingerprint("intent-v1", invocation, prompt, target.config, evidence,
                        policy.revision, policy.execute, policy.spend, policy.transfers,
                        policy.local_opt_in, sorted(policy.minimum.items()), policy.cap, policy.ranking,
                        policy.evaluate)


def _execute(invocation, prompt, decide, ledger, key, context):
    """Before start cancel on changed authority. After start never redispatch.
    开始前授权变动即取消。开始后的不确定结果禁止重发。
    """
    held = started = False
    try:
        _require(type(prompt) is str and prompt.strip() and len(prompt) <= 96
                 and len(prompt.encode()) <= 96 and not re.search(r"[\x00-\x1f\x7f-\x9f]", prompt))
        target, policy, evidence = decide(ledger.remaining())
        _grants(target, policy, context)
        binding = _binding(invocation, prompt, target, policy, evidence)
        ledger.reserve(invocation, binding, target.ceiling)
        held = True
        # Resolve credentials only for the selected destination. Check authority
        # again after the lookup and before the durable start transition.
        # 凭据按所选目的地读取，读取后在持久化开始记录前再次核验授权。
        secret = None if target.cli else key(target.config)
        if not target.cli:
            _require(type(secret) is str and 1 <= len(secret) <= 512
                     and re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", secret))
        def recheck():
            current, grants, report = decide(ledger.remaining() + target.ceiling)
            _grants(current, grants, context)
            _require(binding == _binding(invocation, prompt, current, grants, report))

        recheck()
        ledger.start(invocation, binding)
        started = True
        # The transaction may have waited for the writer lock. A revoked grant
        # now stops the send and leaves STARTED for explicit reconciliation.
        # 写锁等待期间可能撤权，再次核对，不确定时保留已开始记录。
        recheck()
        if target.cli:
            label = hardware.classify_local(target.cli, prompt)
            charge = inputs = outputs = 0
        else:
            reply = provider.classify(target.endpoint, target.model, secret, prompt,
                                      max_tokens=target.max_tokens, timeout=25.0, context=context)
            inputs, outputs = reply.prompt_tokens, reply.completion_tokens
            charge = target.cost(inputs, outputs)
            label = reply.label
        _require(label in provider.LABELS)
        ledger.settle(invocation, binding, charge)
        return Result("SETTLED", target.config, label, charge, inputs, outputs, policy.revision,
                      "evaluation" if evidence == "evaluation" else policy.ranking)
    except BudgetUncertain:
        return Result("UNCERTAIN")
    except Exception:
        # Callbacks may contain private diagnostic information.
        # 回调可能携带私密诊断信息，不传播原始异常。
        if started:
            return Result("UNCERTAIN", target.config)
        if held:
            try:
                ledger.cancel(invocation, binding)
            except Exception:
                return Result("UNCERTAIN", target.config)
        return Result("DENIED")


def dispatch(invocation: str, prompt: str, registry: Callable[[], tuple[Entry, ...]],
             policy: Callable[[], schedule.Policy], ledger: Ledger, key: Callable[[str], str],
             *, clock: Callable[[], int] = _clock, context: ssl.SSLContext | None = None) -> Result:
    """Use fresh trusted snapshots. / 使用当前受信登记和策略快照。"""
    def decide(remaining):
        entries = registry()
        grants = policy()
        _require(type(entries) is tuple and len(entries) <= 64
                 and all(type(e) is Entry for e in entries))
        candidates = tuple(e.candidate() for e in entries)
        hw = _hardware() if grants.local_opt_in and any(e.target.cli for e in entries) else None
        winner = schedule.select(candidates, grants, remaining, hw, clock())
        _require(winner is not None)
        item = next(e for e in entries if e.target.config == winner.config)
        return item.target, grants, item.report.digest

    return _execute(invocation, prompt, decide, ledger, key, context)


def observe(target: Target, policy: Callable[[], schedule.Policy], ledger: Ledger,
            key: Callable[[str], str], invocation: str, index: int, *,
            context: ssl.SSLContext | None = None) -> Result:
    """Evaluate only a fixed public holdout. Never route a user query without a rating.
    评测仅允许固定公开样本，不能借此转发未评级的用户请求。
    """
    _require(type(index) is int and 0 <= index < len(ratings.CASES))

    def decide(remaining):
        _require(remaining >= target.ceiling)
        grants = policy()
        _require(grants.evaluate is True)
        return target, grants, "evaluation"

    return _execute(invocation, ratings.CASES[index][0], decide, ledger, key, context)


def evaluate(target: Target, policy: Callable[[], schedule.Policy], ledger: Ledger,
             key: Callable[[str], str], prefix: str, *, context: ssl.SSLContext | None = None,
             clock: Callable[[], int] = _clock) -> ratings.Report:
    """Each sample has a separate reservation. Partial runs yield no rating.
    每条样本独立预留，未跑满六条不生成评级。
    """
    _require(type(prefix) is str and len(prefix) <= 62 and _IDENTIFIER.fullmatch(prefix))
    start = clock()
    _require(type(start) is int and 0 <= start < 2**63)
    labels = []
    for i in range(len(ratings.CASES)):
        sample = observe(target, policy, ledger, key, f"{prefix}.{i+1}", i, context=context)
        if sample.state != "SETTLED":
            raise ValueError("evaluation incomplete: " + sample.state)
        labels.append(sample.label)
    report = ratings.measure(target.config, target.revision, tuple(labels), start)
    ratings.verify(report, target.config, target.revision, clock())
    return report
