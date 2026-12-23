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
    from . import desk, history, panel, reports, notestore, filestore

    user = reports.open_user(device, book)
    peer = group.start("discovery", lambda: network.Desktop(device, book), "core")
    try:
        worker = group.start("assistant", assistant.Worker, "core")
    except Exception as exc:
        print("RESIDENT FAIL", assistant.startup_code(exc), flush=True)
        raise SystemExit(1) from None
    rated = services.RatedWorker(worker)
    health = services.Health()
    keys = group.start("keyboard", lambda: closing(panel.Keyboard()), "core")
    screen = group.start("panel", lambda: closing(panel.Panel()), "keyboard")

    class Desktop(guest.Console):
        @property
        def local_keys(self):
            # Typing must not drive peer discovery. Keep the normal idle timer.
            # 文字输入不触发发现，空闲计时保持不变。
            if self.desk.active:
                return panel.Keyboard.local_inputs
            return ("9", "o", "n", "f1", "f2", "f3", "f4", "f5", "f8", "f9")

        def __init__(self, *args):
            super().__init__(*args)
            self.view = history.browse(user)
            self.display = None
            self.desk = desk.Desk(notestore.NotesStore(device), filestore.FileStore(device))

        def show(self, status, *record, approval=False):
            self.keys.local = self.desk.active
            super().show(status, *record, approval=approval)

        def recent(self):
            if self.view is None:
                return []
            return [self.view.go(n).current for n in range(min(8, self.view.count), 0, -1)]

        def snapshot(self, status, approval):
            if self.desk.active and not approval:
                rows = self.recent()
                app = self.desk.snapshot(rows)
                if app["app"] != "notes":
                    app["notes"] = desk.notes.Notes().snapshot()
                return dict(super().snapshot(status, False), report=None, desk=app, rows=rows)
            # Reuse display metadata only. Actions always check live grants and funds.
            # 翻页只复用显示字段，实际操作始终重新核验权限和余额。
            reading = self.page == 9 and not approval
            if reading and status == "ready" and self.display is not None:
                data = dict(self.display, page=9, status=status, edge=self.online)
            else:
                data = super().snapshot(status, approval)
                if not approval:
                    self.display = data
            report = self.view.current if reading and self.view is not None else None
            return dict(data, report=report)

        def dispatch(self, key):
            # Local typing must never fall through to a system command.
            # 本地输入即使遇到显示故障也不得转为系统命令。
            if self.desk.active or key in ("f1", "f2", "f3", "f4", "f5", "f8", "f9"):
                if not self.visible or not self.screen.alive or self.view is None:
                    if key == "esc" and self.desk.active:
                        self.desk.handle(key)
                        self.page = 1
                    self.show("denied", "DENIED")
                    return True
                self.desk.handle(key)
                self.page = 1
                name = self.desk.snapshot(self.recent())["app"] if self.desk.active else "closed"
                self.show("ready", "DESK", name)
                return True
            if (key in self.local_keys and (key == "9" or self.page == 9)
                    and self.visible and self.screen.alive):
                self.page = 9
                if self.view is None:
                    self.show("error", "ERROR")
                elif key == "9":
                    if self.view.count:
                        self.view = self.view.go(1)
                    self.show("ready", "PAGE", 9)
                else:
                    self.view = self.view.older() if key == "o" else self.view.newer()
                    row = self.view.current
                    self.show("ready", "HISTORY", row["number"] if row else 0, self.view.count)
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
            if (self.view is None or not self.visible or not self.device.allowed or self.book.blocked
                    or self.worker.pid is None or self.worker.remaining < 320):
                self.show("denied", "DENIED")
                return
            try:
                rated.ensure()
                if not self.screen.alive or not self.visible or not self.device.allowed or self.book.blocked:
                    self.show("denied", "DENIED")
                    return
                result = self.peer.run(lambda: self.worker.decide(guest.QUERY))
                # A failed publication or verification invalidates the previous view.
                # 发布或复验失败后禁止再显示旧记录或派发任务。
                self.view = None
                user.publish(self.book.completed, result, *self.peer.samples, low=self.peer.low)
                self.view = history.browse(user)
            except (ValueError, OSError, EOFError, RuntimeError, core.CoreError):
                if self.view is not None and self.view.count != self.book.completed:
                    self.view = None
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
