"""Ephemeral caller-bound credential release inside one trusted classifier child.
仅在受信任的分类子进程内按请求临时供应一次凭据。
"""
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

    def __init__(self):
        self._lock = Lock()
        self._expires = time.monotonic_ns() + 25_000_000_000
        self._spent = False
        self._revoked = False

    def revoke(self):
        with self._lock:
            self._revoked = True

    def take(self, host, model, fetch):
        # Called by guest_status only after TLS hostname, chain and pin checks.
        # 仅在 guest_status 核验 TLS 主机、证书链与指纹后调用。
        with self._lock:
            provider._require(not self._spent)
            self._spent = True
            provider._require(not self._revoked and time.monotonic_ns() < self._expires
                              and host == "llmapi.paratera.com" and model == doc_task.MODEL)
        value = fetch()
        with self._lock:
            provider._require(not self._revoked and time.monotonic_ns() < self._expires)
        return value


def query() -> provider.Reply:
    """Child entry after durable admission. / 持久化准入后的子进程入口。"""
    try:
        _disable_dumps()
        lease = _Lease()
        try:
            return resident_query._attempt(lease=lease)
        finally:
            lease.revoke()
    except Exception:
        pass
    raise provider.ProviderError("classification unavailable") from None
