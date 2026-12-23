"""One trusted guest statistics child per request. / 每次请求独立启动一个可信来宾统计子进程。"""
import sys

from . import notes


# Keep launcher-only imports off the emulated worker's cold path.
# 仿真子进程冷启动时跳过仅父进程需要的模块。
if __name__ != "__main__":
    import os
    from pathlib import Path
    import subprocess

    _ROOT = Path(__file__).resolve().parents[2]

_TIMEOUT = 3
_FIELDS = ("characters", "words", "lines", "digits")
_TAG = b"TS1"
_REPLY_SIZE = len(_TAG) + len(_FIELDS)


def _require(ok):
    if not ok:
        raise ValueError("statistics unavailable")


def _worker():
    # No path, name, code or command is accepted over the pipe.
    # 管道仅接收正文，不接收路径、文件名、代码或命令。
    from . import text_service

    raw = sys.stdin.buffer.read(notes.LIMIT + 2)
    _require(raw and raw[0] == len(raw) - 1 <= notes.LIMIT and not sys.stdin.buffer.read(1))
    result = text_service.analyze(raw[1:].decode("ascii"))
    _require(type(result) is dict and result.keys() == set(_FIELDS)
             and all(type(n) is int and 0 <= n <= notes.LIMIT for n in result.values()))
    reply = _TAG + bytes(result[key] for key in _FIELDS)
    _require(sys.stdout.buffer.write(reply) == len(reply))
    sys.stdout.buffer.flush()


def _read_reply(stream):
    # A descendant may still hold the write end after the trusted worker exits.
    # 子进程退出后可能仍有写端未关闭。只接受完整响应及立即可见的 EOF。
    if os.name == "nt":
        # Python 3.11 has no nonblocking Windows pipe support. Peek before
        # reading and require ERROR_BROKEN_PIPE after consuming the reply.
        import ctypes
        import msvcrt

        handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
        peek = ctypes.WinDLL("kernel32", use_last_error=True).PeekNamedPipe
        available = ctypes.c_ulong()
        _require(peek(handle, None, 0, None, ctypes.byref(available), None)
                 and available.value == _REPLY_SIZE)
        reply = stream.read(_REPLY_SIZE)
        _require(not peek(handle, None, 0, None, ctypes.byref(available), None)
                 and ctypes.get_last_error() == 109)
    else:
        os.set_blocking(stream.fileno(), False)
        reply = stream.read(_REPLY_SIZE + 1)
        # Unbuffered read returns None for EAGAIN and b"" for EOF.
        _require(stream.read(1) == b"")
    _require(reply is not None and len(reply) == _REPLY_SIZE)
    return reply


def _exchange(request):
    env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
    with subprocess.Popen(
            [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.app_process"],
            cwd=_ROOT, env=env, close_fds=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, bufsize=0) as child:
        try:
            # One write and one reply, each smaller than the pipe capacity. Wait
            # before reading to bound output even if a faulty child floods the pipe.
            # 单次请求与响应均小于管道容量。先等待退出，再限长读取，避免异常输出耗尽内存。
            _require(child.stdin.write(request) == len(request))
            child.stdin.close()
            _require(child.wait(timeout=_TIMEOUT) == 0)
            return _read_reply(child.stdout)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def analyze(text):
    """Only the selected saved text crosses stdin. / 仅通过标准输入传递选中已保存的正文。"""
    notes._validate_text(text)
    try:
        reply = _exchange(bytes([len(text)]) + text.encode("ascii"))
        _require(len(reply) == _REPLY_SIZE and reply.startswith(_TAG))
        length, words, lines, digits = reply[len(_TAG):]
        _require(length == len(text) and lines == int(bool(text))
                 and words <= (length + 1) // 2
                 and (digits == 0 or (words > 0 and digits + words - 1 <= length)))
        return dict(zip(_FIELDS, reply[len(_TAG):]))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        raise ValueError("statistics unavailable") from None


if __name__ == "__main__":
    try:
        _require(len(sys.argv) == 1)
        _worker()
    except Exception:
        sys.exit(1)
