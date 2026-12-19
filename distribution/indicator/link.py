"""Two cold boots of a trusted local ELF. / 可信本地固件的两次独立冷启动。"""
import hashlib
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import time


MAX_ELF = 1 << 20
MAX_REQUESTS = 16
MAX_REPLY = 17  # INFO PAOS-MICRO 1


class Failure(RuntimeError):
    """Fixed diagnostics only. / 仅返回固定错误消息。"""


def require(condition, message):
    if not condition:
        raise Failure(message)


def firmware(path):
    """Check the local input and ELF identification, not its provenance.
    检查本地文件和 ELF 标识，来源由集成方另行核验。
    """
    path = Path(path)
    require(path.is_absolute() and not path.drive.startswith("\\\\") and ".." not in path.parts,
            "expected absolute local ELF")
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 52 <= info.st_size <= MAX_ELF
            and not getattr(info, "st_file_attributes", 0) & 0x400 and path.resolve(strict=True) == path,
            "expected plain bounded ELF")
    flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with open(path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())), "ELF replaced during open")
        data = stream.read(MAX_ELF + 1)
    require(len(data) == info.st_size and data[:7] == b"\x7fELF\x01\x01\x01"
            and data[16:24] == b"\x02\x00\x28\x00\x01\x00\x00\x00", "expected ELF32 ARM executable")
    return data


def _boot(data):
    # Pass the checked bytes, never ask QEMU to reopen the caller's path.
    # 通过匿名内存文件传递已检查的字节，避免仿真器再次按原路径打开文件。
    with os.fdopen(os.memfd_create("paos-indicator"), "wb") as image:
        image.write(data)
        image.seek(0)
        fd = image.fileno()
        cmd = ["qemu-system-arm", "-no-user-config", "-nodefaults", "-no-reboot",
               "-machine", "mps2-an385", "-cpu", "cortex-m3", "-accel", "tcg", "-smp", "1",
               "-nic", "none", "-display", "none", "-monitor", "none", "-serial", "stdio",
               "-semihosting-config", "enable=off", "-kernel", f"/proc/self/fd/{fd}"]
        return subprocess.Popen(cmd, pass_fds=(fd,), cwd="/", env={"PATH": os.defpath, "LC_ALL": "C"},
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, bufsize=0)


def remaining(deadline):
    seconds = deadline - time.monotonic()
    require(seconds > 0, "indicator timeout")
    return seconds


class Indicator:
    """One process per context. Read READY explicitly. Finish with STOP and BYE.
    每个上下文独立启动，调用方显式读取就绪帧并完成停止握手。
    """

    def __init__(self, elf_path):
        self.path = elf_path
        self.proc = None
        self.phase = "boot"
        self.sent = 0

    def __enter__(self):
        require(self.proc is None and sys.platform == "linux" and os.geteuid() != 0,
                "expected a fresh nonroot Linux session")
        data = firmware(self.path)
        self.sha256 = hashlib.sha256(data).hexdigest()
        self.deadline = time.monotonic() + 240
        self.proc = _boot(data)
        return self

    def quiet(self):
        remaining(self.deadline)
        require(self.proc.poll() is None and not select.select([self.proc.stdout], [], [], 0)[0],
                "unexpected UART output or emulator exit")

    def send(self, line, *, before_write=None):
        require(self.phase == "idle" and self.sent < MAX_REQUESTS, "unexpected UART send")
        require(type(line) is str and re.fullmatch(r"[ -~]{0,127}", line), "invalid UART request")
        data = (line + "\n").encode("ascii")
        self.quiet()
        # Each atomic write fits in PIPE_BUF. / 每次写入不超过管道原子写上限。
        end = min(self.deadline, time.monotonic() + 10)
        reads, writes, _ = select.select([self.proc.stdout], [self.proc.stdin], [], remaining(end))
        require(not reads and writes, "UART not ready for write")
        fd = self.proc.stdin.fileno()
        if before_write is not None:
            # A grant can change while waiting. Block nested sends during this check.
            # 等待期间可能发生撤权，复核时禁止嵌套发送。
            self.phase = "checking"
            try:
                require(callable(before_write) and before_write() is None, "UART write denied")
                remaining(end)
            finally:
                self.phase = "idle"
        require(os.write(fd, data) == len(data), "UART write failed")
        self.phase = "stopping" if line == "STOP" else "waiting"
        self.sent += 1

    def receive(self):
        require(self.phase in ("boot", "waiting", "stopping"), "unexpected UART receive")
        end = min(self.deadline, time.monotonic() + 15)
        data = b""
        while b"\n" not in data:
            require(len(data) <= MAX_REPLY, "oversized UART reply")
            require(select.select([self.proc.stdout], [], [], remaining(end))[0],
                    f"UART read timeout phase={self.phase} sent={self.sent} received={len(data)}")
            part = os.read(self.proc.stdout.fileno(), MAX_REPLY + 2)
            require(part, "UART ended early")
            data += part
        require(len(data) <= MAX_REPLY + 1 and re.fullmatch(rb"[ -~]+\n", data),
                "invalid UART reply")
        line = data[:-1].decode("ascii")
        if self.phase == "boot":
            require(line == "READY MICRO", "expected READY MICRO")
        elif self.phase == "stopping":
            require(line == "BYE MICRO", "expected BYE MICRO")
        else:
            require(line in ("ACK 1 NORMAL", "ACK 1 LOW", "DENIED", "INFO PAOS-MICRO 1"),
                    "unexpected UART reply")
        self.phase = "stopped" if line == "BYE MICRO" else "idle"
        return line

    def __exit__(self, kind, value, traceback):
        proc = self.proc
        with proc.stdin, proc.stdout:
            try:
                if kind is None:
                    require(self.phase == "stopped", "incomplete STOP handshake")
                    self.quiet()
                    # BYE ends the firmware dialogue. The host ends QEMU.
                    # BYE 结束固件对话，宿主负责终止 QEMU。
                    proc.terminate()
                    require(proc.wait(timeout=5) == 0, "abnormal emulator exit")
                    require(select.select([proc.stdout], [], [], 1)[0] and not proc.stdout.read(1),
                            "trailing UART output")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)


def exercise(path, omit_diagnostics):
    version = "DENIED" if omit_diagnostics else "INFO PAOS-MICRO 1"
    boots = []
    digest = None
    for level, other in (("NORMAL", "LOW"), ("LOW", "NORMAL")):
        with Indicator(path) as node:
            require(digest in (None, node.sha256), "ELF changed between boots")
            digest = node.sha256
            log = [node.receive()]
            # A truncated prefix or reinterpreted suffix must never count as a SHOW.
            # 截断的前缀和溢出后的尾段都不能成为有效指令。
            show = "SHOW 1 " + level
            for request, expected in (("VERSION", version), ("SHOW 2 LOW", "DENIED"),
                                      ("SHOW 1 NORMALXSHOW 1 LOW", "DENIED"),
                                      (show, "ACK 1 " + level), (show, "DENIED"),
                                      ("SHOW 1 " + other, "DENIED"), ("STOP", "BYE MICRO")):
                node.send(request)
                actual = node.receive()
                require(actual == expected, "wrong response to " + request)
                log.append(request + ">" + actual)
            boots.append(" / ".join(log))
    return f"sha256={digest} " + " | ".join(boots)


def main(args):
    if len(args) not in (1, 2) or (len(args) == 2 and args[1] != "--omit-diagnostics"):
        print("usage: python3 -B -m distribution.indicator.link ABS_ELF [--omit-diagnostics]",
              file=sys.stderr)
        return 2
    try:
        report = exercise(args[0], len(args) == 2)
    except Failure as error:
        print("FAIL indicator", error, file=sys.stderr)
        return 1
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print("FAIL indicator", type(error).__name__, file=sys.stderr)
        return 1
    print("PASS indicator", report)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
