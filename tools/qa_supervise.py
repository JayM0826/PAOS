"""Linux task deadline and orphan reaping for one process group. / Linux 总限时与子进程回收。"""
import ctypes
import os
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
    # Stage timeouts must use --foreground. All reviewed commands stay in
    # the session leader's group. No dependency on procfs children listings.
    child = subprocess.Popen(argv, start_new_session=True)
    deadline = time.monotonic() + seconds
    status = 124
    try:
        # Keep the leader waitable to pin its process group through cleanup.
        while time.monotonic() < deadline:
            if os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT):
                status = 0
                break
            time.sleep(0.05)
    finally:
        stop = time.monotonic() + 10
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        exit_code = child.wait(timeout=max(0, stop-time.monotonic()))
        if status == 0:
            status = exit_code
        # Reap adopted grandchildren too. Do not remove scratch if any
        # descendant survives. Unexpected live orphans invalidate success.
        while True:
            try:
                pid, code = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if time.monotonic() > stop:
                raise SystemExit("process tree still live, keep scratch for investigation")
            if not pid or code:
                if status == 0:
                    status = 125
                time.sleep(0.015)
    return status if status >= 0 else 128 - status


if __name__ == "__main__":
    work = tempfile.mkdtemp(prefix="paos-cloud-", dir="/tmp")
    os.environ.update(HOME=work, CARGO_HOME=work+"/cargo", CARGO_TARGET_DIR=work+"/target")
    code = supervise(float(sys.argv[1]), sys.argv[2:])
    # On supervision failure keep scratch. Remove it only after the last child exits.
    shutil.rmtree(work)
    sys.exit(code)
