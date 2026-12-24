"""Fixed two-user bootstrap for the trusted Full event lab.
仅用于受信 Full 事件台架的固定双用户启动器。
"""
from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
import socket
import subprocess
import sys


_DROP = ("--clear-groups", "--bounding-set=-all", "--no-new-privs",
         "/usr/bin/python3", "-EsBu", "-m")
_WORKER = ("/usr/bin/setpriv", "--reuid=1102", "--regid=1102", *_DROP,
           "distribution.unified.event_process")
_DESK = ("/usr/bin/setpriv", "--reuid=1101", "--regid=1101", *_DROP,
         "distribution.standalone.guest")
_NEWNET = 0x40000000  # CLONE_NEWNET


def _require(ok):
    if not ok:
        raise ValueError("event profile unavailable")


def _disconnect():
    # The worker keeps the restricted relay NIC. No fallback to the old namespace.
    # 受限中继网卡留给服务进程。隔离失败时不回退到原网络空间。
    unshare = ctypes.CDLL(None).unshare
    unshare.argtypes = [ctypes.c_int]
    unshare.restype = ctypes.c_int
    _require(unshare(_NEWNET) == 0)
    _require([name for _, name in socket.if_nameindex()] == ["lo"])


@contextmanager
def _managed(*args, **kwargs):
    child = subprocess.Popen(*args, cwd="/", close_fds=True, **kwargs)
    try:
        yield child
    finally:
        # Bound teardown even if a child ignores the peer closing.
        # 即使子进程忽略对端关闭，也要在限定时间内回收。
        try:
            child.wait(timeout=2)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def _launch(native_fd=None):
    # Only a trusted launcher may pass a pipe. Do not import its number from
    # the boot environment or make the descriptor available to the desktop.
    # 仅受信启动器可传入管道，不从启动环境读取编号，不向桌面传递此描述符。
    worker_options = dict(env={})
    if native_fd is not None:
        from .native_transport import check_fd
        _require(type(native_fd) is int and native_fd >= 3)
        check_fd(native_fd)
        worker_options = dict(env={"PAOS_NATIVE_FD": str(native_fd)}, pass_fds=(native_fd,))
    client, service = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    with client, service, _managed(_WORKER, stdin=service, stdout=service,
                                   stderr=subprocess.DEVNULL, **worker_options) as worker:
        service.close()
        if native_fd is not None:
            os.close(native_fd)
        _disconnect()
        fd = client.fileno()
        _require(fd > 2)
        env = dict(PATH="/bin:/usr/bin", HOME="/state", TMPDIR="/dev/shm",
                   PAOS_AI="290", PAOS_KEYBOARD="1", PAOS_EVENT_FD=str(fd),
                   PAOS_EVENT_SUPERVISED="1")
        with _managed(_DESK, env=env, pass_fds=(fd,)) as desktop:
            client.close()
            # The supervisor may exit before the user closes the desktop.
            # 监管进程可以先于桌面退出。及时回收，不自动重启。
            while worker.poll() is None:
                try:
                    return desktop.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    continue
            return desktop.wait()


def main():
    try:
        _require(sys.platform == "linux" and os.geteuid() == os.getegid() == 0
                 and os.getppid() == 1 and len(sys.argv) == 1 and os.getcwd() == "/"
                 and os.environ.get("PAOS_AI") == "290" and os.environ.get("PAOS_KEYBOARD") == "1"
                 and Path("/standalone-init").is_file() and Path("/role").read_bytes() == b"desktop\n"
                 and Path("/sys/class/dmi/id/sys_vendor").read_bytes() == b"QEMU\n"
                 and Path("/sys/class/dmi/id/product_serial").read_bytes() == b"PAOS-AI-290\n")
        return 0 if _launch() == 0 else 1
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
