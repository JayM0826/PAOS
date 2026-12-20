"""Bound private Core command session. / 受限的本地核心命令会话。"""
from pathlib import Path
from distribution.corelab.check import Session


class Client(Session):
    """One trusted operator, one domain, one command at a time.
    单一受信操作者与计算域。命令须串行执行。
    """
    def __init__(self, binary: Path, db: Path, owner: str, mode="system-open"):
        super().__init__(binary, db, mode=mode, owner=owner)
        self._failed = False

    def request(self, obj):
        if self._failed:
            raise RuntimeError("Core session unusable")
        try:
            return super().request(obj)
        except BaseException as exc:
            # Killing the process leaves buffered replies readable. Invalidate
            # the stream before cleanup, including on caller cancellation.
            # 终止进程后管道中仍可能留有回复。先作废会话，调用者中断时也一样。
            self._failed = True
            self.proc.kill()
            if isinstance(exc, (OSError, RuntimeError, ValueError)):
                raise RuntimeError("Core outcome unconfirmed") from exc
            raise