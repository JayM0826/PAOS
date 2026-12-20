"""Status-v1 evaluation and dispatch within a disposable loopback lab.
仅在一次性回环实验中执行 status-v1 评测和派发。
"""
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import time

from . import hardware, ratings, runtime
from .budget import Ledger
from .fixture import Fixture
from .schedule import Policy


def _check(condition):
    if not condition:
        raise ValueError("inference demonstration failed")


def _scores(report, target):
    scores = ratings.verify(report, target.config, target.revision, int(time.time()))
    _check(scores == {"en": 100, "zh": 100, "overall": 100})
    return scores


def _local_admitted():
    try:
        return hardware.admits(hardware.probe())
    except ValueError:
        return False


def run_demo(cli: str = "") -> dict:
    """Use public cases only. A supplied CLI must be an operator-reviewed binary.
    只使用公开样例。可选的本机程序须事先由操作者审核。
    """
    if type(cli) is not str or (cli and (len(cli) > 4096 or "\0" in cli or not Path(cli).is_absolute())):
        raise ValueError("invalid local selection")
    if sys.platform != "linux":
        raise ValueError("Linux loopback required")
    # Resolve the host mount alias before creating the ledger's private parent.
    # 先解析宿主共享内存的挂载别名，再为账本创建私有目录。
    with TemporaryDirectory(dir=Path("/dev/shm").resolve(strict=True)) as folder, Fixture() as lab:
        _check(re.fullmatch(r"https://127\.0\.0\.1:[0-9]{1,5}/v1/chat/completions", lab.endpoint))
        online = runtime.Target(lab.endpoint, "sample", "online-v1", 1000, 2000)
        _check(online.ceiling == 320)
        book = Ledger(str(Path(folder) / "demo.db"), 1000)
        key_reads = 0

        def key(config):
            nonlocal key_reads
            _check(config == online.config)
            key_reads += 1
            return lab.api_key

        def grants(*, transfer=True, local=False, cap=320, evaluate=False):
            return Policy(True, True, (online.config,) if transfer else (), local,
                          {"en": 100, "zh": 100, "overall": 100}, cap, "demo-v1", "online-first",
                          evaluate=evaluate)

        def evaluate(target, policy, prefix):
            report = runtime.evaluate(target, lambda: policy, book, key, prefix, context=lab.context)
            _check(all(book.state(f"{prefix}.{i}") == "SETTLED" for i in range(1, 7)))
            return runtime.Entry(target, report), _scores(report, target)

        first, scores = evaluate(online, grants(evaluate=True), "rate-online")
        evaluations = book.cap - book.remaining()
        _check(lab.calls == key_reads == 6 and evaluations == 300)
        entries = (first,)
        local = {"state": "NOT_REQUESTED"}
        if cli:
            if _local_admitted():
                cpu = runtime.Target("", "context", "local-v1", 0, 0, cli=cli)
                cpu_eval = grants(transfer=False, local=True, evaluate=True)
                second, local_scores = evaluate(cpu, cpu_eval, "rate-cpu")
                entries = (second, first)
                local = {"state": "RATED", "scores": local_scores}
            else:
                local = {"state": "NOT_ADMITTED"}
        _check(lab.calls == key_reads == 6 and book.remaining() == 700)

        def invoke(token, policy):
            return runtime.dispatch(token, ratings.CASES[0][0], lambda: entries, lambda: policy,
                                    book, key, context=lab.context)

        # Neither revocation nor a one-unit budget shortfall permits a send.
        # 撤销传输许可或最坏费用超出一个单位时都不得发送。
        before = lab.calls
        _check(invoke("revoked", grants(transfer=False)).state == "DENIED")
        _check(invoke("under-cap", grants(cap=319)).state == "DENIED")
        _check(lab.calls == key_reads == 6 and book.remaining() == 700)
        denied_calls = lab.calls - before
        preferred = grants(local=len(entries) == 2)
        winner = invoke("online", preferred)
        _check(winner.state == "SETTLED" and winner.config == online.config
               and winner.label == "system" and winner.charge == 50)
        _check(book.state("online") == "SETTLED" and book.remaining() == 650 and lab.calls == 7)
        before = lab.calls
        _check(invoke("online", preferred).state == "DENIED")
        _check(lab.calls == key_reads == 7 and book.remaining() == 650)
        duplicate_calls = lab.calls - before

        if len(entries) == 2:
            result = invoke("cpu", grants(transfer=False, local=True))
            _check(result.state == "SETTLED" and result.config == cpu.config
                   and result.label == "system" and result.charge == 0)
            _check(book.state("cpu") == "SETTLED" and lab.calls == key_reads == 7
                   and book.remaining() == 650)
            local.update(state=result.state, label=result.label)

        return {
            "scope": "loopback-https", "ranking": preferred.ranking,
            "online": {"state": winner.state, "label": winner.label, "scores": scores},
            "local": local, "fixture_calls": lab.calls,
            "denied_calls": denied_calls, "duplicate_calls": duplicate_calls,
            "budget_micro_usd": {"cap": book.cap, "evaluations": evaluations,
                                 "dispatch": winner.charge, "remaining": book.remaining()},
        }
