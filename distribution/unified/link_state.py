"""Single-owner Edge admission for memory.indicate. No network or I/O.
由 Edge 单事件循环管理指示操作的准入，无网络或设备操作。
"""
from enum import Enum, auto
from weakref import WeakValueDictionary

from ..resident.core import BUDGET


class State(Enum):
    OFFLINE = auto()
    DISCOVERED = auto()
    AUTHENTICATING = auto()
    AUTHENTICATED = auto()
    CHECKING = auto()
    AUTHORIZED = auto()
    DISPATCHED = auto()
    BLOCKED = auto()
    REVOKED = auto()


def _require(ok):
    if not ok:
        raise PermissionError("edge dispatch denied")


class EdgeLink:
    """One instance per restored Edge ledger. Calls run in the listener's event loop.
    每个已恢复的 Edge 账本共用一个实例，所有调用均在监听事件循环中执行。
    """

    def __init__(self, *, completed, blocked):
        _require(type(completed) is int and 0 <= completed <= BUDGET and type(blocked) is bool)
        self._completed = completed
        self._state = State.BLOCKED if blocked or completed == BUDGET else State.OFFLINE
        self._attempt = self._channel = None
        # Reject reused socket objects even if the OS recycles descriptor numbers.
        # 旧套接字对象不可复用，操作系统可以重新分配相同的描述符编号。
        self._seen = WeakValueDictionary()

    @property
    def state(self):
        return self._state

    @property
    def completed(self):
        return self._completed

    def discover(self):
        """Start one handshake for a live candidate. / 为在线候选开启一次握手。"""
        _require(self.state is State.OFFLINE)
        self._attempt = object()
        self._state = State.DISCOVERED
        return self._attempt

    def authenticate(self, attempt, channel):
        """Only the trusted adapter calls this after Trust.server(raw, 'desktop').
        仅允许可信适配器在桌面端通过固定证书握手后调用。
        """
        # Reserve one attempt. A late callback must neither publish nor
        # discard a replacement handshake after a synchronous interruption.
        # 独占本次握手。同步中断后，迟到的回调不能覆盖或清除新握手。
        claimed = self.state is State.DISCOVERED and attempt is self._attempt
        if claimed:
            self._state = State.AUTHENTICATING
        try:
            # Index by object identity without invoking channel hash/equality.
            # 按对象身份索引，不调用连接对象的哈希或相等运算。
            _require(channel is not None and id(channel) not in self._seen)
            self._seen[id(channel)] = channel
            _require(claimed and self._open(channel)
                     and self.state is State.AUTHENTICATING and self._attempt is attempt)
            self._attempt = None
            self._channel = channel
            self._state = State.AUTHENTICATED
        except (AttributeError, TypeError, ValueError, OSError):
            raise PermissionError("edge connection denied") from None
        finally:
            if claimed and self.state is State.AUTHENTICATING and self._attempt is attempt:
                self.disconnect()

    @staticmethod
    def _open(channel):
        fd = channel.fileno()
        return type(fd) is int and fd >= 0

    def _check(self, channel, live_check, target):
        # Reserve the transition before calling out. Invalidation during a
        # check, a false result or any exception leaves the grant unusable.
        # 先占用状态再调用复核，期间断联、拒绝或异常均使授权失效。
        self._state = State.CHECKING
        try:
            _require(callable(live_check) and live_check() is True and self._open(channel)
                     and self.state is State.CHECKING and channel is self._channel)
            self._state = target
        finally:
            if self.state is State.CHECKING:
                self.disconnect()

    def authorize(self, channel, number, live_check):
        """Inside Ledger.execute only. Return a one-use Indicator.before_write hook.
        仅在 Ledger.execute 内调用，返回一次性写前复核函数。
        """
        _require(self.state is State.AUTHENTICATED and channel is self._channel)
        if type(number) is not int or number != self.completed + 1:
            self._state = State.BLOCKED
            self._channel = None
            raise PermissionError("edge sequence mismatch")
        self._check(channel, live_check, State.AUTHORIZED)

        def before_write():
            _require(self.state is State.AUTHORIZED and channel is self._channel)
            self._check(channel, live_check, State.DISPATCHED)

        return before_write

    def commit(self, channel, completed):
        """After durable completion only. / 仅在账本持久提交后调用。"""
        _require(self.state is State.DISPATCHED and channel is self._channel)
        if type(completed) is not int or completed != self.completed + 1:
            self.disconnect()
            raise PermissionError("edge receipt mismatch")
        self._completed = completed
        self._channel = None
        self._state = State.BLOCKED if completed == BUDGET else State.OFFLINE

    def disconnect(self, *, blocked=False):
        """Invalidate the active attempt. A claimed task cannot be retried.
        使当前连接尝试失效，禁止重试已领取的任务。
        """
        if self.state not in (State.BLOCKED, State.REVOKED):
            claimed = self.state in (State.CHECKING, State.AUTHORIZED, State.DISPATCHED)
            self._state = State.BLOCKED if claimed or blocked is not False else State.OFFLINE
        self._attempt = None
        self._channel = None

    def revoke(self):
        """Terminal for this instance. / 本实例撤销后永久拒绝。"""
        self._state = State.REVOKED
        self.disconnect()
