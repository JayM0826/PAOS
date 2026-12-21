"""Ordered service ownership, bounded health recovery. / 服务依赖、资源与有限恢复。"""
from contextlib import ExitStack
import os
import time


class Session:
    """The controller owns all service handles. Optional workers never own the Core.
    控制器管理服务句柄。可选工作进程不持有核心。
    """

    def __init__(self):
        self.live = {}
        self.stack = ExitStack()

    def __enter__(self):
        self.stack.__enter__()
        return self

    def start(self, name, factory, *needs):
        if name in self.live or any(key not in self.live for key in needs):
            raise RuntimeError("service dependency")
        service = self.stack.enter_context(factory())
        self.live[name] = service
        return service

    def __exit__(self, *error):
        self.live.clear()
        self.stack.__exit__(*error)


class Health:
    """One recovery per incident, with an absolute cap for flapping services.
    单次故障仅恢复一次，反复异常有总上限。
    """
    def __init__(self):
        self.failed = set()
        self.restarts = {"assistant": 0, "panel": 0}

    def check(self, name, alive, restart):
        if alive:
            self.failed.discard(name)
            return False
        if name in self.failed or self.restarts[name] >= 3:
            return False
        self.failed.add(name)
        self.restarts[name] += 1
        restart()
        return True


class RatedWorker:
    """Renew before the one-hour rating expires, always outside a claimed task.
    在一小时评级到期前、领取新任务前更新，不重试已经派发的请求。
    """
    def __init__(self, worker, clock=time.monotonic):
        self.worker = worker
        self.clock = clock
        self.mark = (clock(), time.time())

    def ensure(self):
        elapsed = self.clock() - self.mark[0]
        wall = time.time() - self.mark[1]
        if not (0 <= elapsed < 2400 and 0 <= wall < 2400):
            # Six evaluation calls plus a ceiling for the new request.
            # 六次复评和新请求的预留上限。
            if self.worker.remaining < 620:
                raise RuntimeError("insufficient budget")
            self.worker.restart()
            self.mark = (self.clock(), time.time())


def resources():
    cpus = os.cpu_count()
    pages, size = os.sysconf("SC_PHYS_PAGES"), os.sysconf("SC_PAGE_SIZE")
    if not cpus or min(pages, size) <= 0:
        raise RuntimeError("resource discovery")
    return cpus, pages * size // (1024 * 1024)
