"""Local, one-shot Agent request pipe. / 本地单次 Agent 请求管道。

The trusted child translates one structured intent into a bounded request. It
gets no Core handle or result. Only the parent binds the Agent's authority.
This is process separation for fixed code, not a sandbox for arbitrary code.
可信子进程仅将结构化意图转换为受限请求，不接收 Core 句柄或执行结果。
仅父进程绑定 Agent 权限。固定代码进程隔离不支持运行任意第三方代码。
"""
import json
import sys

if __name__ != "__main__":
    import os
    from pathlib import Path
    import subprocess

    _ROOT = Path(__file__).resolve().parents[2]

_TIMEOUT = 5
_LIMIT = 128
_READ = ("system.status", "service.list", "file.list", "task.list")
_BY_ID = ("task.run", "task.show", "task.receipt")


def _require(ok):
    if not ok:
        raise ValueError("invalid agent message")


def _request(obj):
    _require(type(obj) is dict and 1 <= len(obj) <= 3 and all(type(k) is str for k in obj))
    op = obj.get("op")
    _require(type(op) is str)
    if op in _READ:
        _require(obj.keys() == {"op"})
        return dict(op=op)
    if op in _BY_ID:
        number = obj.get("id")
        _require(obj.keys() == {"op", "id"} and type(number) is int and 1 <= number <= 128)
        return dict(op=op, id=number)
    cap = obj.get("cap")
    _require(op == "task.create" and type(cap) is str)
    if cap == "memory.read":
        _require(obj.keys() == {"op", "cap"})
        return dict(op=op, cap=cap)
    name = obj.get("name")
    _require(cap in ("file.inspect", "file.protect") and obj.keys() == {"op", "cap", "name"}
             and type(name) is str and 1 <= len(name) <= 12 and name.isascii()
             and name[0].isalpha() and name.isalnum() and name.lower() == name)
    return dict(op=op, cap=cap, name=name)


def _encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")


def _worker():
    raw = sys.stdin.buffer.read(_LIMIT + 1)
    _require(0 < len(raw) <= _LIMIT)
    request = _request(json.loads(raw.decode("ascii")))
    # Canonical form excludes duplicate fields, extra frames and trailing data.
    # 规范编码排除重复字段、多帧和尾随数据。
    frame = _encode(request)
    _require(raw == frame)
    packet = b"AG1 " + frame
    _require(sys.stdout.buffer.write(packet) == len(packet))
    sys.stdout.buffer.flush()


def _read_packet(stream):
    # Never block on a surviving writer after the child has exited.
    # 子进程退出后，残留写端不应阻塞父进程。
    if os.name == "nt":
        import ctypes
        import msvcrt

        handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
        peek = ctypes.WinDLL("kernel32", use_last_error=True).PeekNamedPipe
        size = ctypes.c_ulong()
        _require(peek(handle, None, 0, None, ctypes.byref(size), None)
                 and 0 < size.value <= _LIMIT + 4)
        packet = stream.read(size.value)
        _require(not peek(handle, None, 0, None, ctypes.byref(size), None)
                 and ctypes.get_last_error() == 109)
    else:
        os.set_blocking(stream.fileno(), False)
        packet = stream.read(_LIMIT + 5)
        _require(packet and stream.read(1) == b"")
    return packet


def _exchange(frame):
    env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
    with subprocess.Popen(
            [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.agent_channel"],
            cwd=_ROOT, env=env, close_fds=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, bufsize=0) as child:
        try:
            # Both frames fit in a pipe. A flooded pipe leads to timeout, not unbounded reads.
            # 两帧均小于管道容量，异常输出过多将超时，不进行无限读取。
            _require(child.stdin.write(frame) == len(frame))
            child.stdin.close()
            _require(child.wait(timeout=_TIMEOUT) == 0)
            return _read_packet(child.stdout)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def run_agent(dispatch_agent, request):
    """Submit once via the parent-supplied Agent dispatcher. No self-grants or retries.
    仅向父进程指定的 Agent 分派器提交一次，不允许自授权或重试。
    """
    try:
        frame = _encode(_request(request))
    except ValueError:
        return dict(ok=False, error="denied")
    try:
        packet = _exchange(frame)
        _require(packet == b"AG1 " + frame)
        operation = _request(json.loads(packet[4:].decode("ascii")))
    except subprocess.TimeoutExpired:
        return dict(ok=False, error="timeout")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return dict(ok=False, error="unavailable")
    try:
        reply = dispatch_agent(operation)
        _require(type(reply) is dict)
        if reply.get("ok") is True:
            _require(reply.keys() == {"ok", "data"})
            data = reply["data"]
            for task in data if type(data) is list else [data]:
                if (type(task) is dict and task.get("cap") == "file.protect"
                        and task.get("status") == "done"):
                    _require(type(task.get("result")) is int and task["result"] == 1)
        else:
            _require(reply.get("ok") is False and reply.keys() == {"ok", "error"}
                     and type(reply["error"]) is str)
        return json.loads(json.dumps(reply, allow_nan=False))
    except Exception:
        # A lost receipt does not imply the operation failed. Never replay.
        # 回执丢失不代表操作失败，禁止自动重放。
        return dict(ok=False, error="uncertain")


if __name__ == "__main__":
    try:
        _require(len(sys.argv) == 1)
        _worker()
    except Exception:
        sys.exit(1)
