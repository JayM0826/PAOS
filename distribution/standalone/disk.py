"""One premarked QEMU data disk. Never mount or initialize a device.
仅使用预标记的 QEMU 数据盘。禁止挂载或初始化设备。
"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

from ..unified import documents, notes


SERIAL = "paos-local-141"
SIZE = 1 << 20
_PAGE = 4096
_HEADER = b"PAOS-LOCAL-141\n".ljust(_PAGE, b"\0")


class DiskError(RuntimeError):
    """Unavailable lab disk. / 实验盘不可用。"""


def _require(condition):
    if not condition:
        raise DiskError("local disk rejected")


def encode(files):
    """Canonical lab fixture, with accidental corruption detection only.
    规范实验镜像，摘要仅用于检测意外损坏。
    """
    _require(type(files) is dict and len(files) <= documents.MAX_FILES)
    for name, text in files.items():
        _require(type(name) is str and documents._valid(name))
        try:
            notes._validate_text(text)
        except ValueError:
            raise DiskError("invalid document") from None
    data = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("ascii")
    _require(len(data) + 32 <= _PAGE)
    return (_HEADER + sha256(data).digest() + data).ljust(SIZE, b"\0")


def seed():
    return encode({})


def decode(raw):
    _require(type(raw) is bytes and len(raw) == SIZE and raw.startswith(_HEADER))
    data = raw[_PAGE+32:2*_PAGE].rstrip(b"\0")
    _require(sha256(data).digest() == raw[_PAGE:_PAGE+32])
    try:
        files = json.loads(data.decode("ascii"))
    except (ValueError, RecursionError):
        raise DiskError("invalid local data") from None
    _require(encode(files) == raw)
    return files


class _Store:
    def __init__(self, fd):
        self._fd = fd
        self._image = os.pread(fd, SIZE, 0)
        decode(self._image)

    def load(self):
        _require(self._image is not None)
        return decode(self._image)

    def _commit(self, files):
        new = encode(files)
        old, self._image = self._image, None
        # A torn or ambiguous write blocks this session. Never repair or retry.
        # 发生短写或结果未决时封锁本次会话，不修复、不重试。
        try:
            _require(old is not None and os.pread(self._fd, SIZE, 0) == old)
            _require(os.pwrite(self._fd, new[_PAGE:2*_PAGE], _PAGE) == _PAGE)
            os.fsync(self._fd)
            _require(os.pread(self._fd, SIZE, 0) == new)
        except OSError:
            raise DiskError("local write failed") from None
        self._image = new

    def save(self, name, text):
        files = self.load()
        _require(type(name) is str)
        files[name] = text
        self._commit(files)

    def rename(self, old, new):
        files = self.load()
        _require(type(old) is str and type(new) is str and old in files and new not in files)
        files[new] = files.pop(old)
        self._commit(files)

    def remove(self, name):
        files = self.load()
        _require(type(name) is str and name in files)
        del files[name]
        self._commit(files)


def _admit():
    """Guest entry only. No caller-supplied path. / 仅来宾入口，不接收外部路径。"""
    _require(os.geteuid() == os.getegid() == 1101 and os.environ.get("PAOS_LOCAL_DISK") == "1"
             and Path("/standalone-init").is_file() and Path("/role").read_bytes() == b"desktop\n"
             and Path("/sys/class/dmi/id/sys_vendor").read_bytes() == b"QEMU\n")
    dev = Path("/dev/vda")
    block = Path("/sys/block/vda")
    info = dev.lstat()
    _require(info.st_mode == stat.S_IFBLK | 0o600 and info.st_uid == info.st_gid == 1101
             and list(block.parent.glob("vd*")) == [block]
             and (block / "device/device").read_bytes() == b"0x0002\n"
             and (block / "serial").read_bytes() in (SERIAL.encode(), (SERIAL + "\n").encode())
             and (block / "size").read_bytes() == b"2048\n" and (block / "ro").read_bytes() == b"0\n"
             and (block / "dev").read_text() == f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}\n")
    return dev, info


@contextmanager
def volume():
    dev, info = _admit()
    fd = os.open(dev, os.O_RDWR | os.O_NOFOLLOW | os.O_EXCL | os.O_CLOEXEC)
    try:
        _require(os.path.samestat(info, os.fstat(fd)) and os.lseek(fd, 0, os.SEEK_END) == SIZE)
        yield _Store(fd)
    finally:
        try:
            os.close(fd)
        except OSError:
            # A disk close error must not become a recoverable Core shutdown warning.
            # 磁盘关闭失败不得降级为可忽略的核心退出告警。
            raise DiskError("local disk close failed") from None
