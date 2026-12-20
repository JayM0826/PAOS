"""Dispatch a single median to an isolated worker. / 向隔离进程派发单步中位数任务。"""
from pathlib import Path
import re

from . import worker


# Core sorts 1–96 byte ASCII IDs, ending at 'z'. Seek the exact predecessor of
# 'stats' for a bounded lookup even when the registry spans many pages.
# Core 按 ASCII 排序，ID 最长 96 字节，最大字符为 z。从 stats 的直接前驱查询，避免扫描全表。
_BEFORE_STATS = "statr".ljust(96, "z")


def _preflight(client, task: str) -> None:
    # Plans and service bindings are immutable. Leave other work unclaimed.
    # 任务计划与服务绑定不可修改。其他任务留给相应的执行者。
    plan = client.call("inspect", id=task, receipts=True)
    expected = {"state": "READY", "next": 0, "result": None,
                "steps": [{"index": 0, "service": "stats", "result": None}]}
    if (plan != expected or type(plan["next"]) is not int
            or type(plan["steps"][0]["index"]) is not int):
        raise RuntimeError("expected one ready stats step")

    page = client.call("list_services", after=_BEFORE_STATS, limit=1)
    rows = page.get("services") if type(page) is dict else None
    if (type(rows) is not list or len(rows) != 1 or type(rows[0]) is not dict
            or rows[0].get("id") != "stats" or rows[0].get("state") != "RUNNING"
            or rows[0].get("capability") != "stats.median"):
        raise RuntimeError("median service unavailable")


def run(client, binary: Path, task: str, samples: list[int]) -> int:
    """Return only after Core accepts the receipt. / 仅在核心确认回执后返回。"""
    if type(task) is not str or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,96}", task):
        raise RuntimeError("invalid task ID")
    worker.validate(samples)
    samples = samples.copy()
    _preflight(client, task)

    # No confirmed claim means no authority to interrupt a competing worker.
    # 未确认领取成功时，不能中断其他执行者。
    claim = client.call("claim", id=task)
    step = {"id": task, "index": 0}
    try:
        if claim != {"index": 0, "service": "stats"} or type(claim["index"]) is not int:
            raise RuntimeError("unexpected claim")
        if client.call("check", **step) != {}:
            raise RuntimeError("unexpected dispatch acknowledgement")
        result = worker.run(binary, samples)
        if client.call("check", **step) != {}:
            raise RuntimeError("unexpected completion acknowledgement")
        if client.call("finish", **step, result=str(result)) != {}:
            raise RuntimeError("unexpected receipt acknowledgement")
        return result
    except BaseException as failure:
        # Target our claim only. A new service activation may already be live.
        # 仅中断自己领取的步骤，服务可能已经重新启动。
        try:
            if client.call("interrupt", **step) != {}:
                raise RuntimeError("unexpected interrupt acknowledgement")
        except Exception as exc:
            warning = "task outcome unconfirmed, inspect before recovery"
            if isinstance(failure, Exception):
                raise RuntimeError(warning) from exc
            # Preserve cancellation and exit status even when cleanup fails.
            # 清理失败也要保留原来的取消信号和退出码。
            failure.add_note(warning)
        raise
