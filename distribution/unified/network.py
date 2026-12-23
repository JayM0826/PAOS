"""Resident transport with committed readings and Edge health. / 已提交的双端采样与 Edge 本地健康检查。"""
from contextlib import closing, contextmanager
from enum import Enum, auto
import select
import time

from ..fabric import jobs
from ..fabric.discovery import Discovery, TTL
from ..resident import network as resident
from .link_state import EdgeLink, State


class _Directory(Discovery):
    """A rebooted peer can restart its untrusted announcement counter.
    对端重启后允许重新通告。发现不代表认证。
    """
    def __init__(self, role, monitor=None):
        super().__init__(role)
        self._peer = "desktop" if role == "edge" else "edge"
        self._monitor = monitor

    def tick(self, timeout=.1):
        # Retain our own transmit counter. Forget only an expired candidate,
        # never the transport pin, task sequence or grant.
        # 保留本端发送序号。只清理过期候选，不改变证书固定、任务序号或授权。
        if self._peer not in self.peers():
            self._seen.pop(self._peer, None)
        super().tick(timeout)
        if self._monitor is not None:
            self._monitor.observe(self._peer in self.peers())


class Desktop(resident.Desktop):
    """Expose only the pair from the last successful request. / 仅提供最近一次成功请求的读数。"""
    def __init__(self, device, book):
        super().__init__(device, book, discovery=_Directory)
        self.samples = self.low = None

    def run(self, decide):
        self.samples = self.low = None
        winner, readings = self._exchange(decide)
        # Do not resample or infer the winner from rounded display numbers.
        # 不重新采样，胜者直接取自按 KiB 计算的双端提交结果。
        self.samples = tuple(available // 1024 for _, available in readings)
        self.low = tuple(5 * available < total for total, available in readings)
        return winner


class _Health:
    """Only local diagnostics. No peer channel, Core, inference or UART access.
    仅用于本机诊断，不持有对端连接、Core、推理或串口句柄。
    """
    def __init__(self):
        self.present = self.paired = False
        self.periods = self.attempts = 0
        self.next_check = time.monotonic() + TTL
        self.delay = 5

    def observe(self, present):
        if present:
            if not self.present:
                self.present = True
                self.periods += 1
                if self.periods <= 32:
                    print("UNIFIED PEER FOUND", flush=True)
            return

        now = time.monotonic()
        if self.present:
            self.present = self.paired = False
            self.delay = 5
            self.next_check = now
        if self.attempts >= 32 or now < self.next_check:
            return
        self.attempts += 1
        try:
            status = resident._status(*jobs.parse_sample(jobs.sample()))
        except (OSError, ValueError):
            status = "UNAVAILABLE"
        print("UNIFIED EDGE HEALTH", self.attempts, status, flush=True)
        self.next_check = time.monotonic() + self.delay
        self.delay = min(1800, self.delay * 2)

    def committed(self):
        # Discovery alone, a failed handshake or STOP never produces PAIRED.
        # 只有认证操作成功后才记录配对，通告、握手失败和停机均不计入。
        if self.present and not self.paired:
            self.paired = True
            if self.periods <= 32:
                print("UNIFIED PEER PAIRED", flush=True)


class _Result(Enum):
    STOP = auto()
    REBIND = auto()
    COMMITTED = auto()


def _quiet(channel):
    # After COMPARE the peer must wait for RESULT. Pending input, EOF and
    # socket errors all invalidate dispatch. Do not consume a future frame.
    # COMPARE 后对端须等待 RESULT。提前到达的数据、断线和异常均阻止派发。
    readable, _, errors = select.select([channel], [], [channel], 0)
    return not readable and not errors and channel.pending() == 0


def _ready(wire):
    recovery = wire.needs_recovery()
    if recovery is True:
        return False
    if recovery is not False or wire.usable is not True:
        raise PermissionError("invalid indicator state")
    return True


class _Edge:
    """One gate for all connections on this boot. / 本次启动的所有连接共用一个准入状态机。"""

    def __init__(self, device, book, wire):
        self.device, self.book, self.wire = device, book, wire
        self.start = book.completed
        self.link = EdgeLink(completed=self.start, blocked=book.blocked)
        self.trust = resident.Trust("edge")

    @contextmanager
    def accept(self, listener, directory):
        try:
            raw, address = listener.accept()
            with raw:
                if address[0] != resident.IPS["desktop"]:
                    raise PermissionError("invalid source")
                resident._admit(directory, self.trust, "desktop")
                resident._tune(raw)
                # Even when dispatch is blocked, STOP requires fresh pinned TLS.
                # 派发阻断时仍可停机，停机也须重新认证。
                attempt = self.link.discover() if self.link.state is State.OFFLINE else None
                with self.trust.server(raw, "desktop") as channel:
                    if attempt is not None:
                        self.link.authenticate(attempt, channel)
                    yield channel
        finally:
            self.link.disconnect(blocked=self.book.blocked)

    def request(self, channel):
        request = resident.receive(channel, 5)
        if self.trust.allowed("desktop") is not True:
            self.link.revoke()
            raise PermissionError("peer revoked")
        if request == "STOP":
            resident._send(channel, "STOPPED")
            return _Result.STOP

        book, wire = self.book, self.wire
        number = resident._prepare(self.device, book)
        if self.link.state is not State.AUTHENTICATED or request != f"OPEN {number}":
            raise PermissionError("invalid task")
        if not _ready(wire):
            return _Result.REBIND
        resident._send(channel, f"READY {number}")
        command = resident.receive(channel, 55)
        prefix = f"COMPARE {number} "
        if not command.startswith(prefix) or resident._prepare(self.device, book) != number:
            raise PermissionError("invalid task")
        _, desktop = resident._sample(command[len(prefix):])
        if not _quiet(channel):
            raise PermissionError("unexpected peer input")
        if not _ready(wire):
            return _Result.REBIND

        def live():
            resident._authorize(book, self.trust, "desktop")
            return _quiet(channel)

        def operation():
            resident._authorize(book, self.trust, "desktop")
            total, available = jobs.parse_sample(jobs.sample())
            status = resident._status(total, available)
            winner = resident._winner(desktop, available)
            ordinal = number - self.start
            check = self.link.authorize(channel, number, live)
            ack = wire.show(ordinal, status, before_write=check)
            resident._expect(ack, f"ACK {ordinal} {status}")
            if self.link.state is not State.DISPATCHED or not live():
                raise PermissionError("dispatch not confirmed")
            resident._send(channel, f"RESULT {number} {total} {available} {winner} {status}")
            resident._expect(resident.receive(channel, 10), f"ACCEPT {number}")
            return winner

        winner = book.execute(operation)
        self.link.commit(channel, book.completed)
        resident._send(channel, f"COMMITTED {number} {winner}")
        return _Result.COMMITTED


def serve(device, book, wire):
    """Headless Edge event loop. / 无屏 Edge 事件循环。"""
    edge = _Edge(device, book, wire)
    health = _Health()
    with closing(_Directory("edge", health)) as directory, resident.endpoint("edge") as listener:
        print("RESIDENT PEER READY", flush=True)
        while True:
            directory.tick(0)
            if not select.select([listener], [], [], .05)[0]:
                continue
            try:
                with edge.accept(listener, directory) as channel:
                    result = edge.request(channel)
                if result is _Result.STOP:
                    break
                if result is _Result.REBIND:
                    # TLS closed and hook invalidated. Never resume this request.
                    # TLS 已关闭，写前回调已作废。禁止继续本次请求。
                    wire.rebind(edge.link)
                elif result is _Result.COMMITTED:
                    health.committed()
            except (EOFError, OSError, ValueError):
                continue
    print(f"RESIDENT PEER DONE {book.completed - edge.start}", flush=True)
