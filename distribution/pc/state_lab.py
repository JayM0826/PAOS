"""Two isolated guest boots on one disposable state volume. / 临时状态卷跨启动验收。"""
import hashlib
import json
import os
from pathlib import Path
import select
import stat
import subprocess
import sys
import tempfile
import time


DISK_BYTES = 64 * 1024 * 1024
MARKERS = ("PAOS STATE COMMITTED 1 1 1", "PAOS STATE REPLAY 1 1 1 REVOKED")
DISK = "state.fat"


def report(kernel_sha256, initrd_sha256):
    return dict(scope="isolated-emulation", boot="direct-kernel",
                kernel_sha256=kernel_sha256, initrd_sha256=initrd_sha256,
                disk_bytes=DISK_BYTES, filesystem="FAT32", boots=list(MARKERS),
                exit_codes=[0, 0], physical="not_run")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def digest(path):
    info = path.lstat()
    require(path.is_absolute() and path.resolve() == path and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1 and info.st_size > 0, "invalid lab file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def volume(tmp, opened):
    # Always compare with the still-open, exclusively created inode.
    disk = tmp / DISK
    info = disk.lstat()
    require(os.path.samestat(os.fstat(opened.fileno()), info) and info.st_size == DISK_BYTES
            and stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "state volume replaced")
    opened.seek(0)
    sector = opened.read(512)
    require(sector[71:82] == b"PAOSLAB    " and sector[82:90] == b"FAT32   "
            and sector[510:] == b"\x55\xaa", "unexpected state volume format")
    return digest(disk)


def command(kernel, initrd, phase):
    require(type(phase) is int and phase in (1, 2), "invalid lab boot number")
    # No caller-supplied writable path. QEMU resolves this one filename in
    # the private working directory. This boot cannot qualify the Live USB.
    return [
        "qemu-system-x86_64", "-no-user-config", "-nodefaults",
        "-machine", "q35", "-accel", "tcg", "-m", "1536", "-no-reboot",
        "-nic", "none", "-monitor", "none", "-display", "none", "-serial", "stdio",
        "-device", "qemu-xhci,id=xhci",
        "-drive", f"if=none,id=state,format=raw,cache=writethrough,file={DISK}",
        "-device", "usb-storage,bus=xhci.0,drive=state,removable=on,serial=PAOS-STATE-FIXTURE",
        "-kernel", str(kernel), "-initrd", str(initrd),
        "-append", f"rdinit=/lab-init console=ttyS0 panic=-1 quiet loglevel=0 paos_lab={phase}",
    ]


def verify_exit(serial, status, phase):
    require(type(phase) is int and phase in (1, 2), "invalid lab boot number")
    for stage in "dev proc sys args machine driver disk usb volume mount owner guest sync unmount".split():
        if serial.replace(b"\r\n", b"\n") == f"PAOS STATE FAILED {stage}\n".encode("ascii"):
            raise RuntimeError(f"state lab boot {phase} failed at {stage}")
    marker = MARKERS[phase - 1].encode("ascii")
    require(type(status) is int and status == 0 and serial in (marker + b"\n", marker + b"\r\n"),
            f"invalid state lab boot {phase}")


def _boot(tmp, kernel, initrd, phase):
    serial = bytearray()
    deadline = time.monotonic() + 180
    with subprocess.Popen(command(kernel, initrd, phase), cwd=tmp, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as vm:
        try:
            while True:
                remaining = deadline - time.monotonic()
                require(remaining > 0 and select.select([vm.stdout], [], [], remaining)[0],
                        "state lab timeout")
                chunk = os.read(vm.stdout.fileno(), 128)
                if not chunk:
                    break
                serial.extend(chunk)
                require(len(serial) <= 128, "excess state lab output")
            verify_exit(serial, vm.wait(timeout=max(0, deadline - time.monotonic())), phase)
        finally:
            if vm.poll() is None:
                vm.kill()


def _exercise(tmp, kernel, initrd):
    require(initrd.is_relative_to(tmp), "expected private initrd")
    inputs = digest(kernel), digest(initrd)
    with (tmp / DISK).open("x+b", buffering=0) as opened:
        opened.truncate(DISK_BYTES)
        subprocess.run(["mkfs.fat", "-F", "32", "-n", "PAOSLAB", DISK], cwd=tmp,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True, timeout=30)
        previous = volume(tmp, opened)
        for phase in (1, 2):
            require(volume(tmp, opened) == previous, "state changed between boots")
            _boot(tmp, kernel, initrd, phase)
            current = volume(tmp, opened)
            require(current != previous, "missing persistent state update")
            require(inputs == (digest(kernel), digest(initrd)), "state lab boot inputs changed")
            previous = current
    return report(*inputs)


def run(out, evidence):
    if __package__:
        from . import state_pack
    else:
        import state_pack
    require(sys.platform == "linux" and os.geteuid() != 0 and out == Path("/out")
            and evidence == out / "evidence" and evidence.resolve() == evidence,
            "expected the unprivileged offline builder")
    target = evidence / "state-lab.json"
    require(not os.path.lexists(target), "existing state lab evidence")
    with tempfile.TemporaryDirectory(prefix="paos-state-", dir="/tmp") as folder:
        tmp = Path(folder)
        info = tmp.lstat()
        require(tmp.resolve() == tmp and info.st_uid == os.geteuid()
                and stat.S_IMODE(info.st_mode) == 0o700, "expected private lab directory")
        initrd = state_pack.pack(out, tmp)
        result = _exercise(tmp, out / "esp/boot/vmlinuz", initrd)
    with target.open("x", encoding="ascii") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
