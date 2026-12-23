"""One offline manifest in a trusted private Linux directory. Pins are never stored.
可信 Linux 私有目录仅存一份离线声明。每次操作均由调用方独立提供审核摘要。
"""
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
import stat
import sys

from . import app_manifest


_NAME = "app.json"
_LIMIT = app_manifest.MAX_BYTES


def _require(ok):
    if not ok:
        raise ValueError("app registry denied")


@contextmanager
def _directory(root):
    _require(sys.platform == "linux" and isinstance(root, Path) and ".." not in root.parts)
    import fcntl

    # Traverse by descriptor so O_NOFOLLOW covers every component.
    # 逐层打开目录，使禁止跟随链接的限制覆盖整个路径。
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        fd = None
        for part in root.parts or (".",):
            fd = os.open(part, flags, dir_fd=fd)
            stack.callback(os.close, fd)
        info = os.fstat(fd)
        _require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFDIR | 0o700)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd


def _check(info):
    _require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid()
             and info.st_nlink == 1 and 0 < info.st_size <= _LIMIT)


def _read(directory, pin):
    info = os.stat(_NAME, dir_fd=directory, follow_symlinks=False)
    _check(info)
    fd = os.open(_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY, dir_fd=directory)
    try:
        _require(os.path.samestat(info, os.fstat(fd)))
        raw = os.pread(fd, _LIMIT + 1, 0)
        _require(len(raw) == info.st_size)
        app_manifest.parse(raw, pin)
        current = os.stat(_NAME, dir_fd=directory, follow_symlinks=False)
        _require(os.path.samestat(info, current) and info.st_ctime_ns == current.st_ctime_ns)
        return raw
    finally:
        os.close(fd)


def install(root: Path, raw: bytes, pin: str) -> None:
    """Publish once without replacement. A final sync error leaves durability uncertain.
    原子发布且不覆盖。最后同步报错时，持久化结果未决。
    """
    app_manifest.parse(raw, pin)
    with _directory(root) as directory:
        # A failed or interrupted preparation leaves no named staging file.
        # 匿名文件准备失败或中断时不会遗留临时文件名。
        fd = os.open(".", os.O_TMPFILE | os.O_RDWR, 0o600, dir_fd=directory)
        try:
            os.fchmod(fd, 0o600)
            _require(os.write(fd, raw) == len(raw))
            os.fsync(fd)
            _require(os.pread(fd, _LIMIT + 1, 0) == raw)
            os.link(f"/proc/self/fd/{fd}", _NAME, dst_dir_fd=directory, follow_symlinks=True)
            os.fsync(directory)
        finally:
            os.close(fd)


@contextmanager
def leased(root: Path, pin: str):
    """Keep the registry locked throughout execution. / 执行期间独占登记目录。"""
    with _directory(root) as directory:
        yield _read(directory, pin), directory


def load(root: Path, pin: str) -> bytes:
    """Return only revalidated bytes. / 仅返回复验通过的原始字节。"""
    with leased(root, pin) as (raw, _):
        return raw


def uninstall(root: Path, pin: str) -> None:
    """Remove only the reviewed manifest, keeping all user files.
    仅移除通过复验的声明，保留其他用户文件。
    """
    with _directory(root) as directory:
        _read(directory, pin)
        os.unlink(_NAME, dir_fd=directory)
        os.fsync(directory)
