"""Bounded guest operations. The runtime owns peer grants and dispatch.
来宾侧的有界操作。对端授权和派发由运行时负责。
"""
import os
import re
import select
import subprocess
import time
from threading import Lock


MIN_KIB, MAX_KIB = 8192, 768 * 1024
_show = Lock()  # One attempt per Edge process, including uncertain delivery. / 结果不明也不重发。


def parse_sample(line: str) -> tuple[int, int]:
    if type(line) is not str:
        raise ValueError("invalid sample")
    match = re.fullmatch(r"SAMPLE 1 ([1-9][0-9]{0,5}) (0|[1-9][0-9]{0,5})", line)
    if not match:
        raise ValueError("invalid sample")
    total, available = map(int, match.groups())
    if not MIN_KIB <= total <= MAX_KIB or available > total:
        raise ValueError("invalid memory")
    return total, available


def parse_result(line: str) -> str:
    if type(line) is not str or line not in ("RESULT 1 NORMAL", "RESULT 1 LOW"):
        raise ValueError("invalid result")
    return line[9:]


def _local(operation: str) -> bytes:
    # Only the trusted helper writes stdout. CLI bytes stay inside its 512-byte parser.
    # 仅可信辅助程序写标准输出，CLI 回包由其内部限长 512 字节的解析器处理。
    try:
        proc = subprocess.run(
            ["/bin/fabric-route", operation], env={}, timeout=7,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError("local timeout") from exc
    if proc.returncode or proc.stderr:
        raise ValueError("local operation failed")
    return proc.stdout


def sample() -> str:
    data = _local("sample")
    if not data.endswith(b"\n"):
        raise ValueError("incomplete sample")
    line = data[:-1].decode("ascii")
    parse_sample(line)
    return line


def classify(sample: str) -> str:
    total, available = parse_sample(sample)
    if _local("route") != b"":
        raise ValueError("unexpected route output")
    return "RESULT 1 LOW" if 5 * available < total else "RESULT 1 NORMAL"


def _open_uart() -> int:
    import termios

    if os.geteuid() != 1101 or os.getegid() != 1101 or os.getgroups():
        raise PermissionError("expected Edge guest")
    fd = os.open("/dev/ttyS1", os.O_RDWR | os.O_NOCTTY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        attrs = termios.tcgetattr(fd)
        attrs[:6] = [0, 0, termios.CS8 | termios.CLOCAL | termios.CREAD, 0,
                     termios.B115200, termios.B115200]
        attrs[6][termios.VMIN] = 1
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        termios.tcflush(fd, termios.TCIFLUSH)
    except BaseException:
        os.close(fd)
        raise
    return fd


def _remaining(end: float) -> float:
    left = end - time.monotonic()
    if left <= 0:
        raise TimeoutError("Micro timeout")
    return left


def _expect(fd: int, frame: bytes, end: float) -> None:
    while frame:
        if not select.select([fd], [], [], _remaining(end))[0]:
            raise TimeoutError("Micro timeout")
        part = os.read(fd, len(frame) + 1)
        if not part or not frame.startswith(part):
            raise ValueError("unexpected Micro reply")
        frame = frame[len(part):]
    _remaining(end)


def _send(fd: int, frame: bytes, end: float, before_write=None) -> None:
    early, writable, _ = select.select([fd], [fd], [], _remaining(end))
    if early or not writable:
        raise ValueError("Micro unavailable")
    if before_write is not None and before_write() is not None:
        raise PermissionError("invalid authorization check")
    _remaining(end)
    if os.write(fd, frame) != len(frame):
        raise OSError("short Micro write")


def display(result: str, *, before_write=None) -> str:
    status = parse_result(result)
    if not _show.acquire(blocking=False):
        raise ValueError("display already attempted")
    fd = _open_uart()
    phase = "READY"
    try:
        # Start Micro only once the Edge port is in raw mode.
        # Edge 串口完成原始模式配置后才允许启动 Micro。
        print("FABRIC UART ready", flush=True)
        _expect(fd, b"READY MICRO\n", time.monotonic() + 8)
        end = time.monotonic() + 2
        ack = f"ACK 1 {status}"
        phase = "SHOW"
        _send(fd, f"SHOW 1 {status}\n".encode("ascii"), end, before_write)
        phase = "ACK"
        _expect(fd, (ack + "\n").encode("ascii"), end)
        phase = "STOP"
        _send(fd, b"STOP\n", end)
        phase = "BYE"
        _expect(fd, b"BYE MICRO\n", end)
        return ack
    except (OSError, ValueError):
        # Do not disclose UART data or repeat a partial transmission.
        # 只报告失败步骤，不输出串口数据或重发部分帧。
        print(f"FABRIC UART failed {phase}", flush=True)
        raise
    finally:
        os.close(fd)
