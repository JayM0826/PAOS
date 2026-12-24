"""Desktop meter on a single premarked QEMU disk.
桌面内存应用，仅使用一块预标记的 QEMU 虚拟盘。
"""
from contextlib import contextmanager
import os
from pathlib import Path
import signal
import stat
import sys

from . import app_manifest, app_registry, app_runtime, core_guest, journal, meter_store, recovery_guest


_DISK = Path("/dev/vda")
_BLOCK = Path("/sys/block/vda")


def _require(ok):
    if not ok:
        raise ValueError("meter guest denied")


def _identity(shared=False, intelligence=False):
    # PID 1 checks the privileged SMBIOS serial before dropping privileges.
    # PID 1 在降权前检查仅特权用户可读的 SMBIOS 序列号。
    _require(type(shared) is bool and type(intelligence) is bool and (not intelligence or shared))
    profile = "PAOS_AI" if intelligence else "PAOS_SHARED" if shared else "PAOS_METER"
    _require(sys.platform == "linux" and os.geteuid() == os.getegid() == 1101
             and os.environ.get(profile) in (("1", "270", "280", "290") if intelligence else ("1",))
             and os.environ.keys() & {"PAOS_AI", "PAOS_SHARED", "PAOS_METER"} == {profile}
             and ("PAOS_SHARED_CUT" not in os.environ
                  or profile == "PAOS_SHARED" and os.environ["PAOS_SHARED_CUT"] == "1")
             and "PAOS_LOCAL_DISK" not in os.environ and "PAOS_RECOVERY" not in os.environ)
    state = core_guest._STATE.lstat()
    _require(state.st_mode == stat.S_IFDIR | 0o700 and state.st_uid == 1101)


def _admit():
    serial = b"paos-shared-250" if os.environ.get("PAOS_SHARED") == "1" else b"paos-meter-245"
    if os.environ.get("PAOS_AI") == "1":
        serial = b"paos-ai-260"
    elif os.environ.get("PAOS_AI") == "290":
        serial = b"paos-ai-290"
    elif os.environ.get("PAOS_AI") == "280":
        serial = b"paos-ai-280"
    elif os.environ.get("PAOS_AI") == "270":
        serial = b"paos-ai-270"
    _require(Path("/standalone-init").is_file() and Path("/role").read_bytes() == b"desktop\n"
             and Path("/sys/class/dmi/id/sys_vendor").read_bytes() == b"QEMU\n")
    if os.environ.get("PAOS_HOME") == "1":
        serial = b"paos-home"
    info = _DISK.lstat()
    _require(info.st_mode == stat.S_IFBLK | 0o600 and info.st_uid == info.st_gid == 1101
             and list(_BLOCK.parent.glob("vd*")) == [_BLOCK]
             and (_BLOCK / "device/device").read_bytes() == b"0x0002\n"
             and (_BLOCK / "serial").read_bytes() in (serial, serial + b"\n")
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
def _journal(shared=False, intelligence=False):
    """Keep the volume exclusive until desktop shutdown. / 独占虚拟盘直至桌面退出。"""
    if "PAOS_HOME" in os.environ:
        _require(shared and intelligence and os.environ["PAOS_HOME"] == "1"
                 and os.geteuid() == os.getegid() == 1101
                 and not os.environ.keys() & {"PAOS_METER", "PAOS_SHARED", "PAOS_AI",
                                               "PAOS_SHARED_CUT", "PAOS_LOCAL_DISK", "PAOS_RECOVERY"})
        raw, pin = recovery_guest._METER, recovery_guest._PIN
    else:
        _identity(shared, intelligence)
        raw = core_guest._read("app", app_manifest.MAX_BYTES)
        pin = core_guest._read("pin", 64).decode("ascii")
    _verify(raw, pin)
    info = _admit()
    fd = os.open(_DISK, os.O_RDWR | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        _require(os.path.samestat(info, os.fstat(fd)) and os.lseek(fd, 0, os.SEEK_END) == journal.SIZE)
        _require(os.pread(fd, len(journal._HEADER), 0) == journal._HEADER)
        yield fd, raw, pin
    finally:
        os.close(fd)


@contextmanager
def open_meter():
    with _journal() as (fd, raw, pin):
        yield meter_store.Store(fd, raw, pin, _run)


def _cut(stage):
    # Wait for the host to remove power before publication.
    # 发布前等待宿主断电。
    if stage == "prepared":
        print("PAOS_SHARED_CUT prepared", flush=True)
        while True:
            signal.pause()


@contextmanager
def _volatile():
    fd = os.memfd_create("paos-home", os.MFD_CLOEXEC)
    try:
        _require(os.pwrite(fd, journal.blank(), 0) == journal.SIZE)
        yield fd, recovery_guest._METER, recovery_guest._PIN
    finally:
        os.close(fd)


@contextmanager
def open_shared(*, intelligence=False, volatile=False):
    from ..standalone.disk import _Folder
    from .shared_store import Pages

    class Files(_Folder):
        def folder(self, name):
            _require(type(name) is str and name == "work")
            return _Folder(self._pages, name)

    class HomeFiles(Files):
        home = True

        def folder(self, name):
            _require(self._name == "root" and name == "work")
            return HomeFiles(self._pages, name)

    with (_volatile() if volatile else _journal(shared=True, intelligence=intelligence)) as (fd, raw, pin):
        if volatile or "PAOS_HOME" in os.environ or os.environ.get("PAOS_AI") == "290":
            from . import task_store
            if volatile or "PAOS_HOME" in os.environ or task_store.is_home(fd):
                pages = task_store.Pages(fd, raw, pin, _run)
                yield HomeFiles(pages, "root"), pages.meter
                return
        hook = _cut if "PAOS_SHARED_CUT" in os.environ else lambda stage: None
        pages = Pages(fd, raw, pin, _run, hook=hook, intelligence=intelligence,
                      extended=os.environ.get("PAOS_AI") in ("280", "290"),
                      events=os.environ.get("PAOS_AI") == "290")
        yield Files(pages, "root"), pages.meter
