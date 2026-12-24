"""One trusted classifier process. No user text, credentials or disk descriptors in IPC.
每次启动一个可信分类进程。进程间消息不传用户正文、凭据或磁盘描述符。
"""
import os
import signal
import subprocess
import sys
import threading
import time

from ..inference import provider
from . import app_process

_TIMEOUT = 55
# The only accepted label is implicit. Reuse the statistics pipe's seven-byte
# limit and strict EOF check, with a distinct protocol tag.
# 协议标签唯一指向系统分类，复用统计管道的七字节限长和严格结束检查。
_TAG = b"SYS1"
_START = b"Q1"


def _require(ok):
    if not ok:
        raise ValueError("classification unavailable")


def _worker():
    if os.name == "posix":
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.alarm(_TIMEOUT)
    _require(len(sys.argv) == 1 and sys.stdin.buffer.read(3) == _START)
    from . import credential

    reply = credential.query()
    _require(type(reply) is provider.Reply and reply.label == "system"
             and type(reply.prompt_tokens) is int and 1 <= reply.prompt_tokens <= 4096
             and type(reply.completion_tokens) is int and 1 <= reply.completion_tokens <= 32)
    frame = _TAG + reply.prompt_tokens.to_bytes(2, "big") + bytes([reply.completion_tokens])
    _require(sys.stdout.buffer.write(frame) == len(frame))
    sys.stdout.buffer.flush()


class Process:
    """Serialized desktop API with an independent watchdog. Never restart.
    桌面串行调用，独立监控超时。不得重启已派发的请求。
    """

    def __init__(self):
        self._used = False
        self._child = self._watcher = self._reply = None

    def start(self):
        _require(not self._used)
        self._used = True
        try:
            self._deadline = time.monotonic() + _TIMEOUT
            env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
            child = self._child = subprocess.Popen(
                [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.query_process"],
                cwd=app_process._ROOT, env=env, close_fds=True, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
            _require(child.stdin.write(_START) == len(_START))
            child.stdin.close()
            watcher = threading.Thread(target=self._watch, name="paos-reap")
            watcher.start()
            self._watcher = watcher
            return
        except Exception:
            self.cancel()
        raise ValueError("classification unavailable")

    def _watch(self):
        child = self._child
        try:
            # Wait before reading. Excess output fills only a bounded pipe.
            # 先等退出再读取，异常过量输出最多填满有界管道。
            status = child.wait(timeout=max(0, self._deadline - time.monotonic()))
            _require(status == 0 and time.monotonic() <= self._deadline)
            frame = app_process._read_reply(child.stdout)
            _require(len(frame) == 7 and frame.startswith(_TAG))
            inputs, outputs = int.from_bytes(frame[4:6], "big"), frame[6]
            _require(1 <= inputs <= 4096 and 1 <= outputs <= 32)
            self._reply = provider.Reply("system", inputs, outputs)
        except Exception:
            self._reply = None
        finally:
            self._reap()

    def _reap(self):
        child = self._child
        if child.poll() is None:
            child.kill()
        child.wait()
        child.stdin.close()
        child.stdout.close()

    def poll(self):
        _require(self._watcher is not None)
        if self._watcher.is_alive():
            return None
        self._watcher.join()
        reply = self._reply
        self._watcher = self._reply = None
        _require(reply is not None)
        return reply

    def cancel(self):
        self._used = True
        if self._watcher is not None:
            if self._child.poll() is None:
                self._child.kill()
            self._watcher.join()
        elif self._child is not None:
            self._reap()
        self._watcher = self._reply = self._child = None


if __name__ == "__main__":
    try:
        _worker()
    except Exception:
        sys.exit(1)
