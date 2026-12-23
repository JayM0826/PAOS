"""Run one reviewed declaration through a trusted worker and private Core.
一次只运行一份审核过的声明，使用可信解释进程和私有 Core。
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from . import app_manifest

_ROOT = Path(__file__).resolve().parents[2]
_TIMEOUT = 45


def _worker(cli, pin):
    import resource
    from ..assistant import core
    from .app_broker import Broker

    for kind, limit in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_CPU, 15),
                        (resource.RLIMIT_NOFILE, 48), (resource.RLIMIT_FSIZE, 8 << 20),
                        (resource.RLIMIT_AS, 256 << 20)):
        soft, hard = resource.getrlimit(kind)
        cap = min(n for n in (soft, hard, limit) if n != resource.RLIM_INFINITY)
        resource.setrlimit(kind, (cap, cap))
    raw = sys.stdin.buffer.read(app_manifest.MAX_BYTES + 1)
    app_manifest.parse(raw, pin)
    # A separate domain per invocation. No application input selects a binary.
    # 每次执行独立实验域，应用数据不能指定二进制程序。
    core.CLI = cli
    os.umask(0o077)
    with core.Client(Path(os.environ["TMPDIR"]) / "core.db", os.urandom(32).hex()) as api:
        result = Broker(api).run(raw, pin)
    print(json.dumps(result, sort_keys=True), flush=True)


def _receipt(data, manifest):
    if not 0 < len(data) <= 256:
        raise ValueError("reply size")
    result = json.loads(data)
    if (type(result) is not dict or type(result.get("value")) is not int
            or not int(manifest["view"] == "total_mib") <= result["value"] < 10**10
            or result != dict(id=manifest["id"], view=manifest["view"],
                              value=result["value"], task="app.1")
            or data != (json.dumps(result, sort_keys=True) + "\n").encode("ascii")):
        raise ValueError("reply denied")
    return result


def run(raw, pin, *, cli="/bin/paos", lease_fd=None):
    """Trusted launcher owns the child and optionally lends its registry lock.
    可信启动器独占子进程的回收权，可向子进程传递登记目录锁。
    """
    manifest = app_manifest.parse(raw, pin)
    if sys.platform != "linux" or os.geteuid() == 0 or not Path(cli).is_absolute():
        raise ValueError("ordinary Linux user and trusted CLI required")
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError("exclusive child supervision required")
    if lease_fd is not None and (type(lease_fd) is not int or lease_fd < 3):
        raise ValueError("invalid registry descriptor")
    tmp = "/state" if _ROOT == Path("/") else "/tmp"
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=tmp) as work:
        return _launch(raw, pin, cli, work, manifest, lease_fd)


def _peek(pid):
    # Leave the leader unreaped until any group signal has been sent.
    # 进程组信号发出前保留组长的退出状态，避免 PID 被复用。
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)


def _await_exit(pid):
    deadline = time.monotonic() + _TIMEOUT
    while True:
        info = _peek(pid)
        if info is not None:
            if info.si_code != os.CLD_EXITED or info.si_status != 0:
                raise ValueError("worker failed")
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("worker deadline")
        time.sleep(min(remaining, 0.02))


def _launch(raw, pin, cli, tmp, manifest, lease_fd):
    accepted = False
    with subprocess.Popen(
            [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.app_runtime", cli, pin],
            cwd=_ROOT, env={"TMPDIR": tmp}, close_fds=True, start_new_session=True,
            pass_fds=() if lease_fd is None else (lease_fd,),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            bufsize=0) as proc:
        try:
            if proc.stdin.write(raw) != len(raw):
                raise ValueError("short manifest")
            proc.stdin.close()
            _await_exit(proc.pid)
            os.set_blocking(proc.stdout.fileno(), False)
            data = proc.stdout.read(257)
            if not data or proc.stdout.read(1) != b"":
                raise ValueError("incomplete reply")
            result = _receipt(data, manifest)
            accepted = True
            return result
        finally:
            if not accepted:
                try:
                    _peek(proc.pid)
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ChildProcessError, ProcessLookupError):
                    pass
            proc.wait()


if __name__ == "__main__":
    try:
        _worker(*sys.argv[1:])
    except Exception:
        sys.exit(1)
