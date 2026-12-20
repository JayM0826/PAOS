"""One bounded call to the fixed median worker. / 受限调用一次固定中位数服务。"""
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
from time import monotonic


def validate(samples: list[int]) -> None:
    if (type(samples) is not list or not 1 <= len(samples) <= 31 or len(samples) % 2 == 0
            or any(type(x) is not int or not 0 <= x <= 1_000_000 for x in samples)):
        raise RuntimeError("invalid median samples")


def _check_binary(binary: Path) -> None:
    # Deployment is trusted separately. Reject scripts and accidental substitutions.
    # 部署来源须另行审核。此处拒绝脚本和误用的程序。
    if (sys.platform != "linux" or os.uname().machine != "x86_64" or os.geteuid() == 0
            or not isinstance(binary, Path) or not binary.is_absolute()
            or binary.name != "worker" or binary.resolve(strict=True) != binary):
        raise RuntimeError("invalid worker deployment")
    info = binary.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid not in (0, os.geteuid())
            or info.st_mode & (stat.S_ISUID | stat.S_ISGID | 0o022)
            or not os.access(binary, os.X_OK)):
        raise RuntimeError("untrusted worker location")
    with binary.open("rb") as stream:
        if stream.read(6) != b"\x7fELF\x02\x01":
            raise RuntimeError("expected a native worker")


def _exchange(binary: Path, request: bytes, timeout: float) -> bytes:
    deadline = monotonic() + timeout
    with subprocess.Popen([binary], cwd="/", env={}, close_fds=True, bufsize=0,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as child:
        try:
            # Both frames fit even the smallest Linux pipe. Wait before bounded read.
            # 两个数据帧均小于 Linux 最小管道容量。先等待退出，再限长读取。
            if child.stdin.write(request) != len(request):
                raise RuntimeError("incomplete worker request")
            child.stdin.close()
            if child.wait(timeout=deadline - monotonic()) != 0:
                raise RuntimeError("worker failed")
            os.set_blocking(child.stdout.fileno(), False)
            result = child.stdout.read(5)
            if not result or len(result) != 4 or child.stdout.read(1) != b"":
                raise RuntimeError("invalid worker reply")
            return result
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def run(binary: Path, samples: list[int], *, timeout=3.0) -> int:
    """The operator selects the executable. / 可执行文件由操作者指定。"""
    validate(samples)
    values = samples.copy()
    validate(values)
    if type(timeout) not in (int, float) or not 0 < timeout <= 3.0:
        raise RuntimeError("invalid worker timeout")
    try:
        _check_binary(binary)
        request = struct.pack(f"<{len(values)}I", *values)
        result, = struct.unpack("<I", _exchange(binary, request, timeout))
    except subprocess.TimeoutExpired:
        raise RuntimeError("worker timeout") from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError("worker unavailable") from None

    # Check the rank without reproducing the worker's sort.
    # 通过次序统计独立核验，不复用工作进程的排序算法。
    half = len(values) // 2
    if sum(x < result for x in values) > half or sum(x > result for x in values) > half:
        raise RuntimeError("incorrect worker result")
    return result
