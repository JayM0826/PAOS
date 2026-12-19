"""Cold-boot PC Live without a UART. / 无串口虚拟 U 盘冷启动验收。
Run only inside the offline PC builder. / 仅用于离线 PC 构建容器。
"""
from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

if __package__:
    from . import boot_test as boot, protection, visual
else:
    import boot_test as boot
    import protection
    import visual


def command(image, scratch):
    args = boot.command(image, None, scratch)
    boot.require(image is not None and args.count("-serial") == 1, "expected USB and one serial option")
    args[args.index("-serial") + 1] = "none"
    return args + ["-no-user-config", "-no-shutdown"]


@contextmanager
def machine(image):
    # Reuse QMP, keys and framebuffer capture. Never enter the serial-based
    # VM lifecycle. / 复用 QMP、键盘和截图，启动与关闭均不经过串口。
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        scratch = Path(folder).resolve()
        vm = boot.VM(image, scratch, label="no-uart")
        vm.tmp = scratch
        vm.initial_vars = boot.VARS.read_bytes()
        (scratch / "vars.fd").write_bytes(vm.initial_vars)
        with subprocess.Popen(command(image, scratch), cwd=scratch, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
            vm.process = proc
            try:
                end = time.monotonic() + 20
                while not (scratch / "qmp").exists():
                    boot.require(proc.poll() is None and time.monotonic() < end, "QMP unavailable")
                    time.sleep(.05)
                with socket.socket(socket.AF_UNIX) as sock:
                    vm.sock = sock
                    sock.settimeout(10)
                    sock.connect(str(scratch / "qmp"))
                    with sock.makefile("rb") as vm.channel:
                        boot.require("QMP" in vm._read(), "missing QMP greeting")
                        vm.qmp("qmp_capabilities")
                        yield vm
            finally:
                if proc.poll() is None:
                    proc.kill()


def page(vm, sample=None, timeout=20):
    """Wait for PAOS glyphs, not a firmware redraw. / 必须看到对应的 PAOS 页面字形。"""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        boot.require(vm.process.poll() is None and vm.qmp("query-status")["running"] is True,
                     "guest exited or stopped before page")
        try:
            frame = vm.shot("current")
        except RuntimeError as exc:
            if str(exc) == "blank framebuffer":
                continue
            raise
        try:
            visual.frame(frame, True)
            if sample is None:
                visual.displayed(frame, "Local session", 24, 260, 440)
            else:
                visual.displayed(frame, "Memory", 24, 190, 480, 26)
                visual.displayed(frame, "/proc/meminfo", 515, 188, 213, 18)
                visual.displayed(frame, sample, 40, 391, 310)
        except RuntimeError:
            continue  # Firmware, previous frame or incomplete paint / 等待完整重绘
        return frame
    raise TimeoutError("no UART: expected PAOS screen did not appear")


def exercise(vm):
    boot.require(not any(row["label"].startswith("serial") for row in vm.qmp("query-chardev")),
                 "serial backend present")
    home = page(vm, timeout=180)
    source = boot.source_evidence(vm)
    vm.key("1")
    device = page(vm, 1)
    visual.changed(home, device)
    vm.key("r")
    refreshed = page(vm, 2)
    visual.changed(visual.memory_crop(device), visual.memory_crop(refreshed), 20)
    vm.key("0")
    back = page(vm)
    visual.changed(refreshed, back)
    boot.require(home == back, "home did not return")

    # -no-shutdown keeps QMP alive for the last I/O counters.
    # 保留 QMP 直至访客关机，复核只读启动介质计数。
    boot.require(not any(e["event"] == "SHUTDOWN" for e in vm.events), "premature shutdown")
    vm.key("q")
    end = time.monotonic() + 30
    while time.monotonic() < end:
        state = vm.qmp("query-status")
        if state["running"] is False and state["status"] == "shutdown":
            break
        time.sleep(.1)
    else:
        raise TimeoutError("no UART: guest did not shut down")

    rows = vm.qmp("query-blockstats")
    stats = protection.device(rows, "usb")["stats"]
    boot.require(protection.usb_reads(rows) > 0 and type(source["usb_bytes_read"]) is int
                 and type(stats.get("rd_bytes")) is int and stats["rd_bytes"] >= source["usb_bytes_read"]
                 and type(stats.get("wr_bytes")) is int and stats["wr_bytes"] == 0,
                 "lost USB read-only evidence")
    events = [e["data"] for e in vm.events if e["event"] == "SHUTDOWN"]
    boot.require(len(events) == 1 and events[0].get("guest") is True
                 and events[0].get("reason") == "guest-shutdown", "no guest poweroff")
    vm.qmp("quit")
    boot.require(vm.process.wait(timeout=30) == 0, "abnormal QEMU exit")
    return stats["rd_bytes"]


def main():
    boot.require(sys.argv[1:] == ["/out"] and sys.platform == "linux" and os.geteuid() != 0,
                 "expected unprivileged Linux PC builder and /out")
    image = Path("/out") / boot.IMAGE
    boot.require(boot.regular(image) == 192 * boot.LIMIT, "unexpected USB size")
    before = boot.digest(image)
    with machine(image) as vm:
        reads = exercise(vm)
    boot.require(boot.digest(image) == before, "USB image changed")
    print(f"PASS PC NO UART UEFI USB image_sha256={before} usb_bytes_read={reads} "
          "home device refresh home guest-shutdown")


if __name__ == "__main__":
    main()
