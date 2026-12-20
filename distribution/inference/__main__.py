"""Operator-only bounded status trials. / 操作者显式批准的有界状态分类实验。"""

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import re
import stat
import sys

from . import provider
from .budget import Ledger
from .runtime import Entry, Target, dispatch, evaluate, observe
from .schedule import Policy


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse errors can echo arbitrary input. / 参数错误不回显输入。
        raise ValueError("invalid options")


def _parse(argv):
    parser = _Parser(prog="python -m distribution.inference", allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    demo = commands.add_parser("demo", allow_abbrev=False, help="Private loopback / 隔离回环")
    demo.add_argument("--local-cli", default="", help="Approved PAOS binary / 已审本机程序")
    for name in ("quote", "online"):
        action = commands.add_parser(name, allow_abbrev=False)
        for option in ("endpoint", "model", "revision"):
            action.add_argument("--" + option, required=True)
        for option in ("input-rate", "output-rate"):
            action.add_argument("--" + option, type=int, required=True,
                                help="micro-USD per 1,000 tokens / 每千 token 微美元")
        action.add_argument("--input-limit", type=int, default=256)
        action.add_argument("--max-tokens", type=int, default=32)
        if name == "online":
            for option in ("approve-config", "invocation", "ledger", "key-file"):
                action.add_argument("--" + option, required=True)
            action.add_argument("--cap", type=int, required=True)
            action.add_argument("--case", choices=("single", "rated"), required=True)
    return parser.parse_args(argv)


def _read_key(path: str) -> str:
    """One private regular file in a trusted directory. No environment fallback.
    只读取受信目录中的单个私有普通文件，不回退到环境变量。
    """
    file = Path(path)
    if not file.is_absolute() or file.resolve(strict=True) != file:
        raise ValueError("credential path")
    before = file.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("credential file")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
             | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(os.open(file, flags), "rb") as src:
        info = os.fstat(src.fileno())
        if (not os.path.samestat(before, info) or not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1 or not 1 <= info.st_size <= 520
                or getattr(info, "st_file_attributes", 0) & 0x400
                or (os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077))):
            raise ValueError("credential metadata")
        raw = src.read(521)
    key = raw.decode("utf-8-sig").rstrip("\r\n")
    if (len(raw) != info.st_size or not 1 <= len(key) <= 512
            or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", key)):
        raise ValueError("invalid credential")
    return key


def _trial(args, target):
    single = args.case == "single"
    envelope = target.ceiling * (1 if single else 7)
    if (args.approve_config != target.config or not 0 < envelope <= args.cap
            or not re.fullmatch(r"[A-Za-z0-9._-]{1,56}", args.invocation)
            or not Path(args.ledger).is_absolute() or not Path(args.key_file).is_absolute()
            or Path(args.ledger) == Path(args.key_file)):
        raise ValueError("invalid operator approval")
    ledger = Ledger(args.ledger, args.cap)
    if ledger.remaining() < envelope:
        raise ValueError("budget insufficient")

    def key(config):
        if config != args.approve_config:
            raise ValueError("wrong destination")
        return _read_key(args.key_file)

    def grants(evaluation):
        return Policy(True, True, (args.approve_config,), False,
                      {"overall": 80, "en": 66, "zh": 66}, args.cap, "trial-v1",
                      ranking="online-first", evaluate=evaluation)

    def evaluation():
        return grants(True)

    scores = None
    if single:
        result = observe(target, evaluation, ledger, key, args.invocation + ".eval.1", 0)
    else:
        report = evaluate(target, evaluation, ledger, key, args.invocation + ".eval")
        scores = {"en": report.en, "zh": report.zh, "overall": report.overall}
        result = dispatch(args.invocation + ".task", "check memory usage",
                          lambda: (Entry(target, report),), lambda: grants(False), ledger, key)
    return {"scope": "external", "case": args.case, "result": asdict(result),
            "scores": scores, "remaining": ledger.remaining()}


def main(argv=None) -> int:
    try:
        args = _parse(argv)
        code = 0
        if args.action == "demo":
            from .demo import run_demo
            data = run_demo(args.local_cli)
        else:
            provider.validate_endpoint(args.endpoint)
            target = Target(args.endpoint, args.model, args.revision, args.input_rate,
                            args.output_rate, args.input_limit, args.max_tokens)
            if args.action == "quote":
                data = {"scope": "offline", "config": target.config, "ceiling": target.ceiling,
                        "rated_ceiling": 7 * target.ceiling, "unit": "micro-USD"}
            else:
                data = _trial(args, target)
                code = 0 if data["result"]["state"] == "SETTLED" else 1
        print(json.dumps(data, sort_keys=True, allow_nan=False))
        return code
    except Exception:
        print("Trial stopped. Check the ledger before any further action. / 实验停止，请先核对账本。",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
