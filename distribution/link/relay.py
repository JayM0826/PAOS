"""Boot the private Ethernet and UART lab. Only inspect fixed status lines.
启动私有以太网与串口实验。宿主只检查固定状态行。
"""
from contextlib import ExitStack
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import time

from ..constellation.machines import Failure, MIB, local, reap, require
from ..indicator.link import firmware
from ..triad.run import Serial, snapshot


COMMON = ("-no-user-config", "-nodefaults", "-no-reboot", "-accel", "tcg",
          "-smp", "1", "-display", "none", "-monitor", "none")
RESULT = {"ok": "FULL RESULT 1 LUX 12", "bad": "FULL DENY", "stale": "FULL TLS REJECT"}


def _uart(fd):
    return ["-chardev", f"socket,id=wire,fd={fd}", "-serial", "chardev:wire"]


def _command(role, image, initrd, net, serial, case):
    if role == "micro":
        return ["qemu-system-arm", *COMMON, "-machine", "mps2-an385", "-cpu", "cortex-m3",
                "-nic", "none", "-semihosting-config", "enable=off",
                "-kernel", f"/proc/self/fd/{image}", *_uart(serial)]
    edge = role == "edge"
    require(edge or role == "full", "invalid role")
    args = "console=ttyAMA0" if edge else "console=ttyS0"
    args += f",115200 quiet loglevel=0 rdinit=/init panic=-1 paos.role={role}"
    if not edge and case == "bad":
        args += " paos.bad=1"
    if edge:
        machine = ["qemu-system-aarch64", "-machine", "virt,secure=off", "-cpu", "cortex-a57",
                   "-m", "256", "-device", "virtio-rng-device"]
        nic = "virtio-net-device,netdev=link,mac=52:54:00:81:85:02"
    else:
        machine = ["qemu-system-x86_64", "-machine", "q35", "-cpu", "max", "-m", "512",
                   "-device", "virtio-rng-pci"]
        nic = "virtio-net-pci,romfile=,netdev=link,mac=52:54:00:81:85:01"
    return [*machine, *COMMON, "-rtc", "base=utc", "-serial", "stdio",
            *(_uart(serial) if edge else []),
            "-netdev", f"socket,id=link,fd={net}", "-device", nic,
            "-kernel", f"/proc/self/fd/{image}", "-initrd", f"/proc/self/fd/{initrd}",
            "-append", args]


def _launch(stack, role, cmd, fds):
    proc = subprocess.Popen(cmd, pass_fds=fds, cwd="/", env={"PATH": os.defpath, "LC_ALL": "C"},
                            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0,
                            stdout=subprocess.DEVNULL if role == "micro" else subprocess.PIPE)
    if proc.stdout is not None:
        stack.callback(proc.stdout.close)
    stack.callback(reap, proc)
    return proc


def _pair(stack):
    return tuple(stack.enter_context(s) for s in socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM))


def _images(stack, kernels, full, edge, micro):
    def copy(path, limit):
        size = local(path)
        require(size <= limit, "oversized guest input")
        return snapshot(stack, path, size)

    local(kernels, directory=True)
    # Pass checked bytes, never a host pathname. / 仿真器只接收经过检查的副本。
    elf = firmware(micro)
    stream = stack.enter_context(os.fdopen(os.memfd_create("micro"), "wb"))
    stream.write(elf)
    stream.seek(0)
    return {"full": (copy(kernels / "bzImage", 64 * MIB), copy(full, 64 * MIB)),
            "edge": (copy(kernels / "Image", 128 * MIB), copy(edge, 64 * MIB)),
            "micro": (stream.fileno(), None)}


def _exercise(stack, images, case):
    require(case in RESULT, "unknown link case")
    # Parent closes its endpoints as soon as each child inherits them.
    # 每台仿真机继承端点后立即关闭宿主副本。
    edge_net, full_net = _pair(stack)
    edge_uart, micro_uart = _pair(stack)
    trace = []
    guests = {}
    consoles = []

    def boot(role, net=None, uart=None):
        image, initrd = images[role]
        fds = [n for n in (image, initrd) if n is not None]
        net_fd = net.fileno() if net is not None else None
        uart_fd = uart.fileno() if uart is not None else None
        fds.extend(n for n in (net_fd, uart_fd) if n is not None)
        cmd = _command(role, image, initrd, net_fd, uart_fd, case)
        proc = guests[role] = _launch(stack, role, cmd, tuple(fds))
        for endpoint in (net, uart):
            if endpoint is not None:
                endpoint.close()
        if role != "micro":
            status = Serial(role, proc, trace)
            consoles.append(status)
            status.expect(role.upper() + " READY", boot=True)
            return status

    edge = boot("edge", edge_net, edge_uart)
    full = boot("full", full_net)
    if case == "stale":
        edge.expect("EDGE PEER REJECT")
    else:
        edge.expect("EDGE AUTH")
        full.expect("FULL AUTH")
        if case == "bad":
            edge.expect("EDGE DENY")
        else:
            edge.expect("EDGE UART")
            boot("micro", uart=micro_uart)
            edge.expect("EDGE SENSOR READY")
            edge.expect("EDGE RESULT 1 LUX 12")
    full.expect(RESULT[case])

    # Guests park after their terminal marker. An early exit is never a rejection.
    # 终止标记后各来宾保持等待。提前退出不能算作拒绝。
    require(not select.select([s.proc.stdout for s in consoles], [], [], .25)[0], "late output")
    for status in consoles:
        status.quiet()
    require(all(p.poll() is None for p in guests.values()), "guest exited")
    return {"case": case, "boots": {r: int(r in guests) for r in ("full", "edge", "micro")},
            "trace": trace, "result": RESULT[case]}


def run(kernels: Path, full: Path, edge: Path, micro: Path, case: str) -> dict:
    """Trusted private build inputs only. / 仅使用本次私有构建的可信输入。"""
    require(sys.platform == "linux" and os.geteuid() != 0, "use unprivileged Linux")
    require(case in RESULT, "unknown link case")
    start = time.monotonic()
    try:
        with ExitStack() as stack:
            report = _exercise(stack, _images(stack, kernels, full, edge, micro), case)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        if isinstance(exc, Failure):
            raise
        raise Failure("guest input or emulator failure") from None
    report["elapsed_ms"] = round(1000 * (time.monotonic() - start))
    return report
