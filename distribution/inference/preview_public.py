"""One operator-approved public test, no price assumption. / 单次公开测试，费用未知。"""
import argparse
import json
from pathlib import Path
import re
import time
from threading import Lock

from . import preview_plan as plan, provider, tunnel_trial
from .plan_trial import ENDPOINT, MODEL


def chooser(key_file, proxy_port, pin, *, allow_unpriced_test=False,
            approve_transfer=False, approve_spend=False):
    if not all(x is True for x in (allow_unpriced_test, approve_transfer, approve_spend)):
        raise ValueError("explicit test approval required")
    route = tunnel_trial.Route(ENDPOINT, proxy_port)
    host = route.host()
    if not re.fullmatch("[0-9a-f]{64}", pin):
        raise ValueError("missing certificate digest")
    once = Lock()

    def choose(goal, caps):
        if goal != plan.SAMPLE or caps != plan.CAPS or not once.acquire(blocking=False):
            raise ValueError("outside public test")
        deadline = time.monotonic() + 25
        with tunnel_trial._channel(route, deadline) as (tls, actual):
            if actual != pin:
                raise ValueError("certificate changed")
            key = plan.trial.operator._read_key(key_file)
            body = provider._payload(MODEL, key, plan.SAMPLE, 32, plan.SYSTEM)
            raw = provider._exchange(tls, host, 443, "/v1/chat/completions", key, body, deadline)
        reply = tunnel_trial._decode(raw, MODEL, plan._PreviewReply)
        print(json.dumps(dict(model=MODEL, label=reply.label, cost=None,
                              prompt_tokens=reply.prompt_tokens, completion_tokens=reply.completion_tokens)))
        if reply.label != "memory":
            raise ValueError("wrong choice")
        return ["resources.read"]

    return choose


def main(argv=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for flag in ("allow-unpriced-test", "approve-transfer", "approve-spend", "approve-monitor"):
        parser.add_argument("--" + flag, action="store_true")
    for arg in ("bundle", "distribution", "session", "process-pin", "monitor-pin", "key-file", "pin"):
        parser.add_argument("--" + arg)
    parser.add_argument("--proxy-port", type=int)
    args = parser.parse_args(argv)
    if not args.allow_unpriced_test:
        print("OFF / 已关闭")
        return 0
    try:
        if not args.approve_monitor or not all(re.fullmatch("[0-9a-f]{64}", p)
                                               for p in (args.monitor_pin, args.process_pin)):
            raise ValueError("review packages first")
        choose = chooser(args.key_file, args.proxy_port, args.pin, allow_unpriced_test=True,
                         approve_transfer=args.approve_transfer, approve_spend=args.approve_spend)
        from sdk.preview.controller import Controller
        from sdk.preview.winbridge import Bridge
        with Bridge(Path(args.bundle), args.distribution, args.session, True) as vm:
            plan._session(Controller(vm, choose=choose), args.monitor_pin, args.process_pin,
                          approved_public_test=True)
        return 0
    except Exception:
        print("Stopped. Check usage and guest history before any new test. / 已停止，请先核对用量与历史。")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
