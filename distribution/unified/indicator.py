"""Require v3 capabilities and live status on the private UART. / 专用串口须通过 v3 能力和状态核验。"""
import os
import select
import time
from threading import Lock

from ..fabric.jobs import _expect, _open_uart, _send
from .link_state import State


MAX_LABELS = 512  # Includes initial and failed negotiations. / 包含首次握手和失败尝试。


class Indicator:
    """One Edge process owns this session. The supplied check revalidates each grant.
    单个 Edge 进程持有会话，调用方为每次显示提供授权复核函数。
    """

    def __init__(self):
        self._lock = Lock()
        self._fd = None
        self._started = False
        self._usable = False
        self._active = False
        self._labels = set()
        self._last = self._base = 0
        self._last_uncertain = None

    @property
    def usable(self):
        return self._usable

    @property
    def last_uncertain(self):
        """Most recent uncertain Edge ordinal. / 最近一次结果未明的 Edge 请求序号。"""
        return self._last_uncertain

    def _close(self):
        self._usable = False
        self._id = None
        if self._fd is not None:
            fd, self._fd = self._fd, None
            os.close(fd)

    def _health(self, token, expected, end):
        _send(self._fd, f"PING {token}\n".encode("ascii"), end)
        _expect(self._fd, f"HEALTH {token} {expected} OK\n".encode("ascii"), end)

    def _handshake(self, *, announce):
        # Retire even partially negotiated labels. Never resume an old session.
        # 握手中断的标签也作废，不续用旧会话。
        try:
            if len(self._labels) >= MAX_LABELS:
                raise ValueError("Micro session limit reached")
            label = os.urandom(16).hex()
            if label in self._labels:
                raise ValueError("Micro session label reused")
            self._labels.add(label)
            # Keep a queued boot greeting on the already verified private port.
            # 复用已核验的专用端口，避免关闭时丢失待收的启动帧。
            if self._fd is None:
                self._fd = _open_uart()
            if announce:
                print("FABRIC UART ready", flush=True)
            end = time.monotonic() + 10
            _expect(self._fd, b"READY MICRO 3\n", end)
            _send(self._fd, f"OPEN {label}\n".encode("ascii"), end)
            _expect(self._fd, f"BOUND {label}\n".encode("ascii"), end)
            _send(self._fd, f"CAPS {label} 3\n".encode("ascii"), end)
            _expect(self._fd, f"CAPS {label} INDICATOR LOW NORMAL HEALTH\n".encode("ascii"), end)
            self._health(f"{label} 00000000", "BLANK", end)
            self._id = label
            self._base = self._last
            self._usable = True
        except BaseException:
            self._close()
            raise

    def __enter__(self):
        with self._lock:
            if self._started:
                raise ValueError("Micro session already used")
            self._started = True
            self._handshake(announce=True)
            self._active = True
            return self

    def disconnect(self):
        """Invalidate a lost port without sending STOP. / 失联时作废端口，不发送 STOP。"""
        if not self._lock.acquire(blocking=False):
            raise ValueError("Micro session busy")
        try:
            if not self._active:
                raise ValueError("Micro owner inactive")
            self._close()
        finally:
            self._lock.release()

    def needs_recovery(self):
        """Idle UART should be silent. Latch unexpected input until rebind.
        空闲串口不应有数据。一旦发现异常，需重新握手才可用。
        """
        if not self._lock.acquire(blocking=False):
            raise ValueError("Micro session busy")
        try:
            if self.usable:
                try:
                    ready, _, error = select.select([self._fd], [], [self._fd], 0)
                except (OSError, ValueError):
                    self._close()
                    return True
                if error:
                    self._close()
                elif ready:
                    self._usable = False
                    self._id = None
            return not self.usable
        finally:
            self._lock.release()

    def rebind(self, link):
        """After retiring the desktop channel, bind a new boot without SHOW.
        桌面连接作废后，仅绑定新启动，不发送显示指令。
        """
        if not self._lock.acquire(blocking=False):
            raise ValueError("Micro session busy")
        try:
            if not self._active or self.usable:
                raise ValueError("expected disconnected Micro")
            if self.last_uncertain is not None or link.state is not State.OFFLINE:
                raise PermissionError("Micro recovery blocked")
            self._handshake(announce=False)
        finally:
            self._lock.release()

    def show(self, seq: int, status: str, *, before_write) -> str:
        if not self._lock.acquire(blocking=False):
            raise ValueError("Micro session busy")
        try:
            if (not self.usable or self.last_uncertain is not None
                    or type(seq) is not int or not 1 <= seq <= 0xffffffff
                    or seq != self._last + 1 or type(status) is not str
                    or status not in ("LOW", "NORMAL") or not callable(before_write)):
                raise ValueError("invalid Micro request")
            denied = authorized = False

            def check():
                nonlocal denied, authorized
                denied = True
                if before_write() is not None:
                    raise PermissionError("Micro access denied")
                denied = False
                authorized = True
                # A boot greeting may arrive during synchronous Core checks.
                # 同步复核 Core 权限期间可能收到启动帧。写入前再次检查串口。
                ready, _, error = select.select([self._fd], [], [self._fd], 0)
                if ready or error:
                    raise ValueError("Micro unavailable")

            # The Edge ordinal survives reconnection. Only the firmware counter restarts.
            # 重连后 Edge 请求序号继续递增，只有固件计数从零开始。
            token = f"{self._id} {seq - self._base:08x}"
            end = time.monotonic() + 4
            try:
                _send(self._fd, f"SHOW {token} {status}\n".encode("ascii"), end, check)
                _expect(self._fd, f"ACK {token} {status}\n".encode("ascii"), end)
                _send(self._fd, f"READ {token}\n".encode("ascii"), end)
                _expect(self._fd, f"STATE {token} {status}\n".encode("ascii"), end)
                self._health(token, status, end)
            except BaseException:
                # Only a consumed hook can precede a write. Preserve the Core block.
                # 仅在写前回调通过后保守记录未决序号。保留 Core 的任务阻断。
                if authorized:
                    self._last = self._last_uncertain = seq
                if not denied:
                    self._close()
                raise
            self._last = seq
            return f"ACK {seq} {status}"
        finally:
            self._lock.release()

    def __exit__(self, kind, value, traceback):
        with self._lock:
            self._active = False
            try:
                if self.usable and kind is None:
                    token = f"{self._id} {self._last - self._base:08x}"
                    end = time.monotonic() + 4
                    _send(self._fd, f"STOP {token}\n".encode("ascii"), end)
                    _expect(self._fd, f"BYE {token}\n".encode("ascii"), end)
            finally:
                self._close()
