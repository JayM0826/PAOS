"""One approved memory observation. / 一次经过批准的内存观测建议。"""

from pathlib import Path
import sys

from . import provider, trial_service as trial
from .budget import BudgetUncertain, Ledger
from .runtime import Target, _fingerprint


def validate_advice(value: str) -> str:
    if type(value) is not str or value not in provider.ADVICE:
        raise ValueError("invalid advice")
    return value


def _proposal(target, pressure):
    quote = trial.run_trial(target)
    prompt = provider.memory_prompt(pressure)
    config = _fingerprint("memory-advice-v1", target.config, provider.MEMORY_SYSTEM,
                          prompt, provider.ADVICE, "memory", pressure)
    return dict(quote, config=config, endpoint=target.endpoint, model=target.model,
                revision=target.revision, fields={"memory": pressure},
                sample=prompt, instructions=provider.MEMORY_SYSTEM)


def run_report(target: Target, pressure: str, approval: trial.Approval | None = None, *,
               _ledger=None, _check_pair=None) -> dict:
    """The host supplies a normalized flag only. / 宿主仅传规范化标志。"""
    proposal = _proposal(target, pressure)
    if approval is None:
        return proposal
    config = proposal["config"]
    trial.validate_approval(approval, config, target.ceiling)
    if any(Path(approval.key_file) == Path(approval.ledger + suffix)
           for suffix in ("", "-journal", "-wal", "-shm")):
        raise ValueError("credential path conflicts with ledger")
    if _ledger is None:
        ledger = Ledger(approval.ledger, approval.cap)
    else:
        # Reuse the generation-pinned handle. Its transactions only reopen existing files.
        # 复用绑定代次的账本，事务仅允许打开现存文件。
        if (type(_ledger) is not Ledger or _ledger.path != approval.ledger
                or _ledger.cap != approval.cap or not callable(_check_pair)):
            raise ValueError("invalid bound ledger")
        ledger = _ledger
        _check_pair()
    invocation = approval.invocation
    binding = _fingerprint("memory-intent-v1", invocation, config, approval.cap)
    data = dict(scope="external", config=config, unit="micro-USD", state="DENIED",
                advice="unavailable", charge=None, remaining=None)
    held = started = False
    try:
        ledger.reserve(invocation, binding, target.ceiling)
        held = True
        key = trial.operator._read_key(approval.key_file)
        if _proposal(target, pressure) != proposal:
            raise ValueError("changed proposal")
        ledger.start(invocation, binding)
        started = True
        if _proposal(target, pressure) != proposal:
            raise ValueError('changed proposal')
        if _ledger is not None:
            _check_pair()
            if ledger.state(invocation) != "STARTED":
                raise ValueError("ledger changed")
        reply = provider.advise_memory(target.endpoint, target.model, key, pressure,
                                       max_tokens=target.max_tokens, timeout=25.0)
        advice = validate_advice(reply.label)
        charge = target.cost(reply.prompt_tokens, reply.completion_tokens)
        ledger.settle(invocation, binding, charge)
        data.update(state="SETTLED", advice=advice, charge=charge)
    except BudgetUncertain:
        data.update(state="UNCERTAIN")
    except Exception:
        if started:
            data.update(state="UNCERTAIN")
        elif held:
            try:
                ledger.cancel(invocation, binding)
            except Exception:
                data.update(state="UNCERTAIN")
    try:
        data.update(remaining=ledger.remaining())
    except Exception:
        # A balance lookup never changes the recorded outcome.
        # 查询余额失败不改变已记录的结果。
        pass
    return data


def main(argv=None):
    return trial.operator_cli(argv, report=run_report)


if __name__ == "__main__":
    sys.exit(main())
