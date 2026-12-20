"""Guest-only discovery of untrusted candidates. / 仅在来宾中发现待核验的候选。"""
import errno
import select
import socket
import time
from types import MappingProxyType

IPS = MappingProxyType({"desktop": "10.77.0.11", "server": "10.77.0.12", "edge": "10.77.0.13"})
SERVICES = MappingProxyType({"desktop": "control", "server": "classify", "edge": "sample+display"})
PORT = 47748
_DEST = ("10.77.0.255", PORT)
_INTERVAL = 0.5
TTL = 4.0
_BURST = 16
_HEADERS = {role: f"PAOS/1 {role} {name} ".encode("ascii") for role, name in SERVICES.items()}
_MAX_SIZE = max(map(len, _HEADERS.values())) + 4
_SOURCES = {(ip, PORT): role for role, ip in IPS.items()}
_TRANSIENT = {errno.EAGAIN, errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENOBUFS}


def _open(address: tuple[str, int]) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"eth0\0")
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 16384)
        sock.setblocking(False)
        sock.bind(address)
        return sock
    except BaseException:
        sock.close()
        raise


class Discovery:
    """One role per guest, one run. / 每台来宾在本次实验中承担一种职责。"""

    def __init__(self, role: str):
        if type(role) is not str or role not in IPS:
            raise ValueError("unknown role")
        self._role = role
        self._seq = 0
        self._next = 0.0
        self._seen: dict[str, tuple[int, float]] = {}
        self._tx = _open((IPS[role], PORT))
        try:
            self._tx.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self._rx = _open(_DEST)
        except BaseException:
            self._tx.close()
            raise

    def _observe(self, data: bytes, source: tuple[str, int]) -> None:
        peer = _SOURCES.get(source)
        if peer is None or peer == self._role or data[:-4] != _HEADERS[peer]:
            return
        seq = int.from_bytes(data[-4:], "big")
        # Retain high-water marks past expiry. This filters duplicates, not forgeries.
        # 过期后仍保留最高序号。仅去重，无法证明报文真实。
        if seq > self._seen.get(peer, (0, 0.0))[0]:
            self._seen[peer] = (seq, time.monotonic() + TTL)

    def tick(self, timeout: float = 0.1) -> None:
        if type(timeout) not in (int, float) or not 0 <= timeout <= 1:
            raise ValueError("invalid discovery timeout")
        now = time.monotonic()
        if now >= self._next:
            self._seq += 1
            frame = _HEADERS[self._role] + self._seq.to_bytes(4, "big")
            self._next = now + _INTERVAL
            try:
                self._tx.sendto(frame, _DEST)
            except OSError as exc:
                if exc.errno not in _TRANSIENT:
                    raise

        if select.select([self._rx], [], [], min(timeout, self._next - now))[0]:
            for _ in range(_BURST):
                try:
                    # Extra byte rejects any oversized datagram with a valid prefix.
                    # 多读一个字节，防止超长报文前缀恰好合法。
                    data, source = self._rx.recvfrom(_MAX_SIZE + 1)
                except BlockingIOError:
                    break
                self._observe(data, source)

    def peers(self) -> set[str]:
        """Snapshot for discovery only. / 快照仅用于发现。"""
        now = time.monotonic()
        return {peer for peer, (_, end) in self._seen.items() if now < end}

    def close(self) -> None:
        self._seen.clear()
        self._rx.close()
        self._tx.close()
