"""Resident controller. The display receives snapshots only.
常驻控制器。显示端只接收状态快照。
"""
from contextlib import closing
import os
import signal
import sys
import time

from . import assistant, core, identity, indicator, network, panel

QUERY = "compare device memory"


def event(*parts):
    print("RESIDENT", *parts, flush=True)


def boot_record(device, book):
    return device.boots, device.device, device.generation, book.completed


class Console:
    """One dispatcher owns the keyboard and both local worker handles.
    单一分发器持有键盘和两个本地工作进程句柄。
    """
    local_keys = ()

    def __init__(self, device, book, peer, worker, screen, keys):
        self.device, self.book, self.peer = device, book, peer
        self.worker, self.screen, self.keys = worker, screen, keys
        self.page, self.online, self.visible = 1, False, False
        self.recovery_pending = False

    def snapshot(self, status, approval):
        return dict(
            page=self.page, approval=approval, status=status, edge=self.online,
            device=self.device.device, boots=self.device.boots, allowed=self.device.allowed,
            generation=self.device.generation, remaining=self.book.remaining,
            completed=self.book.completed, latest=self.book.latest or "none",
            blocked=self.book.blocked, worker=self.worker.pid or 0,
            route=self.worker.route, credit=self.worker.remaining,
        )

    def show(self, status, *record, approval=False):
        self.visible = False
        try:
            snapshot = self.snapshot(status, approval)
            self.screen.render(snapshot)
            self.visible = True
        except OSError:
            # A failed frame cannot authorize an action. Keep revoke and quit available.
            # 显示失败时禁止授权，仍允许撤销及退出。
            self.screen.close()
        self.keys.arm()
        if not self.visible:
            event("DISPLAY_DOWN")
        elif record:
            event(*record)

    def recover(self):
        if self.worker.pid is None and not self.recovery_pending:
            self.recovery_pending = True
            try:
                self.worker.restart()
            except (ValueError, RuntimeError):
                self.show("error", "ERROR")
            else:
                self.recovery_pending = False
                self.show("worker", "WORKER")

    def compare(self):
        if (not self.visible or not self.device.allowed or self.book.blocked
                or self.worker.pid is None or self.worker.remaining < 320):
            self.show("denied", "DENIED")
            return
        try:
            result = self.peer.run(lambda: self.worker.decide(QUERY))
        except (ValueError, OSError, EOFError, RuntimeError, core.CoreError):
            # Never repeat a dispatch, even if all we lost was the reply.
            # 即使只丢了回复，也不自动重发。
            self.show("error", "ERROR")
            return
        self.show("done", "DONE", self.book.completed, result)

    def dispatch(self, key):
        self.visible = self.visible and self.screen.alive
        if key == "q":
            self.peer.shutdown()
            return False
        if key == "r":
            self.device.revoke()
            self.show("revoked", "REVOKED")
        elif key == "p":
            self.screen.restart()
            self.show("panel", "PANEL")
        elif not self.visible:
            self.show("denied", "DENIED")
        elif key == "a" and self.device.allowed:
            self.show("allowed", "ALLOWED")
        elif key == "a" and not self.book.blocked:
            self.show("pending", "CONFIRM", approval=True)
            if (self.visible and self.keys.read(approval=True, timeout=30) == "y"
                    and self.screen.alive):
                self.device.allow()
                self.show("allowed", "ALLOWED")
            else:
                self.show("denied", "DENIED")
        elif key == "enter":
            self.compare()
        elif key == "w" and (pid := self.worker.pid) is not None:
            # This child has not been reaped. Never accept a caller-supplied PID.
            # 仅终止本控制器持有且尚未回收的子进程。
            os.kill(pid, signal.SIGKILL)
            deadline = time.monotonic() + 5
            while self.worker.pid is not None and time.monotonic() < deadline:
                time.sleep(.01)
            if self.worker.pid is None:
                self.recover()
            else:
                self.show("error", "ERROR")
        elif key == "t":
            self.device.rotate()
            self.show("rotated", "ROTATED", self.device.generation)
        elif key in tuple("12345678"):
            self.page = int(key)
            self.show("ready", "PAGE", self.page)
        else:
            self.show("denied", "DENIED")
        return True

    def run(self):
        deadline = time.monotonic() + 30
        while not self.online and time.monotonic() < deadline:
            self.online = self.peer.tick(.1)
        self.show("ready", "READY", *boot_record(self.device, self.book))
        discovery_due = time.monotonic() + 2
        while True:
            # Local redraws neither request discovery nor postpone its idle deadline.
            # 本地翻页不触发发现，也不推迟独立的空闲维护时间。
            wait = max(0, discovery_due - time.monotonic()) if self.local_keys else 2
            key = self.keys.read(timeout=wait)
            previous = self.online
            if key not in self.local_keys or time.monotonic() >= discovery_due:
                self.online = self.peer.tick(.01)
                discovery_due = time.monotonic() + 2
            if key is None:
                if previous != self.online and self.visible:
                    self.show("ready")
                self.recover()
            elif not self.dispatch(key):
                break


def run(role):
    if role not in ("desktop", "edge") or os.geteuid() != 1101:
        raise PermissionError("resident role")
    device = identity.boot(role)
    with core.Ledger(role) as book:
        if role == "edge":
            event("EDGE", *boot_record(device, book))
            with indicator.Indicator() as wire:
                network.serve(device, book, wire)
        else:
            with (network.Desktop(device, book) as peer, assistant.Worker() as worker,
                  closing(panel.Keyboard()) as keys, closing(panel.Panel()) as screen):
                Console(device, book, peer, worker, screen, keys).run()
    event("STOP")


if __name__ == "__main__":
    try:
        run(sys.argv[1])
    except Exception as exc:
        # Never print arguments, credentials, frame contents or exception messages.
        # 只记录固定代码位置和异常类别。
        trace = exc.__traceback__
        where = "entry"
        while trace:
            name = trace.tb_frame.f_globals.get("__name__", "")
            if name.startswith("distribution.resident."):
                where = f"{name.rsplit('.', 1)[-1]}-{trace.tb_lineno}"
            trace = trace.tb_next
        event("FAIL", where, type(exc).__name__)
        sys.exit(1)
