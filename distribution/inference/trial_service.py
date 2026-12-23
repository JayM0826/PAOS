"""Single public evaluation for a trusted operator. / 可信操作者单条公开评测。"""

from dataclasses import dataclass, field, fields
import json
from pathlib import Path
import sys

from . import __main__ as operator
from . import provider, ratings
from .runtime import Target


@dataclass(frozen=True, slots=True, repr=False)
class Approval:
    approve_config: str
    calls: int
    cap: int
    invocation: str
    ledger: str
    key_file: str
    approve_transfer: bool
    approve_spend: bool
    case: str = field(default="single", init=False)


def _local(path):
    if type(path) is not str or path.startswith(("//", "\\")):
        return False
    file = Path(path)
    return file.is_absolute() and ".." not in file.parts and ":" not in path[len(file.drive):]


def validate_approval(approval, config, ceiling):
    if (type(approval) is not Approval or approval.approve_transfer is not True
            or approval.approve_spend is not True
            or type(approval.calls) is not int or approval.calls != 1
            or type(approval.cap) is not int or not ceiling <= approval.cap < 2**63
            or type(approval.approve_config) is not str or approval.approve_config != config
            or type(approval.invocation) is not str or approval.case != "single"
            or not _local(approval.ledger) or not _local(approval.key_file)):
        raise ValueError("invalid one-call grant")


def run_trial(target: Target, approval: Approval | None = None) -> dict:
    """Quote unless a trusted host supplies a one-call grant. No user prompt.
    默认报价，可信宿主明确批准一次后才能评测。不接收用户提示词。
    """
    if type(target) is not Target or target.cli:
        raise ValueError("online target required")
    target.__post_init__()
    provider.validate_endpoint(target.endpoint)
    if (min(target.input_rate, target.output_rate) <= 0
            or (target.input_limit, target.max_tokens) != (256, 32)):
        raise ValueError("invalid rates or limits")
    quote = dict(config=target.config, ceiling=target.ceiling, unit="micro-USD",
                 sample=ratings.CASES[0][0], instructions=provider.SYSTEM,
                 input_limit=target.input_limit, max_tokens=target.max_tokens,
                 input_rate=target.input_rate, output_rate=target.output_rate)
    if approval is None:
        return dict(quote, scope="offline", calls=0, proposed_calls=1)
    validate_approval(approval, target.config, target.ceiling)
    # Share invocation suffix, ledger and credential handling with the original CLI.
    # 与原命令行共享调用编号后缀、账本及凭据读取流程。
    outcome = operator._trial(approval, target)
    return dict(outcome, config=target.config, ceiling=target.ceiling, unit="micro-USD",
                approved_calls=1)


def main(argv=None):
    return operator_cli(argv)


def operator_cli(argv, *, report=None):
    module = "trial_service" if report is None else "report_service"
    parser = operator._Parser(prog="python -m distribution.inference." + module, allow_abbrev=False)
    if report is not None:
        parser.add_argument("--pressure", choices=("low", "normal"), required=True)
    for name in ("endpoint", "model", "revision"):
        parser.add_argument("--" + name, required=True)
    for name in ("input-rate", "output-rate"):
        parser.add_argument("--" + name, required=True, type=int)
    parser.add_argument("--online", action="store_true")
    group = parser.add_argument_group("One call only / 仅限一次")
    for name in ("approve-config", "invocation", "ledger", "key-file"):
        group.add_argument("--" + name)
    for name in ("calls", "cap"):
        group.add_argument("--" + name, type=int)
    for name in ("approve-transfer", "approve-spend"):
        group.add_argument("--" + name, action="store_true", default=None)
    try:
        args = parser.parse_args(argv)
        target = Target(args.endpoint, args.model, args.revision, args.input_rate, args.output_rate)
        grant = {f.name: getattr(args, f.name) for f in fields(Approval) if f.init}
        if not args.online and any(v is not None for v in grant.values()):
            raise ValueError("unexpected approval")
        approval = Approval(**grant) if args.online else None
        if report is None:
            data = run_trial(target, approval)
        else:
            data = report(target, args.pressure, approval)
        print(json.dumps(data, sort_keys=True, allow_nan=False))
        return int(args.online and data.get("result", data)["state"] != "SETTLED")
    except Exception:
        print("Stopped. Check ledger before further action. / 已停止，请先核对账本。",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
