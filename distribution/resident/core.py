"""One private Rust Core per resident role. / 每个常驻角色独占一个 Rust 核心。"""
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import os
import stat

from ..assistant.core import Client, CoreError
from . import identity

BUDGET = 512
_RESULTS = ("desktop", "edge", "equal")
_CAPABILITY = {"desktop": "memory.compare", "edge": "memory.indicate"}
_ACCOUNT = "resident"
_SERVICE = "comparison"
_USER = "operator"
_ANCHOR = "enrollment"


def _require(ok):
    if not ok:
        raise CoreError("resident Core denied")


@contextmanager
def _lock(path, *, directory=False, create=False):
    # Guest Linux only. One lease for the session, one for each identity snapshot.
    # 仅用于 Linux 来宾。会话独占账本，每次操作另锁身份目录。
    import fcntl
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    if directory:
        flags |= os.O_DIRECTORY
    if create:
        flags |= os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600)
    try:
        info = os.fstat(fd)
        _require(info.st_uid == os.geteuid() and os.path.samestat(info, path.lstat()))
        if directory:
            _require(info.st_mode == stat.S_IFDIR | 0o700 and path.resolve() == path)
        else:
            _require(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1 and not info.st_size)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


class Ledger:
    """Single-worker, one callback per durable claim. / 一个持久领取只调用一次。"""

    def __init__(self, role):
        _require(type(role) is str and role in _CAPABILITY)
        self.role = role
        self._stack = None
        self._client = self._active = None
        self._history = []
        self.remaining = 0
        self.blocked = True

    @property
    def history(self):
        return tuple(self._history)

    @property
    def latest(self):
        return self._history[-1] if self._history else None

    @property
    def completed(self):
        return len(self._history)

    def __enter__(self):
        _require(self._stack is None and self._client is None and os.geteuid() != 0)
        root = identity.ROOT
        with ExitStack() as stack, _lock(root, directory=True) as directory:
            current = identity.read(self.role)
            self._enrollment = current.enrollment
            names = set(os.listdir(directory))
            fresh = names == {"identity.json"}
            if fresh:
                # Consume the first-boot marker even if initialization fails.
                # 即使建库失败，也不能重复消费首次启动标识。
                _require(current.boots == 1 and os.environ.pop("RESIDENT_FRESH", None) == "1")
            else:
                _require(names - {"core.db-journal"} == {"identity.json", "core.db", "core.lock"})
            stack.enter_context(_lock(root / "core.lock", create=fresh))
            if fresh:
                os.fsync(directory)
            client = Client(root / "core.db", current.domain)
            if not fresh:
                client.args[1] = "system-open"
            self._client = stack.enter_context(client)
            _require(client.call("store_info") == {"version": 2, "archived": False})
            if fresh:
                self._prepare()
                os.fsync(directory)
            self._restore()
            self._stack = stack.pop_all()
        return self

    def __exit__(self, *exc):
        self.blocked = True
        self._client = None
        return self._stack.__exit__(*exc)

    def _write(self, op, **kwargs):
        _require(self._client.call(op, **kwargs) == {})

    def _prepare(self):
        self._write("enroll", id=_USER, kind="user")
        self._write("enroll", id=self.role, kind="device")
        self._write("enroll", id=_ANCHOR, kind="device")
        self._write("bind_identity", id=_ANCHOR, fingerprint=self._enrollment)
        self._write("register", id=_SERVICE, device=self.role, capability=_CAPABILITY[self.role])
        self._write("start_service", id=_SERVICE)
        self._write("account", id=_ACCOUNT, actor=_USER, limit=BUDGET)

    def _key(self, number):
        task = f"comparison.{number}"
        binding = sha256(f"{self._enrollment}:{self.role}:{task}".encode("ascii")).hexdigest()
        return dict(task=task, account=_ACCOUNT, index=0, invocation=f"call.{number}", binding=binding)

    def _balance(self):
        value = self._client.call("balance", account=_ACCOUNT)["remaining"]
        _require(type(value) is int and 0 <= value <= BUDGET)
        return value

    def _restore(self):
        # Verify each receipt against the step and its settled invocation.
        # 每条历史回执均须匹配步骤和已结算的调用，不执行任何业务回调。
        call = self._client.call
        self._write("verify_identity", id=_ANCHOR, epoch=1, fingerprint=self._enrollment)
        service = dict(id=_SERVICE, device=self.role, capability=_CAPABILITY[self.role], state="RUNNING")
        _require(call("list_services") == {"services": [service]})
        status = call("status")
        count = status["tasks"]
        _require(type(count) is int and 0 <= count <= BUDGET and status["accounts"] == 1
                 and status["principals"] == 3 and status["services"] == 1)
        self.remaining = self._balance()
        for number in range(1, count + 1):
            key = self._key(number)
            task = key["task"]
            row = call("inspect", id=task, receipts=True)
            result = row["result"]
            _require(row["steps"] == [dict(service=_SERVICE, index=0, result=result)])
            if row["state"] != "DONE":
                _require(number == count and row["state"] in ("READY", "RUNNING", "UNKNOWN", "CANCELLED")
                         and row["next"] == 0 and result is None
                         and BUDGET - self.remaining in (self.completed, count))
                if row["state"] == "READY":
                    self._write("cancel", id=task)
                elif row["state"] == "RUNNING":
                    self._write("interrupt", id=task, index=0)
                return  # Stay blocked, including a settled charge without a final receipt.
            _require(row["next"] == 1 and result in _RESULTS)
            hold = call("hold", account=_ACCOUNT, invocation=key["invocation"])
            _require(hold == dict(task=task, index=0, binding=key["binding"], ceiling=1,
                                  state="SETTLED", actual=1))
            self._history.append(result)
        _require(self.completed + self.remaining == BUDGET)
        # A grant may be durable before its task is submitted. Never reuse it.
        # 授权可能先于任务提交落盘。此时保持阻断，不复用这份授权。
        last = status["events"]
        tail = call("events", after=last - 1, limit=1)["events"]
        pending = f"grant.{count + 1}"
        if tail == [dict(seq=last, kind="grant", subject=pending)]:
            self._write("revoke", id=pending)
            return
        event = ("task.completed", self._key(count)["task"]) if count else ("account_created", _ACCOUNT)
        self.blocked = not self.remaining or tail != [dict(seq=last, kind=event[0], subject=event[1])]

    def authorized(self):
        if self._active is None:
            return False
        self._write("verify_identity", id=_ANCHOR, epoch=1, fingerprint=self._enrollment)
        self._write("check", id=self._active, index=0)
        return self._current.allowed

    def execute(self, operation):
        _require(not self.blocked and self._client is not None and self.remaining and callable(operation))
        # Pessimistic latch. Any exception, including loss of a Core reply, stops dispatch.
        # 先阻断后派发。任何异常（包括核心应答丢失）均禁止继续。
        with _lock(identity.ROOT, directory=True):
            self._current = identity.read(self.role)
            _require(self._current.enrollment == self._enrollment and self._current.allowed)
            self.blocked = True
            number = self.completed + 1
            key = self._key(number)
            task, grant = key["task"], f"grant.{number}"
            self._write("grant", id=grant, actor=_USER, service=_SERVICE, task=task)
            self._write("submit", id=task, actor=_USER, priority=1,
                        steps=[dict(service=_SERVICE, grant=grant)])
            _require(self._client.call("claim", id=task) == {"index": 0, "service": _SERVICE})
            self._write("reserve", **key, ceiling=1)
            self.remaining -= 1
            self._write("start_hold", **key)
            self._active = task
            try:
                _require(self.authorized())
                result = operation()
                _require(type(result) is str and result in _RESULTS and self.authorized())
            finally:
                self._active = None
            self._write("settle", **key, actual=1)
            self._write("finish", id=task, index=0, result=result)
            _require(self._balance() == self.remaining)
            self._history.append(result)
        self.blocked = not self.remaining
        return result
