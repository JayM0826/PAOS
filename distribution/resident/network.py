"""Resident guest transport over a private LAN. / 隔离局域网内的常驻来宾通信。"""
from contextlib import contextmanager
import select
import socket
import time

from ..fabric import jobs
from ..fabric.discovery import Discovery, IPS
from ..fabric.service import endpoint, frame, PORT, receive
from ..fabric.trust import Trust


def _send(channel, text):
    channel.settimeout(5)
    channel.sendall(frame(text))


def _expect(text, expected):
    if type(text) is not str or text != expected:
        raise ValueError("invalid resident reply")


def _winner(desktop, edge):
    return "equal" if desktop == edge else "desktop" if desktop > edge else "edge"


def _status(total, available):
    return "LOW" if 5 * available < total else "NORMAL"


def _sample(data):
    return jobs.parse_sample("SAMPLE 1 " + data)


def _prepare(identity, ledger):
    if identity.allowed is not True or ledger.blocked or ledger.remaining <= 0:
        raise PermissionError("resident access denied")
    return ledger.completed + 1


def _authorize(ledger, trust, role):
    if not trust.allowed(role) or ledger.authorized() is not True:
        raise PermissionError("resident operation denied")


def _admit(directory, trust, role):
    directory.tick(0)
    if role not in directory.peers() or not trust.allowed(role):
        raise PermissionError("peer not live")


def _tune(raw):
    raw.settimeout(5)
    if raw.family == socket.AF_INET:
        raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)


class Desktop:
    """One guest event loop. Every request opens a new pinned channel.
    单个来宾事件循环，每次请求均重新核验对端并建连。
    """

    def __init__(self, identity, ledger, *, discovery=None):
        self.identity = identity
        self.ledger = ledger
        self.trust = Trust("desktop")
        self.directory = (discovery or Discovery)("desktop")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.directory.close()

    def tick(self, timeout=0):
        self.directory.tick(timeout)
        return "edge" in self.directory.peers()

    @contextmanager
    def _connect(self, wait):
        deadline = time.monotonic() + wait
        while not self.tick(0):
            if time.monotonic() >= deadline:
                raise ConnectionError("edge not discovered")
            self.tick(.1)
        _admit(self.directory, self.trust, "edge")
        with endpoint("desktop") as raw:
            _tune(raw)
            raw.connect((IPS["edge"], PORT))
            with self.trust.client(raw, "edge") as channel:
                yield channel

    def run(self, decide):
        winner, _ = self._exchange(decide)
        return winner

    def _exchange(self, decide):
        """Release the original samples only after both commits. / 双端提交后才交出原始采样。"""
        n = _prepare(self.identity, self.ledger)
        readings = None
        with self._connect(5) as channel:
            # No task claim on a missing peer, grant or mismatched ledger.
            # 对端未上线、未授权或账本序号不符时，不领取任务。
            _send(channel, f"OPEN {n}")
            if receive(channel, 5) != f"READY {n}" or _prepare(self.identity, self.ledger) != n:
                raise PermissionError("peer not ready")

            def operation():
                nonlocal readings
                _authorize(self.ledger, self.trust, "edge")
                _expect(decide(), "compare")
                _authorize(self.ledger, self.trust, "edge")
                total, available = jobs.parse_sample(jobs.sample())
                _authorize(self.ledger, self.trust, "edge")
                _send(channel, f"COMPARE {n} {total} {available}")
                reply = receive(channel, 20)
                parts = reply.split(" ")
                if len(parts) != 6:
                    raise ValueError("invalid edge response")
                size, free = _sample(" ".join(parts[2:4]))
                winner = _winner(available, free)
                _expect(reply, f"RESULT {n} {size} {free} {winner} {_status(size, free)}")
                _authorize(self.ledger, self.trust, "edge")
                _send(channel, f"ACCEPT {n}")
                _expect(receive(channel, 10), f"COMMITTED {n} {winner}")
                readings = (total, available), (size, free)
                return winner

            winner = self.ledger.execute(operation)
        return winner, readings

    def shutdown(self):
        # Pinned lab lifecycle only. Allowed even after revoking the memory grant.
        # 仅限已固定身份的实验生命周期控制，撤销内存操作后仍可关闭。
        with self._connect(15) as channel:
            _send(channel, "STOP")
            _expect(receive(channel, 5), "STOPPED")


def _request(channel, identity, ledger, indicator, wire, trust):
    """Return False to stop or True after a committed task. / 停机返回假，提交后返回真。"""
    request = receive(channel, 5)
    if request == "STOP":
        _send(channel, "STOPPED")
        return False

    n = _prepare(identity, ledger)
    if request != f"OPEN {n}" or not indicator.usable:
        raise PermissionError("invalid task or indicator unavailable")
    _send(channel, f"READY {n}")
    # The worker may outlive a discovery notice. The authenticated session
    # and local action grant remain mandatory. / 通告过期不代替会话与授权核验。
    command = receive(channel, 55)
    prefix = f"COMPARE {n} "
    if not command.startswith(prefix) or _prepare(identity, ledger) != n:
        raise PermissionError("invalid task")
    _, desktop = _sample(command[len(prefix):])

    def operation():
        _authorize(ledger, trust, "desktop")
        total, available = jobs.parse_sample(jobs.sample())
        status = _status(total, available)
        winner = _winner(desktop, available)
        _authorize(ledger, trust, "desktop")
        ack = indicator.show(wire, status, before_write=lambda: _authorize(ledger, trust, "desktop"))
        _expect(ack, f"ACK {wire} {status}")
        _authorize(ledger, trust, "desktop")
        _send(channel, f"RESULT {n} {total} {available} {winner} {status}")
        _expect(receive(channel, 10), f"ACCEPT {n}")
        return winner

    winner = ledger.execute(operation)
    _send(channel, f"COMMITTED {n} {winner}")
    return True


def serve(identity, ledger, indicator, *, discovery=None, on_commit=None):
    """Own the Edge listener until an authenticated STOP. / Edge 常驻到收到认证停机指令。"""
    trust = Trust("edge")
    directory = (discovery or Discovery)("edge")
    start = ledger.completed
    try:
        with endpoint("edge") as listener:
            print("RESIDENT PEER READY", flush=True)
            while True:
                directory.tick(0)
                if not select.select([listener], [], [], .05)[0]:
                    continue
                try:
                    raw, address = listener.accept()
                    with raw:
                        if address[0] != IPS["desktop"]:
                            continue
                        _admit(directory, trust, "desktop")
                        _tune(raw)
                        with trust.server(raw, "desktop") as channel:
                            if not _request(channel, identity, ledger, indicator,
                                            ledger.completed - start + 1, trust):
                                break
                            if on_commit is not None:
                                on_commit()
                except (EOFError, OSError, ValueError):
                    # Drop the channel. Only a fresh OPEN may request work and the
                    # ledger retains uncertain operations. / 断开会话，不重发未决操作。
                    continue
    finally:
        directory.close()
    print(f"RESIDENT PEER DONE {ledger.completed - start}", flush=True)
