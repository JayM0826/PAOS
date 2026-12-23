"""One trusted guest statistics child per request. / 每次请求独立启动一个可信来宾统计子进程。"""
import os
from pathlib import Path
import subprocess
import sys

from . import notes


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


def _exchange(request):
    env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
    with subprocess.Popen(
            [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.app_process"],
            cwd=_ROOT, env=env, close_fds=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, bufsize=0) as child:
        try:
            # One write and one reply, each smaller than the pipe capacity. Wait
            # before reading to bound output even if a faulty child floods the pipe.
            # 单次请求与响应均小于管道容量。先等待退出，再限长读取，避免异常输出耗尽内存。
            _require(child.stdin.write(request) == len(request))
            child.stdin.close()
            _require(child.wait(timeout=_TIMEOUT) == 0)
            reply = child.stdout.read(_REPLY_SIZE + 1)
            _require(len(reply) == _REPLY_SIZE and not child.stdout.read(1))
            return reply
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
