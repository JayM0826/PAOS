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


def _digest(data, work):
    return sha256((b"work\0" if work else b"") + data).digest()


def _page(files, *, work=False):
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
    if work and not files:
        return bytes(_PAGE)
    data = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("ascii")
    _require(len(data) + 32 <= _PAGE)
    return (_digest(data, work) + data).ljust(_PAGE, b"\0")


def encode(files, *, work=None):
    # The old root stays byte-identical. Empty work uses the original zero padding.
    # 旧根目录字节不变，空 work 目录沿用原零填充。
    extra = _page({} if work is None else work, work=True)
    return (_HEADER + _page(files) + extra).ljust(SIZE, b"\0")


def seed():
    return encode({})


def _read_page(page, *, work=False):
    if work and page == bytes(_PAGE):
        return {}
    data = page[32:].rstrip(b"\0")
    _require(_digest(data, work) == page[:32])
    try:
        files = json.loads(data.decode("ascii"))
    except (ValueError, RecursionError):
        raise DiskError("invalid local data") from None
    _require(_page(files, work=work) == page)
    return files


def decode_folders(raw):
    _require(type(raw) is bytes and len(raw) == SIZE and raw.startswith(_HEADER)
             and raw.count(b"\0", 3*_PAGE) == SIZE - 3*_PAGE)
    return {"root": _read_page(raw[_PAGE:2*_PAGE]),
            "work": _read_page(raw[2*_PAGE:3*_PAGE], work=True)}


def decode(raw):
    """Legacy imports accept only the original single-directory evidence.
    旧导入流程仅接受原始单目录证据。
    """
    folders = decode_folders(raw)
    _require(not folders["work"])
    return folders["root"]


class _Pages:
    """Share freshness and uncertain-write state. / 共享版本与写入未决状态。"""

    def __init__(self, fd):
        self._fd = fd
        self._image = os.pread(fd, SIZE, 0)
        decode_folders(self._image)

    def load(self, folder):
        # A folder change or statistics request needs the current saved bytes.
        # 切换目录和统计前必须复核当前已保存内容。
        old, self._image = self._image, None
        try:
            _require(old is not None and os.pread(self._fd, SIZE, 0) == old)
        except OSError:
            raise DiskError("local read failed") from None
        self._image = old
        return decode_folders(old)[folder]

    def commit(self, folder, files):
        offset = {"root": _PAGE, "work": 2*_PAGE}[folder]
        page = _page(files, work=folder == "work")
        old, self._image = self._image, None
        # A torn or ambiguous write blocks this session. Never repair or retry.
        # 发生短写或结果未决时封锁本次会话，不修复、不重试。
        try:
            _require(old is not None and os.pread(self._fd, SIZE, 0) == old)
            new = old[:offset] + page + old[offset+_PAGE:]
            _require(os.pwrite(self._fd, page, offset) == _PAGE)
            os.fsync(self._fd)
            _require(os.pread(self._fd, SIZE, 0) == new)
        except OSError:
            raise DiskError("local write failed") from None
        self._image = new


class _Folder:
    def __init__(self, pages, name):
        self._pages = pages
        self._name = name

    def load(self):
        return self._pages.load(self._name)

    def _commit(self, files):
        self._pages.commit(self._name, files)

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


class _Store(_Folder):
    def __init__(self, fd):
        super().__init__(_Pages(fd), "root")

    def folder(self, name):
        _require(type(name) is str and name == "work")
        return _Folder(self._pages, "work")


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
