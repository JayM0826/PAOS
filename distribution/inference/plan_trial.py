"""One approved public planning question. / 一次获准的公开规划提问。"""
from dataclasses import dataclass, fields
import json
from pathlib import Path
import re
import sys
import time

from . import provider, trial_service as trial, tunnel_trial
from .budget import BudgetUncertain, Ledger
from .runtime import Target, _fingerprint

ENDPOINT = "https://llmapi.paratera.com/v1/chat/completions"
MODEL = "Qwen3.7-Plus"
SAMPLE = "How many bytes are in this document?"
LABELS = ("inspect", "protect", "memory", "unsupported")
SYSTEM = ("Choose one tool for the request. inspect measures a document in bytes. "
          "protect prevents edits to a document. memory measures available system memory. "
          "For other requests use unsupported. Reply with exactly one lowercase label: "
          "inspect, protect, memory, or unsupported.")


@dataclass(frozen=True)
class _PlanReply(provider._Reply):
    labels = LABELS


def _proposal(target, proxy_port, pin, question):
    quote = trial.run_trial(target)
    if (target.endpoint, target.model) != (ENDPOINT, MODEL):
        raise ValueError("unexpected planning service")
    if proxy_port is not None or pin is not None:
        tunnel_trial.Route(ENDPOINT, proxy_port).host()
        if type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin):
            raise ValueError("expected approved certificate digest")
    sample, instructions, reply_type = question
    digest = _fingerprint("resource-plan-v1", target.config, sample, instructions, reply_type.labels,
                          proxy_port, pin)
    return dict(quote, config=digest, endpoint=ENDPOINT, model=MODEL, revision=target.revision,
                sample=sample, instructions=instructions, proxy_port=proxy_port, pin=pin)


def run_plan(target: Target, approval: trial.Approval | None = None, *,
             proxy_port=None, pin=None) -> dict:
    """Default to a quote. A settlement proposes a label and never grants access.
    默认仅报价。结算只返回建议标签，不授予权限。
    """
    return _run(target, approval, proxy_port=proxy_port, pin=pin, replan=False)


def _run(target, approval, *, proxy_port, pin, replan, preview=False):
    # Only fixed public scenarios can reach the transport. / 仅允许固定公开场景。
    if preview and not replan:
        from . import preview_plan
        question = preview_plan.SAMPLE, preview_plan.SYSTEM, preview_plan._PreviewReply
    elif replan:
        from . import replan_trial
        question = replan_trial.SAMPLE, replan_trial.SYSTEM, replan_trial._ReplanReply
    else:
        question = SAMPLE, SYSTEM, _PlanReply
    proposal = _proposal(target, proxy_port, pin, question)
    if approval is None:
        return proposal
    config = proposal["config"]
    trial.validate_approval(approval, config, target.ceiling)
    if any(Path(approval.key_file) == Path(approval.ledger + suffix)
           for suffix in ("", "-journal", "-wal", "-shm")):
        raise ValueError("credential path conflicts with ledger")
    ledger = Ledger(approval.ledger, approval.cap)
    invocation = approval.invocation
    binding = _fingerprint("resource-plan-invocation-v1", invocation, config, approval.cap)
    result = dict(scope="external", config=config, unit="micro-USD", state="DENIED")
    held = started = False

    def send(tls=None):
        nonlocal started
        key = trial.operator._read_key(approval.key_file)
        body = provider._payload(MODEL, key, proposal["sample"], target.max_tokens, proposal["instructions"])
        host, port, path = provider._target(ENDPOINT, None)
        if proposal != _proposal(target, proxy_port, pin, question):
            raise ValueError("changed proposal")
        provider._remaining(deadline)
        ledger.start(invocation, binding)
        started = True
        if ledger.state(invocation) != "STARTED" or proposal != _proposal(target, proxy_port, pin, question):
            raise ValueError("changed dispatch")
        if tls is None:
            return provider._post(host, port, path, key, body, None, deadline)
        return provider._exchange(tls, host, port, path, key, body, deadline)

    try:
        ledger.reserve(invocation, binding, target.ceiling)
        held = True
        deadline = time.monotonic() + 25
        if proxy_port is None:
            raw = send()
        else:
            route = tunnel_trial.Route(ENDPOINT, proxy_port)
            with tunnel_trial._channel(route, deadline) as (tls, actual):
                if actual != pin:
                    raise ValueError("certificate changed")
                raw = send(tls)
        reply = tunnel_trial._decode(raw, MODEL, question[2])
        provider._remaining(deadline)
        charge = target.cost(reply.prompt_tokens, reply.completion_tokens)
        ledger.settle(invocation, binding, charge)
        result.update(state="SETTLED", label=reply.label, charge=charge,
                      prompt_tokens=reply.prompt_tokens, completion_tokens=reply.completion_tokens)
    except BudgetUncertain:
        result.update(state="UNCERTAIN")
    except Exception:
        if started:
            result.update(state="UNCERTAIN")
        elif held:
            try:
                ledger.cancel(invocation, binding)
            except Exception:
                result.update(state="UNCERTAIN")
    return result


def main(argv=None):
    return _main(argv, replan=False)


def _main(argv, *, replan):
    module = "replan_trial" if replan else "plan_trial"
    parser = trial.operator._Parser(prog="python -m distribution.inference." + module, allow_abbrev=False)
    parser.add_argument("--revision", required=True)
    for name in ("input-rate", "output-rate"):
        parser.add_argument("--" + name, required=True, type=int)
    parser.add_argument("--proxy-port", type=int)
    parser.add_argument("--pin")
    parser.add_argument("--online", action="store_true")
    for name in ("approve-config", "invocation", "ledger", "key-file"):
        parser.add_argument("--" + name)
    for name in ("calls", "cap"):
        parser.add_argument("--" + name, type=int)
    for name in ("approve-transfer", "approve-spend"):
        parser.add_argument("--" + name, action="store_true", default=None)
    try:
        args = parser.parse_args(argv)
        target = Target(ENDPOINT, MODEL, args.revision, args.input_rate, args.output_rate)
        grant = {f.name: getattr(args, f.name) for f in fields(trial.Approval) if f.init}
        if not args.online and any(v is not None for v in grant.values()):
            raise ValueError("unexpected approval")
        approval = trial.Approval(**grant) if args.online else None
        result = _run(target, approval, proxy_port=args.proxy_port, pin=args.pin, replan=replan)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return int(args.online and result["state"] != "SETTLED")
    except Exception:
        print("Stopped. Check ledger before further action. / 已停止，请先核对账本。", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
