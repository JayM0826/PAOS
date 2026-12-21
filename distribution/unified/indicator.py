"""Require v3 capabilities and live status on the private UART. / 专用串口须通过 v3 能力和状态核验。"""
import os
import time
from threading import Lock

from ..fabric.jobs import _expect, _open_uart, _send


class Indicator:
    """One Edge process owns this session. The supplied check revalidates each grant.
    单个 Edge 进程持有会话，调用方为每次显示提供授权复核函数。
    """

    def __init__(self):
        self._lock = Lock()
        self._fd = None
        self._started = False
        self._usable = False
        self._last = 0

    @property
    def usable(self):
        return self._usable

    def _close(self):
        self._usable = False
        if self._fd is not None:
            fd, self._fd = self._fd, None
            os.close(fd)

    def _health(self, token, expected, end):
        _send(self._fd, f"PING {token}\n".encode("ascii"), end)
        _expect(self._fd, f"HEALTH {token} {expected} OK\n".encode("ascii"), end)

    def __enter__(self):
        with self._lock:
            if self._started:
                raise ValueError("Micro session already used")
            self._started = True
            self._id = os.urandom(16).hex()
            self._fd = _open_uart()
            try:
                print("FABRIC UART ready", flush=True)
                end = time.monotonic() + 10
                _expect(self._fd, b"READY MICRO 3\n", end)
                _send(self._fd, f"OPEN {self._id}\n".encode("ascii"), end)
                _expect(self._fd, f"BOUND {self._id}\n".encode("ascii"), end)
                _send(self._fd, f"CAPS {self._id} 3\n".encode("ascii"), end)
                _expect(self._fd, f"CAPS {self._id} INDICATOR LOW NORMAL HEALTH\n".encode("ascii"), end)
                self._health(f"{self._id} 00000000", "BLANK", end)
                self._usable = True
                return self
            except BaseException:
                self._close()
                raise

    def show(self, seq: int, status: str, *, before_write) -> str:
        if not self._lock.acquire(blocking=False):
            raise ValueError("Micro session busy")
        try:
            if (not self.usable or type(seq) is not int or not 1 <= seq <= 0xffffffff
                    or seq != self._last + 1 or type(status) is not str
                    or status not in ("LOW", "NORMAL") or not callable(before_write)):
                raise ValueError("invalid Micro request")
            denied = False

            def check():
                nonlocal denied
                denied = True
                if before_write() is not None:
                    raise PermissionError("Micro access denied")
                denied = False

            token = f"{self._id} {seq:08x}"
            end = time.monotonic() + 4
            try:
                _send(self._fd, f"SHOW {token} {status}\n".encode("ascii"), end, check)
                _expect(self._fd, f"ACK {token} {status}\n".encode("ascii"), end)
                _send(self._fd, f"READ {token}\n".encode("ascii"), end)
                _expect(self._fd, f"STATE {token} {status}\n".encode("ascii"), end)
                self._health(token, status, end)
            except BaseException:
                # An ambiguous write cannot be retried. A denied grant sent nothing.
                # 结果未明时禁止重试。仅授权复核拒绝时能确定未发送。
                if not denied:
                    self._close()
                raise
            self._last = seq
            return f"ACK {seq} {status}"
        finally:
            self._lock.release()

    def __exit__(self, kind, value, traceback):
        with self._lock:
            try:
                if self.usable and kind is None:
                    token = f"{self._id} {self._last:08x}"
                    end = time.monotonic() + 4
                    _send(self._fd, f"STOP {token}\n".encode("ascii"), end)
                    _expect(self._fd, f"BYE {token}\n".encode("ascii"), end)
            finally:
                self._close()
