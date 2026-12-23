"""Run one reviewed declaration through a trusted worker and private Core.
一次只运行一份审核过的声明，使用可信解释进程和私有 Core。
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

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


def run(raw, pin, *, cli="/bin/paos"):
    """cli is trusted operator configuration only. / cli 仅由受信操作员指定。"""
    manifest = app_manifest.parse(raw, pin)
    if sys.platform != "linux" or os.geteuid() == 0 or not Path(cli).is_absolute():
        raise ValueError("ordinary Linux user and trusted CLI required")
    tmp = "/state" if _ROOT == Path("/") else "/tmp"
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=tmp) as work:
        return _launch(raw, pin, cli, work, manifest)


def _launch(raw, pin, cli, tmp, manifest):
    accepted = False
    with subprocess.Popen(
            [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.app_runtime", cli, pin],
            cwd=_ROOT, env={"TMPDIR": tmp}, close_fds=True, start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            bufsize=0) as proc:
        try:
            if proc.stdin.write(raw) != len(raw):
                raise ValueError("short manifest")
            proc.stdin.close()
            if proc.wait(timeout=_TIMEOUT) != 0:
                raise ValueError("worker failed")
            os.set_blocking(proc.stdout.fileno(), False)
            data = proc.stdout.read(257)
            if not data or proc.stdout.read(1) != b"":
                raise ValueError("incomplete reply")
            result = _receipt(data, manifest)
            accepted = True
            return result
        except subprocess.TimeoutExpired:
            raise ValueError("worker deadline") from None
        finally:
            if not accepted:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()


if __name__ == "__main__":
    try:
        _worker(*sys.argv[1:])
    except Exception:
        sys.exit(1)
