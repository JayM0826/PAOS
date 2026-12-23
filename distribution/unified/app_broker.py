"""One trusted host session for pinned memory views. / 固定摘要内存视图的可信宿主会话。"""

from threading import Lock

from ..assistant.core import Client, CoreError
from ..standalone import guest
from . import app_manifest


def _require(ok):
    if not ok:
        raise CoreError("application session unavailable")


class Broker:
    """The caller owns a fresh private Client and supplies approved pins.
    调用方持有新建的私有 Core 客户端并提供已批准摘要。
    """

    def __init__(self, api: Client):
        self._api = api
        self._actors = set()
        self._count = 0
        self._lock = Lock()
        self._ready = False
        guest.start_memory(api)
        self._ready = True

    def run(self, raw: bytes, pin: str) -> dict:
        # A failed admission or uncertain task closes this session. Never
        # continue on the pipe after losing a receipt.
        # 准入失败或任务未决即封锁会话，丢失回执后不继续使用管道。
        _require(self._lock.acquire(blocking=False))
        try:
            _require(self._ready and self._count < guest.LIMIT)
            self._ready = False
            manifest = app_manifest.parse(raw, pin)
            result = self._execute(manifest, pin)
            self._ready = True
            return result
        finally:
            self._lock.release()

    def _execute(self, manifest, pin):
        # The lab registry admits only user and device. This user represents
        # a host delegation scoped to one exact manifest, not an authenticated app.
        # 实验登记仅支持用户与设备。此用户表示宿主对单份清单的委托，不证明应用身份。
        actor = "app." + pin
        if actor not in self._actors:
            guest.write(self._api, "enroll", id=actor, kind="user")
            self._actors.add(actor)
        self._count += 1
        task = f"app.{self._count}"
        grant = f"app.allow.{self._count}"
        view = manifest["view"]
        value = guest.measure_once(self._api, actor, task, grant, view=view)
        return dict(id=manifest["id"], view=view, value=value, task=task)
