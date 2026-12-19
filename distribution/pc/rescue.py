"""Batch 23 · G6 · WP-062 · REQ-090 · ADR-028

Demo in the offline builder: python3 -B distribution/pc/rescue.py /out/evidence
Direct Linux boot shares the container kernel, QEMU and emulated chipset.
Discard all VM state on exit. No USB acceptance, disk repair or physical test.
离线容器演示独立诊断。共用容器内核、模拟器和芯片组，退出即丢弃虚拟机状态。
直接加载内核仅用于救援，不验证 USB 启动、磁盘修复或实机恢复。
"""

import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time


MARKER = "PC RESCUE x86_64 RAM OK"
INIT = f"""#!/busybox sh
set -eu
/busybox mount -t devtmpfs devtmpfs /dev
exec </dev/null >/dev/ttyS0 2>&1
/busybox mount -t sysfs -o ro sysfs /sys
test "$(/busybox uname -m)" = x86_64
test -d /sys/block && test -d /sys/firmware || exit 1
test ! -e /sys/firmware/efi || exit 1
test ! -e /state || exit 1
for device in /sys/block/*/device; do
    test ! -e "$device" || exit 1
done
echo '{MARKER}'
exec /busybox poweroff -f
"""


def build_initrd(work):
    root = work / "root"
    root.mkdir()
    for name in ("dev", "sys"):
        (root / name).mkdir()
    shutil.copyfile("/bin/busybox", root / "busybox")
    (root / "init").write_bytes(INIT.encode("ascii"))
    for name in ("busybox", "init"):
        (root / name).chmod(0o755)
    archive = work / "rescue.cpio"
    with archive.open("xb") as output:
        subprocess.run(
            ["cpio", "--quiet", "-o", "-H", "newc", "--owner=0:0"],
            cwd=root, input=b"dev\nsys\nbusybox\ninit\n", stdout=output,
            stderr=subprocess.DEVNULL, check=True, timeout=15,
        )
    return archive


def command(kernel, archive):
    # A panic must hang until timeout, never resemble a clean poweroff.
    # 内核恐慌时等待超时，避免误判为正常关机。
    return [
        "qemu-system-x86_64", "-no-user-config", "-nodefaults",
        "-machine", "q35", "-accel", "tcg", "-m", "512",
        "-display", "none", "-monitor", "none", "-nic", "none",
        "-serial", "stdio", "-no-reboot",
        "-kernel", str(kernel), "-initrd", str(archive),
        # Reserve serial exclusively for the diagnostic / 串口仅输出诊断结果。
        "-append", "console=tty0 rdinit=/init ro quiet loglevel=0 panic=0",
    ]


def boot(args, timeout=120):
    deadline = time.monotonic() + timeout
    serial = bytearray()
    with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as vm:
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([vm.stdout], [], [], remaining)[0]:
                    raise TimeoutError("rescue serial timeout")
                chunk = os.read(vm.stdout.fileno(), 4096)
                if not chunk:
                    break
                serial.extend(chunk)
                if len(serial) > 16384:
                    raise ValueError("rescue serial overflow")
            if vm.wait(timeout=max(0, deadline - time.monotonic())) != 0:
                raise ValueError("rescue exit failure")
        finally:
            if vm.poll() is None:
                vm.kill()
    if serial.replace(b"\r\n", b"\n") != MARKER.encode("ascii") + b"\n":
        raise ValueError("unexpected rescue serial")


def demonstrate(output):
    target = output / "rescue.json"
    if target.exists() or target.is_symlink():
        raise FileExistsError("expected fresh evidence")
    kernels = list(Path("/boot").glob("vmlinuz-*"))
    if len(kernels) != 1 or not kernels[0].is_file() or kernels[0].is_symlink():
        raise ValueError("expected one container kernel")
    kernel = kernels[0]
    with tempfile.TemporaryDirectory(dir="/tmp") as scratch:
        archive = build_initrd(Path(scratch))
        boot(command(kernel, archive))
        report = {
            "target": "q35-x86_64-tcg",
            "boot": "direct-kernel-busybox-initramfs",
            "kernel_sha256": hashlib.sha256(kernel.read_bytes()).hexdigest(),
            "initrd_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "attached_disks": 0,
            "marker": MARKER,
            "exit_code": 0,
            "physical_activation": "blocked",
            "physical_hardware": "not_run",
        }
    with target.open("xb") as stream:
        stream.write((json.dumps(report, sort_keys=True) + "\n").encode("ascii"))


if __name__ == "__main__":
    if (sys.argv[1:] != ["/out/evidence"] or sys.platform != "linux"
            or os.geteuid() == 0 or os.uname().machine != "x86_64"):
        sys.exit("expected unprivileged Linux x86_64 builder and /out/evidence")
    try:
        demonstrate(Path(sys.argv[1]))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"PC rescue failed ({type(error).__name__})")
