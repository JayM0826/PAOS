"""One quoted choice in a running preview. / 在运行中的预览环境内进行一次核价选择。"""
from dataclasses import dataclass, fields
import json
import re
import sys
from threading import Lock
import time

from . import plan_trial, provider, trial_service as trial
from .runtime import Target

SAMPLE = "How much memory is available?"
SYSTEM = ("Select one capability. memory reports available system memory. "
          "process counts processes. For other requests use unsupported. "
          "Reply with exactly one lowercase label: memory, process, or unsupported.")
CAPS = ("process.read", "resources.read")


@dataclass(frozen=True)
class _PreviewReply(provider._Reply):
    labels = ("memory", "process", "unsupported")


def quote(target, *, proxy_port=None, pin=None):
    return plan_trial._run(target, None, proxy_port=proxy_port, pin=pin, replan=False, preview=True)


def chooser(target, approval, *, proxy_port=None, pin=None):
    proposal = quote(target, proxy_port=proxy_port, pin=pin)
    trial.validate_approval(approval, proposal["config"], target.ceiling)
    once = Lock()

    def choose(goal, caps):
        # Never forward any caller-provided text. / 外发仅限内部固定样本。
        if (type(goal) is not str or goal != SAMPLE or type(caps) is not tuple
                or len(caps) != 2 or not all(type(c) is str for c in caps)
                or tuple(sorted(caps)) != CAPS or not once.acquire(blocking=False)):
            raise ValueError("outside approved scope")
        result = plan_trial._run(target, approval, proxy_port=proxy_port, pin=pin,
                                 replan=False, preview=True)
        if result["state"] != "SETTLED" or result.get("label") != "memory":
            raise ValueError("no accepted proposal")
        return ["resources.read"]

    return choose


def _confirm(line):
    if input(line + " > ") != line:
        raise ValueError("stopped")


def _session(ctrl, monitor, process, *, approved_public_test=False):
    def confirm(line):
        if not approved_public_test:
            _confirm(line)

    def execute(line):
        result = ctrl.execute(line)
        if not result["ok"]:
            raise ValueError("command refused")
        return result["data"]

    rows = execute("tools")
    expected = [
        dict(id="org.example.process", tool="probe.process", cap="process.read", pin=process),
        dict(id="org.example.monitor", tool="resource.monitor", cap="resources.read", pin=monitor),
    ]
    if rows != expected:
        raise ValueError("review installed tools")
    print(json.dumps(rows))
    for actor in ("owner", "ai"):
        line = f"grant org.example.monitor {actor} - 300"
        confirm(line)
        execute(line)
    confirm("plan " + SAMPLE)
    proposal = execute("plan " + SAMPLE)
    if proposal != [expected[1]]:
        raise ValueError("invalid plan")
    print(json.dumps(proposal))
    confirm("next")
    n = execute("next")
    if type(n) is not int or n <= 0:
        raise ValueError("unknown task")
    for _ in range(100):
        row = execute(f"task {n}")
        if row["status"] != "running":
            if (row["status"] != "done" or row["n"] != n or row["id"] != expected[1]["id"]
                    or row["actor"] != "ai" or row["pin"] != monitor):
                raise ValueError("no completed task")
            print(json.dumps(dict(task=row, report=execute("logs org.example.monitor")[-1])))
            return
        time.sleep(0.1)
    raise TimeoutError("check task before resuming")


def main(argv=None):
    parser = trial.operator._Parser(prog="python -m distribution.inference.preview_plan",
                                    allow_abbrev=False)
    parser.add_argument("--revision", required=True)
    for name in ("input-rate", "output-rate"):
        parser.add_argument("--" + name, required=True, type=int)
    parser.add_argument("--proxy-port", type=int)
    parser.add_argument("--pin")
    parser.add_argument("--online", action="store_true")
    for name in ("approve-config", "invocation", "ledger", "key-file", "bundle", "distribution",
                 "session", "monitor-pin", "process-pin"):
        parser.add_argument("--" + name)
    for name in ("calls", "cap"):
        parser.add_argument("--" + name, type=int)
    for name in ("approve-transfer", "approve-spend"):
        parser.add_argument("--" + name, action="store_true", default=None)
    try:
        args = parser.parse_args(argv)
        target = Target(plan_trial.ENDPOINT, plan_trial.MODEL, args.revision,
                        args.input_rate, args.output_rate)
        grant = {f.name: getattr(args, f.name) for f in fields(trial.Approval) if f.init}
        route = dict(proxy_port=args.proxy_port, pin=args.pin)
        config = (args.bundle, args.distribution, args.session, args.monitor_pin, args.process_pin)
        if not args.online:
            if any(v is not None for v in (*grant.values(), *config)):
                raise ValueError("unexpected live option")
            print(json.dumps(quote(target, **route), sort_keys=True))
            return 0
        if (not all(config) or not sys.stdin.isatty()
                or any(not re.fullmatch("[0-9a-f]{64}", p) for p in config[-2:])):
            raise ValueError("expected interactive operator and reviewed package pins")
        choose = chooser(target, trial.Approval(**grant), **route)
        from sdk.preview.controller import Controller
        from sdk.preview.winbridge import Bridge
        with Bridge(args.bundle, args.distribution, args.session, True) as vm:
            _session(Controller(vm, choose=choose), args.monitor_pin, args.process_pin)
        return 0
    except Exception:
        print("Stopped. Check ledger and task history. / 已停止，请核对账本及任务历史。", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
