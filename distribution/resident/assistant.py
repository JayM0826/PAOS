"""Supervised one-intent guest worker. / 受监管的来宾单意图工作进程。"""
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import tempfile
import time

from ..assistant import intelligence
from ..inference import ratings, runtime
from ..inference.budget import Ledger
from ..inference.fixture import Fixture
from ..inference.schedule import Policy


# Reuse the image declaration, but keep a single account and rating across tasks.
# 复用镜像的操作声明，多个任务共享一个账户和同一进程的评级。
_COMPARE = next(op for op in intelligence._OPERATIONS if op.code == "compare")
_CAP = 10_000
_CHARGE = intelligence._CHARGE
_SAMPLES = 6
_ROOT = Path(__file__).resolve().parents[2]


def _require(ok):
    if not ok:
        raise ValueError("resident inference denied")


class _Classifier:
    def __init__(self, book, generation, lab):
        op = _COMPARE
        _require(op.query == "compare device memory" and op.mode == "required"
                 and op.standard == ratings.STANDARD and len(ratings.CASES) == _SAMPLES
                 and re.fullmatch(r"https://127\.0\.0\.1:[1-9][0-9]{0,4}/v1/chat/completions",
                                  lab.endpoint) and lab.calls == 0)
        self.book, self.lab = book, lab
        self.initial = book.remaining()
        self.prefix = f"resident.{generation}"
        self.target = runtime.Target(lab.endpoint, "sample", "assistant-v1", 1000, 2000)
        _require(self.target.ceiling == op.ceiling)
        self.report = runtime.evaluate(self.target, lambda: self._policy(True), book,
                                       self._key, self.prefix + ".eval", context=lab.context)
        scores = ratings.verify(self.report, self.target.config, self.target.revision, int(time.time()))
        _require(scores == dict(op.minimum) and lab.calls == _SAMPLES
                 and book.remaining() == self.initial - _SAMPLES * _CHARGE
                 and all(book.state(f"{self.prefix}.eval.{n}") == "SETTLED"
                         for n in range(1, _SAMPLES + 1)))

    def _policy(self, evaluate=False):
        return Policy(execute=True, spend=True, transfers=(self.target.config,),
                      local_opt_in=False, minimum=dict(_COMPARE.minimum), cap=_COMPARE.ceiling,
                      revision="memory-compare-v1", ranking="online-first", evaluate=evaluate)

    def _key(self, config):
        # The current reservation and all earlier debits must already be visible.
        # 必须能核对当次预留额与此前各笔扣款。
        _require(config == self.target.config and self.book.remaining() ==
                 self.initial - _CHARGE * self.lab.calls - _COMPARE.ceiling)
        return self.lab.api_key

    def compare(self):
        count = self.lab.calls + 1
        invocation = f"{self.prefix}.compare.{count - _SAMPLES}"
        result = runtime.dispatch(invocation, _COMPARE.query,
                                  lambda: (runtime.Entry(self.target, self.report),),
                                  self._policy, self.book, self._key, context=self.lab.context)
        _require(type(result) is runtime.Result and type(result.charge) is int
                 and type(result.prompt_tokens) is int and type(result.completion_tokens) is int
                 and result == runtime.Result("SETTLED", self.target.config, "system", _CHARGE,
                                               48, 1, "memory-compare-v1", "online-first")
                 and self.lab.calls == count and self.book.state(invocation) == "SETTLED"
                 and self.book.remaining() == self.initial - count * _CHARGE)


def _serve():
    # Stdin and stdout are private pipes. The only request is one byte, never
    # user text, model output or a device sample. / 私有管道仅传单字节请求，
    # 不传用户原文、模型输出或设备采样。
    _require(os.geteuid() != 0 and len(sys.argv) == 3)
    path = Path(sys.argv[1])
    _require(path.is_file() and path.resolve() == path and path.name == "budget.db"
             and path.parent.parent == Path("/dev/shm").resolve(strict=True)
             and path.parent.name.startswith("paos-")
             and re.fullmatch("[1-9][0-9]{0,5}", sys.argv[2]))
    folder = path.parent.lstat()
    info = path.lstat()
    _require(folder.st_uid == info.st_uid == os.geteuid()
             and folder.st_mode == (stat.S_IFDIR | 0o700)
             and info.st_mode == (stat.S_IFREG | 0o600) and info.st_nlink == 1)
    book = Ledger(str(path), _CAP)
    with Fixture() as lab:
        classifier = _Classifier(book, int(sys.argv[2]), lab)
        os.write(1, b"R")
        while request := os.read(0, 1):
            _require(request == b"C")
            classifier.compare()
            os.write(1, b"C")


class Worker:
    """One serialized Desktop session. / 单个串行桌面会话。"""
    route = "online-fixture"

    def __init__(self):
        self._proc = self._folder = self._book = None
        self._generation = 0

    def __enter__(self):
        _require(sys.platform == "linux" and os.geteuid() != 0 and self._folder is None)
        self._folder = tempfile.TemporaryDirectory(dir=Path("/dev/shm").resolve(strict=True), prefix="paos-")
        try:
            self._book = Ledger(str(Path(self._folder.name) / "budget.db"), _CAP)
            self.restart()
            return self
        except BaseException:
            self.close()
            raise

    @property
    def pid(self):
        if self._proc is not None and self._proc.poll() is None:
            return self._proc.pid
        return None

    @property
    def remaining(self):
        if self._book is None:
            raise RuntimeError("assistant closed")
        return self._book.remaining()

    def _expect(self, token, timeout, balance):
        proc = self._proc
        if (not select.select([proc.stdout], [], [], timeout)[0]
                or proc.stdout.read(1) != token or self.remaining != balance):
            raise RuntimeError("assistant unavailable")

    def restart(self):
        """Start a fresh rating generation. Never replay an interrupted decision.
        新进程重新评级，禁止重发中断前的请求。
        """
        self._stop()
        balance = self.remaining
        self._generation += 1
        try:
            self._proc = subprocess.Popen(
                [sys.executable, "-EsBu", "-m", "distribution.resident.assistant",
                 self._book.path, str(self._generation)],
                cwd=_ROOT, env={}, bufsize=0, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, umask=0o077)
            self._expect(b"R", 90, balance - _SAMPLES * _CHARGE)
        except Exception:
            self._stop()
            raise RuntimeError("assistant unavailable") from None

    def decide(self, query):
        _require(type(query) is str and query == _COMPARE.query)
        try:
            if self.pid is None:
                raise RuntimeError("assistant unavailable")
            expected = self.remaining - _CHARGE
            if self._proc.stdin.write(b"C") != 1:
                raise RuntimeError("assistant unavailable")
            self._expect(b"C", 35, expected)
        except Exception:
            self._stop()
            raise RuntimeError("assistant unavailable") from None
        return "compare"

    def _stop(self):
        if self._proc is not None:
            proc = self._proc
            proc.stdin.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
            proc.stdout.close()
            self._proc = None

    def close(self):
        self._stop()
        if self._folder is not None:
            self._folder.cleanup()
            self._folder = self._book = None

    def __exit__(self, *exc):
        self.close()


if __name__ == "__main__":
    try:
        _serve()
    except Exception:
        sys.exit(1)
