"""Private, single-use classifier channel. No paths, credentials or text in messages.
一次性私有分类通道。消息不含路径、凭据或用户正文。
"""
import os
import select
import signal
import socket
import sys
import threading
import time

from ..inference import provider


_TIMEOUT = 55
_START = b"Q1"
_TAG = b"SYS1"


def _require(ok):
    if not ok:
        raise ValueError("classifier channel unavailable")


def _channel(fd):
    channel = socket.socket(fileno=fd)
    try:
        _require(channel.family == socket.AF_UNIX and channel.type == socket.SOCK_SEQPACKET
                 and not channel.getsockname() and not channel.getpeername())
        channel.set_inheritable(False)
        channel.setblocking(False)
        return channel
    except Exception:
        channel.close()
        raise


def _admit():
    _require(sys.platform == "linux" and os.getresuid() == os.getresgid() == (1102,) * 3
             and not os.getgroups() and os.path.samestat(os.fstat(0), os.fstat(1)))
    # Check the actual access policy, including the Core session parent.
    # 在请求前核对实际权限，包括核心会话的父目录。
    for path in ("/dev/vda", "/dev/fb0", "/state", "/dev/shm"):
        _require(os.access(path, os.F_OK) and not os.access(path, os.R_OK)
                 and not os.access(path, os.W_OK))
    _require(not os.access("/state", os.X_OK) and not os.access("/dev/shm", os.X_OK))


def _classify():
    from . import credential

    reply = credential.query(isolated=True)
    _require(type(reply) is provider.Reply and reply.label == "system"
             and type(reply.prompt_tokens) is int and 1 <= reply.prompt_tokens <= 4096
             and type(reply.completion_tokens) is int and 1 <= reply.completion_tokens <= 32)
    return _TAG + reply.prompt_tokens.to_bytes(2, "big") + bytes([reply.completion_tokens])


def _serve(channel):
    select.select([channel], [], [])
    start = channel.recv(3)
    if not start:
        return  # Unused session. / 本次会话未派发。
    _require(start == _START and not select.select([channel], [], [], 0)[0])
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(_TIMEOUT)
    read_fd, write_fd = os.pipe()

    def classify():
        try:
            os.write(write_fd, _classify())
        except BaseException:
            pass
        finally:
            os.close(write_fd)

    threading.Thread(target=classify, daemon=True).start()
    # EOF, cancellation or extra input takes precedence over a simultaneous result.
    # 断开、取消或额外输入优先于同时到达的结果。
    ready = select.select([channel, read_fd], [], [], _TIMEOUT)[0]
    _require(channel not in ready and read_fd in ready)
    frame = os.read(read_fd, 8)
    _require(len(frame) == 7 and channel.send(frame) == 7)
    channel.shutdown(socket.SHUT_WR)


class Process:
    """The desktop owns the fd until completion or cancellation.
    桌面持有通道，直到完成或取消。
    """

    def __init__(self):
        value = os.environ.pop("PAOS_EVENT_FD", "")
        _require(value.isascii() and value.isdecimal() and len(value) <= 9
                 and int(value) >= 3 and str(int(value)) == value)
        self._socket = _channel(int(value))
        self._deadline = None
        self._frame = None

    def start(self):
        _require(self._deadline is None and self._socket.fileno() >= 0)
        self._deadline = time.monotonic() + _TIMEOUT
        try:
            _require(not select.select([self._socket], [], [], 0)[0])
            _require(self._socket.send(_START) == len(_START))
        except (OSError, ValueError):
            self.close()
            raise ValueError("classifier did not start") from None

    def fileno(self):
        return -1 if self._deadline is None else self._socket.fileno()

    def poll(self):
        _require(self.fileno() >= 0)
        try:
            _require(time.monotonic() <= self._deadline)
            if self._frame is None:
                packet = self._socket.recv(8)
                _require(len(packet) == 7 and packet.startswith(_TAG))
                self._frame = packet
            _require(self._socket.recv(1) == b"")
            inputs = int.from_bytes(self._frame[4:6], "big")
            outputs = self._frame[6]
            _require(1 <= inputs <= 4096 and 1 <= outputs <= 32)
        except BlockingIOError:
            return None
        except (OSError, ValueError):
            self.close()
            raise ValueError("invalid classifier event") from None
        self.close()
        return provider.Reply("system", inputs, outputs)

    def close(self):
        self._socket.close()
        self._frame = None

    cancel = close


if __name__ == "__main__":
    # Always terminate the whole worker, including a blocked credential thread.
    # 即使凭据线程阻塞也终止整个工作进程。
    try:
        _admit()
        with _channel(0) as channel:
            _serve(channel)
    except BaseException:
        os._exit(1)
    os._exit(0)
