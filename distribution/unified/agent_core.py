"""One private Rust Core per boot. / 每次启动独立创建常驻 Rust 核心。"""

from contextlib import ExitStack, contextmanager
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Lock

from ..assistant import core


_CAPS = {
    "memory.read": (0, 2**63 - 1),
    "file.inspect": (1, 80),
    "file.protect": (1, 1),  # Success only. / 仅接受成功标志，解除保护由人操作。
}


def _require(ok):
    if not ok:
        raise core.CoreError("invalid agent Core receipt")


class Runtime:
    """Only the trusted host calls this API. The callback is local, never IPC input.
    仅限可信宿主调用。回调由宿主提供，不接受 IPC 传入的代码。
    """

    def __init__(self, directory):
        self._root = Path(directory).absolute()
        self._api = None
        self._ready = False
        self._lock = Lock()
        self._grants = {}
        self._devices = {}
        self._targets = {}
        self._apps = {}
        self._app_history = set()
        self._stack = ExitStack()

    @property
    def healthy(self):
        return self._ready and self._api.proc.poll() is None

    def _write(self, op, **fields):
        reply = self._api.call(op, **fields)
        _require(type(reply) is dict and not reply)

    def __enter__(self):
        _require(self._api is None)
        with ExitStack() as stack:
            tmp = stack.enter_context(TemporaryDirectory(dir=self._root))
            self._api = stack.enter_context(core.Client(
                str(Path(tmp) / "core.db"), os.urandom(32).hex()))
            # Session bindings only, not device certificates. / 临时会话绑定，不证明硬件身份。
            self._bindings = dict(user_epoch=1, device_epoch=1)
            for principal, kind in (("operator", "user"), ("agent", "device")):
                fingerprint = os.urandom(32).hex()
                self._bindings[kind + "_fingerprint"] = fingerprint
                self._write("enroll", id=principal, kind=kind)
                self._write("bind_identity", id=principal, fingerprint=fingerprint)
            for cap in _CAPS:
                self._write("register", id="agent." + cap, device="agent", capability=cap)
                self._write("start_service", id="agent." + cap)
            self._stack = stack.pop_all()
        self._ready = True
        return self

    def __exit__(self, *args):
        self._ready = False
        self._grants.clear()
        return self._stack.__exit__(*args)

    @contextmanager
    def _operation(self, n, cap, caps=_CAPS):
        if (type(n) is not int or not 0 < n < 2**63 or type(cap) is not str
                or cap not in caps or not self._lock.acquire(blocking=False)):
            yield False
            return
        try:
            yield self.healthy
        except (core.CoreError, OSError):
            # Never reuse a disputed pipe. / 回执不确定时封锁整个会话。
            self._ready = False
        finally:
            self._lock.release()

    def bind_actor(self, actor, label, epoch):
        # A session device for this durable local generation. No key material.
        # 持久主体代次在本次会话的设备映射，不含密钥。
        device = f"{actor}.{epoch}"
        fingerprint = label + format(epoch, "032x")
        self._write("enroll", id=device, kind="device")
        self._write("bind_identity", id=device, fingerprint=fingerprint)
        for cap in _CAPS:
            self._write("register", id=device + "." + cap, device=device, capability=cap)
            self._write("start_service", id=device + "." + cap)
        self._devices[actor] = device, dict(self._bindings, device_fingerprint=fingerprint)

    def bind_task(self, n, actor):
        _require(n not in self._targets and n not in self._grants)
        self._targets[n] = self._devices[actor]

    def approve(self, n, cap):
        with self._operation(n, cap) as active:
            if active and n not in self._grants:
                device, bindings = self._targets.get(n, ("agent", self._bindings))
                self._write("trusted_grant", id=f"permit.{n}", actor="operator",
                            task=f"task.{n}", service=device + "." + cap, **bindings)
                self._grants[n] = cap
                return True
        return False

    def revoke(self, n, cap):
        with self._operation(n, cap) as active:
            if active and self._grants.get(n) == cap:
                self._grants[n] = None
                self._write("revoke", id=f"permit.{n}")
                return True
        return False

    def execute(self, n, cap, callback):
        with self._operation(n, cap) as active:
            if active and self._grants.get(n) == cap and callable(callback):
                self._grants[n] = None
                service = self._targets.get(n, ("agent",))[0] + "." + cap
                return self._dispatch(f"task.{n}", f"permit.{n}", service, cap, callback)
        return None

    def app_read(self, n, pin, cap, callback):
        """Trusted host supplies a verified package digest and a local read callback.
        可信宿主提供已核验的包摘要及本地读取回调，跨启动的去重由持久历史负责。
        """
        return self._app_request(n, pin, cap, callback, {k: _CAPS[k] for k in ("file.inspect", "memory.read")}, 128)

    def app_snapshot(self, n, pin, cap, callback):
        """API 2 receipt counts delivered snapshot bytes. / API 2 回执为快照字节数。"""
        return self._app_request(n, pin, cap, callback,
                                 {key: (1, 2**21) for key in (
                                     "documents.read", "resources.read", "files.read",
                                     "process.read", "network.read", "devices.read", "events.read")}, 2**63-1)

    def _app_request(self, n, pin, cap, callback, caps, maximum):
        with self._operation(n, cap, caps) as active:
            if (not active or n > maximum or n in self._app_history or type(pin) is not str
                    or not re.fullmatch("[0-9a-f]{64}", pin)
                    or not callable(callback)):
                return None
            # Reserve before the first write. Never fall back to a generic agent.
            # 首次写入前即占用编号，任何失败都不得回退至通用智能体。
            self._app_history.add(n)
            device = "app." + pin
            service = device + "." + cap
            if pin not in self._apps:
                self._write("enroll", id=device, kind="device")
                self._write("bind_identity", id=device, fingerprint=pin)
                self._write("register", id=service, device=device, capability=cap)
                self._write("start_service", id=service)
                self._apps[pin] = cap
            elif self._apps[pin] != cap:
                # One immutable capability per package. / 同一包摘要只绑定一种能力。
                return None
            task, grant = f"app.task.{n}", f"app.permit.{n}"
            self._write("trusted_grant", id=grant, actor="operator", task=task,
                        service=service, **dict(self._bindings, device_fingerprint=pin))
            return self._dispatch(task, grant, service, cap, callback, caps)
        return None

    def _dispatch(self, task, grant, service, cap, callback, caps=_CAPS):
        self._write("submit", id=task, actor="operator", priority=1,
                    steps=[dict(service=service, grant=grant)])
        claim = self._api.call("claim", id=task)
        _require(type(claim) is dict and claim == dict(service=service, index=0)
                 and type(claim["index"]) is int)
        self._write("check", id=task, index=0)
        try:
            value = callback()
        except Exception:
            value = None
        low, high = caps[cap]
        if type(value) is not int or not low <= value <= high:
            self._write("interrupt", id=task, index=0)
            return None
        result = str(value)
        self._write("finish", id=task, index=0, result=result)
        receipt = self._api.call("inspect", id=task, receipts=True)
        expected = dict(state="DONE", next=1, result=result,
                        steps=[dict(index=0, service=service, result=result)])
        _require(type(receipt) is dict and receipt == expected
                 and type(receipt["next"]) is int and type(receipt["steps"][0]["index"]) is int)
        return value
