"""One bounded in-memory invocation across three enrolled guests.
三台登记来宾共用的单次内存任务。每一步只接受指定来源和动作。
"""
import socket
import time
from contextlib import closing

if __package__:
    from .discovery import Discovery, IPS
    from .trust import Trust
else:
    from discovery import Discovery, IPS
    from trust import Trust

PORT = 47749
MAX_FRAME = 96
# Independent of the lifetime of a socket, announcement or panel.
# 每次启动只有一份额度，更换连接、发现记录或面板都不能刷新。
STEPS = {
    "desktop": (("server", "probe"), ("edge", "sample"),
                ("server", "classify"), ("edge", "display")),
    "server": (("desktop", "probe"), ("desktop", "classify")),
    "edge": (("desktop", "sample"), ("desktop", "display")),
}


def log(text):
    print("FABRIC " + text, flush=True)


def frame(text):
    data = text.encode("ascii")
    if not 1 <= len(data) <= MAX_FRAME or not all(32 <= ch <= 126 for ch in data):
        raise ValueError("invalid message")
    return bytes([len(data)]) + data


def receive(sock, timeout=12):
    """One fixed-size prefix and one bounded body. No sliding timeout."""
    deadline = time.monotonic() + timeout
    data = bytearray()
    length = 1
    while len(data) < length:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("frame expired")
        sock.settimeout(remaining)
        part = sock.recv(length - len(data))
        if not part:
            raise EOFError("incomplete frame")
        data.extend(part)
        if length == 1:
            if not 1 <= data[0] <= MAX_FRAME:
                raise ValueError("frame length")
            length += data[0]
    text = data[1:].decode("ascii")
    if frame(text) != data:
        raise ValueError("invalid frame")
    return text


class Budget:
    def __init__(self, role):
        self.remaining = STEPS[role]
        self.pending = None

    def start(self, peer, action):
        if self.pending or not self.remaining or self.remaining[0] != (peer, action):
            raise PermissionError("operation not authorized")
        self.pending, *tail = self.remaining
        self.remaining = tuple(tail)

    def confirm(self):
        if not self.pending:
            raise ValueError("no invocation")
        self.pending = None

    def complete(self):
        return not self.remaining and not self.pending


def endpoint(role):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"eth0\0")
        sock.bind((IPS[role], 0 if role == "desktop" else PORT))
        if role != "desktop":
            sock.listen(2)
            sock.setblocking(False)
        return sock
    except BaseException:
        sock.close()
        raise


class Service:
    """Single-threaded guest loop. No RPC mapped to arbitrary input."""
    def __init__(self, role):
        self.role = role
        self.trust = Trust(role)
        self.budget = Budget(role)
        self.listener = None if role == "desktop" else endpoint(role)
        try:
            self.directory = Discovery(role)
        except BaseException:
            if self.listener:
                self.listener.close()
            raise
        self.deadline = time.monotonic() + 120

    def close(self):
        self.directory.close()
        if self.listener:
            self.listener.close()

    def tick(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("session expired")
        self.directory.tick()
        return self.directory.peers()

    def check(self, peer):
        if (not self.trust.allowed(peer) or peer not in self.directory.peers()
                or time.monotonic() >= self.deadline):
            raise PermissionError("no live grant")

    def revoke(self, peer):
        self.trust.revoke(peer)
        try:
            self.check(peer)
        except PermissionError:
            if not self.trust.allowed(peer):
                log("DENIED " + peer)
                return
        raise RuntimeError("revocation failed")

    def call(self, peer, action, request, validate, *, authorized=None):
        data = frame(request)
        self.check(peer)
        with closing(endpoint(self.role)) as raw:
            raw.settimeout(5)
            raw.connect((IPS[peer], PORT))
            with self.trust.client(raw, peer) as channel:
                # Recheck the task after TLS, before spending the peer step.
                # 握手后、消耗对端调用次数之前再次确认任务仍获准。
                if authorized is not None and authorized() is not True:
                    raise PermissionError("expired task")
                self.check(peer)
                self.budget.start(peer, action)
                if action in ("sample", "classify"):
                    log("AUTH " + peer)
                channel.sendall(data)
                answer = receive(channel)
                validate(answer)
                channel.sendall(frame("RECEIVED 1"))
                self.budget.confirm()
                return answer

    def serve(self, action, handle):
        while True:
            if "desktop" not in self.tick():
                continue
            try:
                raw, address = self.listener.accept()
            except BlockingIOError:
                continue
            with raw:
                if address[0] != IPS["desktop"]:
                    continue
                raw.settimeout(5)
                with self.trust.server(raw, "desktop") as channel:
                    request = receive(channel, 5)
                    self.check("desktop")
                    self.budget.start("desktop", action)
                    if action in ("sample", "classify"):
                        log("AUTH desktop")
                    answer = handle(request)
                    channel.settimeout(5)
                    channel.sendall(frame(answer))
                    if receive(channel, 5) != "RECEIVED 1":
                        raise ValueError("missing application receipt")
                    self.budget.confirm()
                    return
