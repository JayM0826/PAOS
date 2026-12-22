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


class AssistantError(RuntimeError):
    """Safe for classification by type only. / 仅按类型分类。"""


class LaunchFailure(AssistantError):
    """Cannot create the child process. / 无法创建子进程。"""


class ReadyTimeout(AssistantError):
    """No readiness byte before the deadline. / 就绪等待超时。"""


class DecisionTimeout(AssistantError):
    """Decision not confirmed in time. / 决策未及时确认。"""


class ReceiptMismatch(AssistantError):
    """Unexpected reply or balance. / 回执或余额不符。"""


class WorkerIOFailure(AssistantError):
    """Supervisor I/O or ledger read failed. / 监管端读写或查账失败。"""


class BalanceFailure(WorkerIOFailure, ValueError):
    """Preserve ValueError for unreadable ledgers. / 保留账本不可读时的 ValueError 兼容性。"""


class WorkerExited(AssistantError):
    """Missing child or closed reply pipe. / 进程不可用或回执管道关闭。"""


class BookExit(WorkerExited):
    """Child preflight or ledger. / 子进程预检或账本。"""


class FixtureExit(WorkerExited):
    """Loopback service setup. / 回环服务初始化。"""


class RatingExit(WorkerExited):
    """Initial rating or renewal. / 首次评级或复评。"""


class DecisionExit(WorkerExited):
    """Classification. / 意图判定。"""


_BOOK, _FIXTURE, _RATING, _DECISION = 20, 21, 22, 23
_EXITS = {_BOOK: BookExit, _FIXTURE: FixtureExit, _RATING: RatingExit, _DECISION: DecisionExit}
_STARTUP_CODES = {
    LaunchFailure: "ASSISTANT_LAUNCH",
    ReadyTimeout: "ASSISTANT_READY_TIMEOUT",
    ReceiptMismatch: "ASSISTANT_RECEIPT",
    WorkerIOFailure: "ASSISTANT_IO",
    BalanceFailure: "ASSISTANT_IO",
    WorkerExited: "ASSISTANT_EXIT",
    BookExit: "ASSISTANT_EXIT_BOOK",
    FixtureExit: "ASSISTANT_EXIT_FIXTURE",
    RatingExit: "ASSISTANT_EXIT_RATING",
}


def startup_code(exc):
    """Return only fixed codes. Never format the exception. / 仅返回固定码，不格式化异常。"""
    for kind, code in _STARTUP_CODES.items():
        if type(exc) is kind:
            return code
    return "ASSISTANT_UNKNOWN"


def failure_code(exc):
    """Only a dispatched request can fail in the decision stage.
    仅派发请求后才可报告决策阶段故障。
    """
    if type(exc) is DecisionTimeout:
        return "ASSISTANT_DECISION_TIMEOUT"
    if type(exc) is DecisionExit:
        return "ASSISTANT_EXIT_DECISION"
    return startup_code(exc)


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


def _open_book():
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
    return Ledger(str(path), _CAP)


def _serve():
    # Exit status identifies a phase, never a request or a traceback.
    # 退出码仅表示阶段，不携带请求或堆栈。
    stage = _BOOK
    try:
        book = _open_book()
        stage = _FIXTURE
        with Fixture() as lab:
            stage = _RATING
            classifier = _Classifier(book, int(sys.argv[2]), lab)
            stage = 1
            os.write(1, b"R")
            while request := os.read(0, 1):
                _require(request == b"C")
                stage = _DECISION
                classifier.compare()
                stage = 1
                os.write(1, b"C")
    except Exception:
        return stage
    return 0


class Worker:
    """One serialized Desktop session. / 单个串行桌面会话。"""
    route = "online-fixture"

    def __init__(self):
        self._proc = self._folder = self._book = None
        self._generation = 0
        self._ready = False

    def __enter__(self):
        _require(sys.platform == "linux" and os.geteuid() != 0 and self._folder is None)
        try:
            self._open_session()
            self.restart()
            return self
        except BaseException:
            self.close()
            raise

    def _open_session(self):
        # Supervisor setup precedes the child. Never label it a child exit.
        # 监管端准备先于启动子进程，不可误报为子进程退出。
        try:
            self._folder = tempfile.TemporaryDirectory(
                dir=Path("/dev/shm").resolve(strict=True), prefix="paos-")
            self._book = Ledger(str(Path(self._folder.name) / "budget.db"), _CAP)
            return
        except (OSError, RuntimeError, ValueError):
            pass
        raise WorkerIOFailure

    @property
    def pid(self):
        if self._ready and self._proc is not None and self._proc.poll() is None:
            return self._proc.pid
        return None

    @property
    def remaining(self):
        if self._book is None:
            raise BalanceFailure
        try:
            balance = self._book.remaining()
        except Exception:
            # Raise outside the handler so no ledger path survives in the exception chain.
            # 在异常处理块外抛出固定异常，避免异常链携带账本路径。
            pass
        else:
            if type(balance) is int and 0 <= balance <= _CAP:
                return balance
        raise BalanceFailure

    def _expect(self, token, timeout, balance):
        proc = self._proc
        if not select.select([proc.stdout], [], [], timeout)[0]:
            if proc.poll() is not None:
                raise WorkerExited
            raise ReadyTimeout if token == b"R" else DecisionTimeout
        reply = proc.stdout.read(1)
        if reply == b"":
            raise WorkerExited
        if reply != token or self.remaining != balance:
            raise ReceiptMismatch

    def _abort(self, fault):
        # Reap before interpreting EOF. A timeout-induced kill is not a child fault.
        # 管道关闭后先收集退出状态。超时后主动终止仍归类为超时。
        status = self._stop()
        if fault is WorkerExited:
            fault = _EXITS.get(status, WorkerExited)
        raise fault()

    def restart(self):
        """Start a fresh rating generation. Never replay an interrupted decision.
        新进程重新评级，禁止重发中断前的请求。
        """
        self._stop()
        balance = self.remaining
        self._generation += 1
        fault = LaunchFailure
        try:
            self._proc = subprocess.Popen(
                [sys.executable, "-EsBu", "-m", "distribution.resident.assistant",
                 self._book.path, str(self._generation)],
                cwd=_ROOT, env={}, bufsize=0, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, umask=0o077)
            fault = WorkerIOFailure
            self._expect(b"R", 90, balance - _SAMPLES * _CHARGE)
            self._ready = True
            return
        except AssistantError as exc:
            fault = type(exc)
        except Exception:
            pass
        self._abort(fault)

    def decide(self, query):
        _require(type(query) is str and query == _COMPARE.query)
        try:
            if self.pid is None:
                raise WorkerExited
            expected = self.remaining - _CHARGE
            if self._proc.stdin.write(b"C") != 1:
                raise WorkerIOFailure
            self._expect(b"C", 35, expected)
            return "compare"
        except AssistantError as exc:
            fault = type(exc)
        except BrokenPipeError:
            fault = WorkerExited
        except Exception:
            fault = WorkerIOFailure
        self._abort(fault)

    def _stop(self):
        self._ready = False
        proc = self._proc
        if proc is None:
            return None
        try:
            proc.stdin.close()
            try:
                status = proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                status = proc.wait(timeout=5)
            proc.stdout.close()
            self._proc = None
            return status
        except (OSError, subprocess.SubprocessError):
            # Keep the handle until reaped. No more requests may use it.
            # 保留进程句柄以供回收，禁止继续派发。
            pass
        raise WorkerIOFailure

    def close(self):
        self._stop()
        if self._folder is not None:
            self._book = None
            try:
                self._folder.cleanup()
            except OSError:
                pass
            else:
                self._folder = None
                return
            raise WorkerIOFailure

    def __exit__(self, *exc):
        self.close()


if __name__ == "__main__":
    sys.exit(_serve())
