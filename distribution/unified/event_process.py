"""Private, single-use classifier channel. No paths, credentials or text in messages.
一次性私有分类通道。消息不含路径、凭据或用户正文。
"""
import os
import select
import signal
import socket
import struct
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


def _classify(native_fd=None):
    from . import credential

    reply = (credential.query(isolated=True) if native_fd is None else
             credential.query(isolated=True, native_fd=native_fd))
    _require(type(reply) is provider.Reply and reply.label == "system"
             and type(reply.prompt_tokens) is int and 1 <= reply.prompt_tokens <= 4096
             and type(reply.completion_tokens) is int and 1 <= reply.completion_tokens <= 32)
    return _TAG + reply.prompt_tokens.to_bytes(2, "big") + bytes([reply.completion_tokens])


def _serve(channel, native_fd=None):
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
            os.write(write_fd, _classify() if native_fd is None else _classify(native_fd))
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


def _receive(service):
    # Exactly one anonymous seqpacket endpoint per explicit start. There are
    # no reusable request identifiers and no command strings on this channel.
    # 每次显式启动传递一个匿名消息端点，不接受可复用请求编号或命令字符串。
    select.select([service], [], [])
    width = struct.calcsize("i")
    msg, controls, flags, _ = service.recvmsg(3, socket.CMSG_SPACE(width), socket.MSG_CMSG_CLOEXEC)
    fds = []
    try:
        for level, kind, data in controls:
            if (level, kind) == (socket.SOL_SOCKET, socket.SCM_RIGHTS):
                fds.extend(item[0] for item in struct.iter_unpack("i", data))
        if not msg and not controls:
            return None
        _require(msg == _START and len(controls) == len(fds) == 1
                 and not flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC))
        return _channel(fds.pop())
    finally:
        for fd in fds:
            os.close(fd)


def _watch(service, pid):
    # Keep cancellation and supervisor shutdown bounded even before the
    # worker reads its first packet. Reap before serving any new request.
    # 在工作进程收取首包前也限制等待时间，回收后才处理后续任务。
    deadline = time.monotonic() + _TIMEOUT + 1
    watch = select.poll()
    watch.register(service, select.POLLRDHUP | select.POLLERR | select.POLLHUP)
    while os.waitpid(pid, os.WNOHANG)[0] == 0:
        if time.monotonic() >= deadline or watch.poll(50):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            return


def _worker(channel, native_fd):
    try:
        os.dup2(channel.fileno(), 0)
        os.dup2(channel.fileno(), 1)
        channel.close()
        _admit()
        with _channel(0) as request:
            _serve(request, native_fd)
    except BaseException:
        os._exit(1)
    os._exit(0)


def _supervise(service, native_fd=None):
    # Fork only from this single-threaded unprivileged supervisor. Each child
    # gets a private endpoint and cannot receive the next request.
    # 仅由单线程非特权监管进程派生子进程。独立端点不接收下一次请求。
    while True:
        channel = _receive(service)
        if channel is None:
            return
        with channel:
            try:
                pid = os.fork()
            except OSError:
                if native_fd is not None:
                    return
                continue
            if pid == 0:
                service.close()
                _worker(channel, native_fd)
        if native_fd is not None:
            os.close(native_fd)
        _watch(service, pid)
        if native_fd is not None:
            # Never reuse a private credential pipe or fall back to a relay.
            # 专用凭据管道仅使用一次，耗尽后绝不回退到中继。
            return


def _descriptor(value):
    _require(value.isascii() and value.isdecimal() and len(value) <= 9
             and int(value) >= 3 and str(int(value)) == value)
    return int(value)


class Process:
    """Only an explicit start creates a fresh response channel.
    每次显式启动才创建新的应答通道。
    """

    def __init__(self):
        supervised = os.environ.pop("PAOS_EVENT_SUPERVISED", None)
        _require(supervised in (None, "1"))
        channel = _channel(_descriptor(os.environ.pop("PAOS_EVENT_FD", "")))
        self._service = channel if supervised else None
        self._socket = None if supervised else channel
        self._deadline = None
        self._frame = None

    def start(self):
        _require(self._deadline is None)
        try:
            if self._service is None:
                _require(self._socket is not None and self._socket.fileno() >= 0)
                _require(not select.select([self._socket], [], [], 0)[0])
                _require(self._socket.send(_START) == len(_START))
            else:
                _require(not select.select([self._service], [], [], 0)[0])
                self._socket, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
                with child:
                    self._socket.setblocking(False)
                    _require(self._socket.send(_START) == len(_START))
                    rights = [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("i", child.fileno()))]
                    _require(self._service.sendmsg([_START], rights) == len(_START))
            self._deadline = time.monotonic() + _TIMEOUT
        except (OSError, ValueError):
            self.cancel()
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
            self.cancel()
            raise ValueError("invalid classifier event") from None
        self.cancel()
        return provider.Reply("system", inputs, outputs)

    def cancel(self):
        if self._socket is not None:
            self._socket.close()
        self._socket = self._deadline = self._frame = None

    def close(self):
        self.cancel()
        if self._service is not None:
            self._service.close()
            self._service = None


if __name__ == "__main__":
    # Always terminate the whole worker, including a blocked credential thread.
    # 即使凭据线程阻塞也终止整个工作进程。
    try:
        _admit()
        native = os.environ.pop("PAOS_NATIVE_FD", None)
        with _channel(0) as channel:
            _supervise(channel, _descriptor(native) if native is not None else None)
    except BaseException:
        os._exit(1)
    os._exit(0)
