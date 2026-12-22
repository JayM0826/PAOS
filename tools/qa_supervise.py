"""Linux task deadline including orphaned nested process groups. / Linux 总限时与子进程回收。"""
import ctypes
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time


def supervise(seconds, argv):
    # Dedicated single-threaded process. Reparent only our own descendants here.
    if ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise SystemExit("Linux child supervision unavailable")
    children = Path(f"/proc/self/task/{os.getpid()}/children")
    if children.read_text().strip():
        raise SystemExit("expected a dedicated supervisor")
    status = 125
    child = subprocess.Popen(argv, start_new_session=True)
    try:
        status = child.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        status = 124
    finally:
        # Each kill exposes the next generation to the subreaper. Do not clean
        # the scratch tree until waitpid confirms there are no more children.
        deadline = time.monotonic() + 10
        while True:
            try:
                pid, _ = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if pid:
                continue
            if time.monotonic() > deadline:
                raise SystemExit("process tree still live, keep scratch for investigation")
            if status == 0:
                status = 125
            for token in children.read_text().split():
                try:
                    os.kill(int(token), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            time.sleep(0.015)
    return status if status >= 0 else 128 - status


if __name__ == "__main__":
    work = tempfile.mkdtemp(prefix="paos-cloud-", dir="/tmp")
    os.environ.update(HOME=work, CARGO_HOME=work+"/cargo", CARGO_TARGET_DIR=work+"/target")
    code = supervise(float(sys.argv[1]), sys.argv[2:])
    # On supervision failure keep scratch. Remove it only after the last child exits.
    shutil.rmtree(work)
    sys.exit(code)
