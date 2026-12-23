"""Offline desktop meter on a single premarked QEMU disk.
离线桌面内存应用，仅使用一块预标记的 QEMU 虚拟盘。
"""
from contextlib import contextmanager
import os
from pathlib import Path
import stat
import sys

from . import app_manifest, app_registry, app_runtime, core_guest, journal, meter_store, recovery_guest


_DISK = Path("/dev/vda")
_BLOCK = Path("/sys/block/vda")


def _require(ok):
    if not ok:
        raise ValueError("meter guest denied")


def _identity():
    # PID 1 checks the privileged SMBIOS serial before dropping privileges.
    # PID 1 在降权前检查仅特权用户可读的 SMBIOS 序列号。
    _require(sys.platform == "linux" and os.geteuid() == os.getegid() == 1101
             and os.environ.get("PAOS_METER") == "1"
             and "PAOS_LOCAL_DISK" not in os.environ and "PAOS_RECOVERY" not in os.environ)
    state = core_guest._STATE.lstat()
    _require(state.st_mode == stat.S_IFDIR | 0o700 and state.st_uid == 1101)


def _admit():
    _require(Path("/standalone-init").is_file() and Path("/role").read_bytes() == b"desktop\n"
             and Path("/sys/class/dmi/id/sys_vendor").read_bytes() == b"QEMU\n")
    info = _DISK.lstat()
    _require(info.st_mode == stat.S_IFBLK | 0o600 and info.st_uid == info.st_gid == 1101
             and list(_BLOCK.parent.glob("vd*")) == [_BLOCK]
             and (_BLOCK / "device/device").read_bytes() == b"0x0002\n"
             and (_BLOCK / "serial").read_bytes() in (b"paos-meter-245", b"paos-meter-245\n")
             and (_BLOCK / "size").read_bytes() == b"2048\n"
             and (_BLOCK / "ro").read_bytes() == b"0\n"
             and (_BLOCK / "dev").read_bytes() ==
             f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}\n".encode("ascii"))
    return info


def _verify(raw, pin):
    manifest = app_manifest.parse(raw, pin)
    _require(raw == recovery_guest._METER and pin == recovery_guest._PIN)
    return manifest


def _run(raw, pin):
    manifest = _verify(raw, pin)
    root = core_guest._STATE / "meter-registry"
    root.mkdir(mode=0o700)
    try:
        app_registry.install(root, raw, pin)
        try:
            with app_registry.leased(root, pin) as (installed, lease):
                _require(type(installed) is bytes and installed == raw)
                result = app_runtime.run(installed, pin, lease_fd=lease)
            core_guest._receipt(result, manifest)
            _require(result["value"] <= 1536)
            return result["value"]
        finally:
            app_registry.uninstall(root, pin)
    finally:
        root.rmdir()


@contextmanager
def open_meter():
    """Keep the volume exclusive until desktop shutdown. / 独占虚拟盘直至桌面退出。"""
    _identity()
    raw = core_guest._read("app", app_manifest.MAX_BYTES)
    pin = core_guest._read("pin", 64).decode("ascii")
    _verify(raw, pin)
    info = _admit()
    fd = os.open(_DISK, os.O_RDWR | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        _require(os.path.samestat(info, os.fstat(fd)) and os.lseek(fd, 0, os.SEEK_END) == journal.SIZE)
        _require(os.pread(fd, len(journal._HEADER), 0) == journal._HEADER)
        yield meter_store.Store(fd, raw, pin, _run)
    finally:
        os.close(fd)
