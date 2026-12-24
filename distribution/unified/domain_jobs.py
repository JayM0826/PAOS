"""Bounded in-memory dispatch for two local actors. No results or automatic retries.
两个本地身份共用的有界内存调度器。不保存执行结果，不自动重试。
"""
from collections import deque
from threading import Condition, Thread, current_thread

from .agent_service import reading, valid_name


MAX_PENDING = 8
MAX_RECORDS = 128
WORKERS = 2


def _valid_id(value):
    return type(value) is int and 1 <= value <= MAX_RECORDS


def _done(task, n):
    if (type(task) is not dict or task.keys() != {"id", "cap", "name", "status", "result"}
            or type(task["id"]) is not int or task["id"] != n
            or type(task["status"]) is not str or task["status"] != "done"):
        return False
    cap, name = task["cap"], task["name"]
    if type(cap) is not str or type(name) is not str or not reading(cap, task["result"]):
        return False
    if cap == "memory.read":
        return name == ""
    return cap in ("file.inspect", "file.protect") and valid_name(name)


def _status(reply, n):
    # A malformed or lost acknowledgement cannot establish a denial.
    # 异常或丢失的回执不能证明操作已被拒绝。
    if type(reply) is dict:
        if reply.keys() == {"ok", "data"} and reply["ok"] is True and _done(reply["data"], n):
            return "done"
        if (reply.keys() == {"ok", "error"} and reply["ok"] is False
                and reply["error"] in ("denied", "invalid", "full")):
            return "denied"
    return "uncertain"


class Jobs:
    """Caller owns authorization, serialization of effects and durable receipts.
    调用方负责鉴权、实际操作的串行提交与持久化回执。
    """

    def __init__(self, run):
        if not callable(run):
            raise ValueError("invalid dispatcher")
        self._run = run
        self._changed = Condition()
        self._records = []
        self._queue = deque()
        self._pending = set()
        self._closed = False
        self._workers = []
        try:
            for n in range(WORKERS):
                thread = Thread(target=self._worker, name=f"paos-job-{n+1}")
                thread.start()
                self._workers.append(thread)
        except BaseException:
            self.close()
            raise

    def submit(self, actor, n, grant=None):
        if (type(actor) is not str or actor not in ("alpha", "beta") or not _valid_id(n)
                or grant is not None and not (type(grant) is int and 1 <= grant <= 32)):
            raise ValueError("invalid job")
        with self._changed:
            if self._closed or n in self._pending:
                raise ValueError("job unavailable")
            if len(self._records) >= MAX_RECORDS or len(self._pending) >= MAX_PENDING:
                raise OverflowError("job capacity reached")
            jid = len(self._records) + 1
            self._records.append(dict(id=jid, actor=actor, task=n, status="queued"))
            self._pending.add(n)
            self._queue.append((jid, grant))
            self._changed.notify()
            return jid

    def list(self):
        with self._changed:
            return [row.copy() for row in self._records]

    def cancel(self, jid):
        with self._changed:
            if not _valid_id(jid) or jid > len(self._records):
                raise ValueError("unknown job")
            row = self._records[jid-1]
            if row["status"] != "queued":
                return False
            entry = next(item for item in self._queue if item[0] == jid)
            self._queue.remove(entry)
            self._finish(row, "cancelled")
            return True

    def _finish(self, row, status):
        row["status"] = status
        self._pending.remove(row["task"])

    def _worker(self):
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._closed or self._queue)
                if self._closed:
                    return
                jid, grant = self._queue.popleft()
                row = self._records[jid-1]
                row["status"] = "running"
            # Never hold the scheduling lock across a call to the authority.
            # 调用授权方期间不持有调度锁。
            request = dict(op="task.run", id=row["task"])
            if grant is not None:
                request["grant"] = grant
            try:
                status = _status(self._run(row["actor"], request), row["task"])
            except Exception:
                status = "uncertain"
            del request, grant
            with self._changed:
                self._finish(row, status)

    def close(self):
        """Stop admissions, cancel queued work and wait for both workers.
        停止接收、取消排队任务，等待两个工作线程退出。
        """
        if current_thread() in self._workers:
            raise ValueError("worker cannot close dispatcher")
        with self._changed:
            self._closed = True
            while self._queue:
                jid, _ = self._queue.popleft()
                self._finish(self._records[jid-1], "cancelled")
            self._changed.notify_all()
        for worker in self._workers:
            worker.join()
