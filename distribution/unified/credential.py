"""Ephemeral caller-bound credential release inside one trusted classifier child.
仅在受信任的分类子进程内按请求临时供应一次凭据。
"""
import os
import re
from threading import Lock
import time

from ..inference import provider
from . import doc_task, resident_query


def _disable_dumps():
    # Linux may pipe core dumps despite RLIMIT_CORE. Disable dumpability too.
    # Linux 管道式核心转储可能忽略大小限制，因此同时禁用进程转储。
    import ctypes
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    prctl = ctypes.CDLL(None).prctl
    prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    prctl.restype = ctypes.c_int
    provider._require(prctl(4, 0, 0, 0, 0) == 0 and prctl(3, 0, 0, 0, 0) == 0)


class _Lease:
    """Never cache the credential or supplier. / 不缓存密钥或供应函数。"""

    def __init__(self, *, isolated=False):
        provider._require(type(isolated) is bool)
        self._pid = os.getpid()
        self._isolated = isolated
        self._peer = None
        self.check_owner()
        self._lock = Lock()
        self._expires = time.monotonic_ns() + 25_000_000_000
        self._spent = False
        self._revoked = False

    def check_owner(self):
        # Reject a fork before touching a possibly inherited locked mutex.
        # 在访问可能继承的已锁互斥量之前拒绝派生进程。
        provider._require(os.getpid() == self._pid)
        if self._isolated:
            provider._require(os.getresuid() == os.getresgid() == (1102, 1102, 1102)
                              and os.getgroups() == [])

    def bind_peer(self, host, model, pin):
        # Bind once to the operator-approved leaf. TLS must still verify it.
        # 仅绑定一次操作者批准的叶证书摘要，仍须由 TLS 校验证书。
        self.check_owner()
        with self._lock:
            provider._require(self._isolated and not self._spent and not self._revoked
                              and self._peer is None and time.monotonic_ns() < self._expires
                              and host == "llmapi.paratera.com" and model == doc_task.MODEL
                              and type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin))
            self._peer = (host, model, pin)

    def revoke(self):
        provider._require(os.getpid() == self._pid)
        with self._lock:
            self._revoked = True

    def take(self, host, model, fetch, *, pin=None):
        # Called by guest_status only after TLS hostname, chain and pin checks.
        # 仅在 guest_status 核验 TLS 主机、证书链与指纹后调用。
        self.check_owner()
        with self._lock:
            provider._require(not self._spent)
            self._spent = True
            if self._isolated:
                provider._require(self._peer == (host, model, pin))
            provider._require(not self._revoked and time.monotonic_ns() < self._expires
                              and host == "llmapi.paratera.com" and model == doc_task.MODEL)
        value = fetch()
        self.check_owner()
        with self._lock:
            provider._require(not self._revoked and time.monotonic_ns() < self._expires)
        return value


def query(*, isolated=False, native_fd=None) -> provider.Reply:
    """Child entry after durable admission. / 持久化准入后的子进程入口。"""
    try:
        _disable_dumps()
        lease = _Lease(isolated=isolated)
        try:
            if native_fd is not None:
                provider._require(isolated)
                from . import native_transport
                return native_transport._attempt(native_fd, lease)
            return resident_query._attempt(lease=lease, isolated=isolated)
        finally:
            lease.revoke()
    except Exception:
        pass
    finally:
        if type(native_fd) is int and native_fd >= 3:
            try:
                os.close(native_fd)
            except (OSError, OverflowError):
                pass
    raise provider.ProviderError("classification unavailable") from None
