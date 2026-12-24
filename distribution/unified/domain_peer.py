"""One private Linux peer per operation. / 每项操作启动独立的 Linux 私有对端。

Only the trusted host selects alpha or beta. The label is never sent to the
worker. Kernel credentials bind a single packet to that child, not to a human
or a durable device identity. Only fixed, trusted worker code is supported.
仅可信宿主选择 alpha 或 beta，不向子进程传递该标识。内核凭据仅将一条消息
绑定到指定子进程，不认证自然人或持久设备身份。仅支持固定的可信工作代码。
"""
import json
import socket
import sys

from . import agent_channel

if __name__ != "__main__":
    import os
    import struct
    import subprocess
    import time

    _CRED = struct.Struct("=iII")

# Bound startup even for two cold interpreters under software emulation.
# 双进程在纯软件仿真下冷启动，仍保留有限时限且不重试。
_TIMEOUT = 15
_LIMIT = 128
_TAG = b"DP1 "


def _require(ok):
    if not ok:
        raise ValueError("invalid domain peer")


def _request(obj):
    _require(type(obj) is dict and 1 <= len(obj) <= 3 and all(type(k) is str for k in obj))
    op = obj.get("op")
    _require(type(op) is str and op in ("task.create", "task.run", "task.show",
                                        "task.receipt", "service.list"))
    if op == "task.run" and "grant" in obj:
        grant = obj["grant"]
        _require(obj.keys() == {"op", "id", "grant"} and type(grant) is int and 1 <= grant <= 32)
        return dict(agent_channel._request(dict(op=op, id=obj["id"])), grant=grant)
    return agent_channel._request(obj)


def _worker():
    with socket.socket(fileno=0) as channel:
        _require(channel.family == socket.AF_UNIX and channel.type == socket.SOCK_SEQPACKET)
        raw = channel.recv(_LIMIT + 1)
        _require(0 < len(raw) <= _LIMIT and channel.recv(1) == b"")
        request = _request(json.loads(raw.decode("ascii")))
        frame = agent_channel._encode(request)
        _require(frame == raw)
        _require(channel.send(_TAG + frame) == len(_TAG) + len(frame))


def _receive(channel, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    channel.settimeout(remaining)
    packet, ancillary, flags, _ = channel.recvmsg(
        _LIMIT + len(_TAG), socket.CMSG_SPACE(_CRED.size), socket.MSG_CMSG_CLOEXEC)
    # Never accept an FD. Close even partially delivered descriptor lists.
    # 不接收文件描述符，即使只收到部分描述符也要关闭。
    for level, kind, payload in ancillary:
        if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
            for fd, in struct.iter_unpack("=i", payload):
                os.close(fd)
    _require(not flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC))
    return packet, ancillary


def _exchange(frame):
    local, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    with local, child:
        local.setsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED, 1)
        with subprocess.Popen(
                [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.domain_peer"],
                cwd=agent_channel._ROOT, env={}, close_fds=True, stdin=child,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
            child.close()
            try:
                deadline = time.monotonic() + _TIMEOUT
                local.settimeout(_TIMEOUT)
                _require(local.send(frame) == len(frame))
                local.shutdown(socket.SHUT_WR)
                # Check the sender before reaping the PID. Require a single packet
                # and clean EOF, then a successful exit before any dispatch.
                # 回收 PID 前核实发送者。仅在一条消息、正常断开及零退出码后分派。
                packet, control = _receive(local, deadline)
                expected = _CRED.pack(proc.pid, os.getuid(), os.getgid())
                _require(control == [(socket.SOL_SOCKET, socket.SCM_CREDENTIALS, expected)])
                _require(packet == _TAG + frame)
                _require(_receive(local, deadline) == (b"", []))
                _require(proc.wait(timeout=max(0, deadline - time.monotonic())) == 0)
                return packet[len(_TAG):]
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


def invoke(actor, request, dispatch):
    """Trusted host entry point. Never derive actor from request fields or retry.
    可信宿主入口。调用方不得从请求字段推断身份，失败不自动重试。
    """
    try:
        _require(type(actor) is str and actor in ("alpha", "beta"))
        frame = agent_channel._encode(_request(request))
    except ValueError:
        return dict(ok=False, error="denied")
    if sys.platform != "linux":
        return dict(ok=False, error="unavailable")
    try:
        raw = _exchange(frame)
        operation = _request(json.loads(raw.decode("ascii")))
    except (TimeoutError, subprocess.TimeoutExpired):
        return dict(ok=False, error="timeout")
    except (OSError, ValueError, subprocess.SubprocessError):
        return dict(ok=False, error="unavailable")
    try:
        reply = dispatch(actor, operation)
        _require(type(reply) is dict)
        return reply
    except Exception:
        return dict(ok=False, error="uncertain")


if __name__ == "__main__":
    try:
        _require(len(sys.argv) == 1)
        _worker()
    except Exception:
        sys.exit(1)
