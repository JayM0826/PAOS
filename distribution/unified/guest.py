"""v0.7 Alpha session controller. / 统一会话控制器。"""
from contextlib import closing
import os
import sys
import time

from ..resident import core, identity
from . import services, network


def desktop(group, device, book):
    # No UI imports in the headless boot path.
    # 无屏引导路径不加载界面。
    from ..resident import assistant, guest
    from . import panel, reports

    user = reports.open_user(device, book)
    peer = group.start("discovery", lambda: network.Desktop(device, book), "core")
    worker = group.start("assistant", assistant.Worker, "core")
    rated = services.RatedWorker(worker)
    health = services.Health()
    keys = group.start("keyboard", lambda: closing(panel.Keyboard()), "core")
    screen = group.start("panel", lambda: closing(panel.Panel()), "keyboard")

    class Desktop(guest.Console):
        failed_save = False

        def snapshot(self, status, approval):
            return dict(super().snapshot(status, approval), report=user.latest)

        def dispatch(self, key):
            if key == "9" and self.visible and self.screen.alive:
                self.page = 9
                self.show("ready", "PAGE", 9)
                return True
            if key == "w" and health.restarts["assistant"] >= 3:
                self.show("denied", "DENIED")
                return True
            return super().dispatch(key)

        def recover(self):
            try:
                if health.check("panel", self.screen.alive, self.screen.restart):
                    health.check("panel", True, None)
                    self.show("panel", "PANEL")
                if health.check("assistant", self.worker.pid is not None, self.worker.restart):
                    health.check("assistant", True, None)
                    rated.mark = (rated.clock(), time.time())
                    self.show("worker", "WORKER")
            except (RuntimeError, OSError, ValueError):
                self.show("error", "ERROR")

        def compare(self):
            if (self.failed_save or not self.visible or not self.device.allowed or self.book.blocked
                    or self.worker.pid is None or self.worker.remaining < 320):
                self.show("denied", "DENIED")
                return
            try:
                rated.ensure()
                if not self.screen.alive or not self.visible or not self.device.allowed or self.book.blocked:
                    self.show("denied", "DENIED")
                    return
                result = self.peer.run(lambda: self.worker.decide(guest.QUERY))
                self.failed_save = True
                user.publish(self.book.completed, result, *self.peer.samples, low=self.peer.low)
                self.failed_save = False
            except (ValueError, OSError, EOFError, RuntimeError, core.CoreError):
                self.show("error", "ERROR")
                return
            self.show("done", "DONE", self.book.completed, result)

    Desktop(device, book, peer, worker, screen, keys).run()


def run(role):
    if role not in ("desktop", "edge") or os.geteuid() != 1101:
        raise PermissionError("role")
    services.resources()
    device = identity.boot(role)
    with services.Session() as group:
        book = group.start("core", lambda: core.Ledger(role))
        if role == "edge":
            from .indicator import Indicator
            print("RESIDENT EDGE", device.boots, device.device, device.generation,
                  book.completed, flush=True)
            wire = group.start("micro", Indicator, "core")
            network.serve(device, book, wire)
        else:
            desktop(group, device, book)
    print("RESIDENT STOP", flush=True)


if __name__ == "__main__":
    try:
        run(sys.argv[1])
    except Exception as exc:
        trace = exc.__traceback__
        where = "entry"
        while trace:
            name = trace.tb_frame.f_globals.get("__name__", "")
            if name.startswith("distribution."):
                where = f"{name.rsplit('.', 1)[-1]}-{trace.tb_lineno}"
            trace = trace.tb_next
        print("RESIDENT FAIL", where, type(exc).__name__, flush=True)
        sys.exit(1)
