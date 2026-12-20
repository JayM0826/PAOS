"""One approved memory intent on the guest's HTTPS loopback.
来宾仅在 HTTPS 回环上处理一次获准的内存查询。
"""

from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

from ..inference import ratings, runtime
from ..inference.budget import Ledger
from ..inference.fixture import Fixture
from ..inference.schedule import Policy


@dataclass(frozen=True, slots=True)
class _Operation:
    """Image-owned declarations, never supplied by the caller. / 声明随镜像提供。"""
    query: str
    code: str
    mode: str = "required"
    standard: str = "status-v1"
    minimum: tuple[tuple[str, int], ...] = (("en", 100), ("zh", 100), ("overall", 100))
    ceiling: int = 320


_OPERATIONS = (_Operation("compare device memory", "compare"),
               _Operation("show memory usage", "show"))
_EVALUATION = "assistant.eval"
_ACCOUNT = 1000
_CHARGE = 50


def _require(ok):
    if not ok:
        raise ValueError("assistant inference denied")


def _ledger(root):
    # Store.begin owns creation. Never start a new account on recovery.
    # 账本由 Store.begin 创建，恢复时不得另开账户。
    _require(type(root) is str and Path(root).is_absolute())
    folder = Path(root)
    info = folder.lstat()
    _require(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o700
             and info.st_uid == os.geteuid() and folder.resolve(strict=True) == folder)
    path = folder / "budget.db"
    _require(path.is_file())
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600
             and info.st_uid == os.geteuid() and info.st_nlink == 1)
    book = Ledger(str(path), _ACCOUNT)
    _require(book.remaining() == _ACCOUNT)
    # A canceled reservation also consumes the invocation identity.
    # 即使预留已取消，也不能再次使用该调用标识。
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema = OFF")
        _require(db.execute("SELECT 1 FROM intents LIMIT 1").fetchone() is None)
    return book


def route(query: str, root: str, authorized: Callable[[], bool], *, ledger=None) -> tuple[int, int]:
    """Return simulated cost and balance. No authority to sample a device.
    仅返回模拟费用和余额，不授予设备采样权。
    """
    _require(type(query) is str and callable(authorized))
    op = next((item for item in _OPERATIONS if item.query == query), None)
    _require(op is not None and op.mode == "required" and op.standard == ratings.STANDARD
             and len(ratings.CASES) == 6 and authorized() is True)
    # The guest always passes the Core ledger. Only historical standalone tests use SQLite here.
    # 来宾始终传入 Core 账本，旧版独立回归测试沿用本地 SQLite。
    book = _ledger(root) if ledger is None else ledger
    _require(book.remaining() == _ACCOUNT)
    with Fixture() as lab:
        _require(re.fullmatch(r"https://127\.0\.0\.1:[1-9][0-9]{0,4}/v1/chat/completions", lab.endpoint))
        target = runtime.Target(lab.endpoint, "sample", "assistant-v1", 1000, 2000)
        _require(target.ceiling == op.ceiling)
        revision = f"memory-{op.code}-v1"

        def grants(evaluate=False):
            # B55 rechecks before and after the durable start transaction.
            # 第 55 批运行时在持久登记开始状态前后均复核授权。
            _require(authorized() is True)
            return Policy(execute=True, spend=True, transfers=(target.config,), local_opt_in=False,
                          minimum=dict(op.minimum), cap=op.ceiling, revision=revision,
                          ranking="online-first", evaluate=evaluate)

        def key(config):
            # Each reservation precedes this lookup. Check every prior debit.
            # 取临时凭据时当前预留已生效，逐笔核对之前的扣款。
            _require(config == target.config and 0 <= lab.calls < 7
                     and book.remaining() == _ACCOUNT - op.ceiling - _CHARGE * lab.calls)
            return lab.api_key

        report = runtime.evaluate(target, lambda: grants(True), book, key,
                                  _EVALUATION, context=lab.context)
        scores = ratings.verify(report, target.config, target.revision, int(time.time()))
        _require(scores == dict(op.minimum) and lab.calls == 6 and book.remaining() == 700
                 and all(book.state(f"{_EVALUATION}.{n}") == "SETTLED" for n in range(1, 7)))
        invocation = f"assistant.{op.code}"
        result = runtime.dispatch(invocation, op.query, lambda: (runtime.Entry(target, report),),
                                  grants, book, key, context=lab.context)
        _require(type(result) is runtime.Result and type(result.charge) is int
                 and type(result.prompt_tokens) is int and type(result.completion_tokens) is int
                 and result == runtime.Result("SETTLED", target.config, "system", _CHARGE,
                                               48, 1, revision, "online-first"))
    remaining = book.remaining()
    _require(authorized() is True and lab.calls == 7 and remaining == 650
             and book.state(invocation) == "SETTLED")
    return _ACCOUNT - remaining, remaining
