"""Resident transport with committed readings and Edge health. / 已提交的双端采样与 Edge 本地健康检查。"""
import time

from ..fabric import jobs
from ..fabric.discovery import Discovery, TTL
from ..resident import network as resident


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


def serve(device, book, wire):
    """Headless Edge event loop. / 无屏 Edge 事件循环。"""
    health = _Health()
    resident.serve(device, book, wire, discovery=lambda role: _Directory(role, health),
                   on_commit=health.committed)
