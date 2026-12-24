"""Dedicated agent volume. Checksums detect damage, not hostile image rollback.
智能服务独立卷。摘要用于检测损坏，无法防止恶意回滚整个镜像。
"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import struct
from threading import Lock


SIZE = 1 << 20
_PAGE = 4096
_SLOT = SIZE // 2 - _PAGE
_META = struct.Struct(">QI")
MAX_BYTES = _SLOT - _META.size
_HEADER = b"PAOS-AGENT-V1\n".ljust(_PAGE, b"\0")
_PENDING = b"PAOS-AGENT-PENDING\n".ljust(_PAGE, b"\0")
_DISK = Path("/dev/vda")


def _require(ok):
    if not ok:
        raise ValueError("agent volume rejected")


def _encode(obj):
    # Do not coerce keys, tuples or numeric strings. / 禁止隐式转换键、元组或数字字符串。
    def check(value, depth):
        _require(depth <= 64)
        if type(value) is dict:
            for key, item in value.items():
                _require(type(key) is str)
                check(item, depth + 1)
        elif type(value) is list:
            for item in value:
                check(item, depth + 1)
        else:
            _require(value is None or type(value) in (bool, str, int))

    _require(type(obj) is dict)
    check(obj, 0)
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    _require(len(data) <= MAX_BYTES)
    return data


def _slot(generation, data):
    return (_META.pack(generation, len(data)) + data).ljust(_SLOT, b"\0")


def _manifest(generation, slots):
    payload = generation.to_bytes(8, "big") + b"".join(sha256(s).digest() for s in slots)
    return (payload + sha256(payload).digest()).ljust(_PAGE, b"\0")


def blank():
    """Build a new image only. Never initialize a device. / 只生成新镜像，不初始化设备。"""
    slots = [_slot(0, b"{}"), bytes(_SLOT)]
    return _HEADER + _manifest(0, slots) + b"".join(slots)


def _read(fd):
    raw = os.pread(fd, SIZE + 1, 0)
    _require(len(raw) == SIZE and raw.startswith(_HEADER))
    head = raw[_PAGE:2 * _PAGE]
    generation = int.from_bytes(head[:8], "big")
    slots = [raw[2 * _PAGE:-_SLOT], raw[-_SLOT:]]
    _require(head == _manifest(generation, slots))
    for index, slot in enumerate(slots):
        expected = generation if index == generation % 2 else generation - 1
        if expected < 0:
            _require(slot == bytes(_SLOT))
            continue
        number, length = _META.unpack_from(slot)
        _require(number == expected and 0 < length <= MAX_BYTES)
        data = slot[_META.size:_META.size + length]
        try:
            obj = json.loads(data.decode())
        except RecursionError:
            raise ValueError("agent volume nesting rejected") from None
        _require(data == _encode(obj) and slot == _slot(number, data))
        # Empty means factory state only. / 空对象只代表出厂状态。
        _require((number == 0) == (data == b"{}"))
        if number == generation:
            current = obj
    return generation, head, slots, current


def _admit(path, info):
    if stat.S_ISREG(info.st_mode):
        _require(path != _DISK and info.st_size == SIZE and info.st_nlink == 1)
        return
    block = Path("/sys/block/vda")
    _require(path == _DISK and stat.S_ISBLK(info.st_mode)
             and Path("/sys/class/dmi/id/sys_vendor").read_bytes() == b"QEMU\n"
             and (block / "serial").read_bytes() in (b"paos-agent", b"paos-agent\n")
             and (block / "device/device").read_bytes() == b"0x0002\n"
             and (block / "size").read_bytes() == b"2048\n"
             and (block / "ro").read_bytes() == b"0\n"
             and (block / "dev").read_bytes() ==
             f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}\n".encode())


def _write(fd, offset, data):
    if os.pwrite(fd, data, offset) != len(data):
        raise OSError("short agent volume write")
    os.fsync(fd)
    if os.pread(fd, len(data), offset) != data:
        raise OSError("agent volume verification failed")


class Store:
    """Hold one exclusive lease through read, decision and publication.
    读取、决策和发布全程持有独占锁。
    """
    def __init__(self, path, hook=lambda stage: None):
        _require(callable(hook))
        self._path = Path(path)
        self._hook = hook
        self._fd = None
        self._lock = Lock()

    def __enter__(self):
        import fcntl

        _require(self._fd is None)
        info = self._path.lstat()
        _admit(self._path, info)
        fd = os.open(self._path, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_EXCL)
        try:
            _require(os.path.samestat(info, os.fstat(fd)))
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._head = _read(fd)[1]
        except BaseException:
            os.close(fd)
            raise
        self._fd = fd
        self._pid = os.getpid()
        return self

    def __exit__(self, *exc):
        fd, self._fd = self._fd, None
        os.close(fd)

    def _current(self):
        _require(self._head is not None)
        head, self._head = self._head, None
        info = self._path.lstat()
        _require(os.path.samestat(info, os.fstat(self._fd)))
        _admit(self._path, info)
        generation, actual, slots, obj = _read(self._fd)
        _require(head == actual)
        self._head = head
        return generation, slots, obj

    @contextmanager
    def _exclusive(self):
        # A second thread or a callback shares this fd's flock.
        # 同一描述符上的线程和回调共享 flock，需另行排他。
        _require(self._fd is not None and self._pid == os.getpid())
        if not self._lock.acquire(blocking=False):
            raise BlockingIOError("agent volume busy")
        try:
            yield
        finally:
            self._lock.release()

    def load(self):
        with self._exclusive():
            return self._current()[2]

    def save(self, obj):
        with self._exclusive():
            _require(type(obj) is dict and obj)
            self._publish(_encode(obj))

    def _publish(self, data):
        generation, slots, _ = self._current()
        _require(generation < (1 << 64) - 1)
        generation += 1
        index = generation % 2
        slots[index] = _slot(generation, data)
        head = _manifest(generation, slots)
        # A pending or damaged manifest must never authorize an older snapshot.
        # 待定或损坏的发布页不能授权回退至旧快照。失败后须关闭并重新检查。
        self._head = None
        _write(self._fd, _PAGE, _PENDING)
        _write(self._fd, 2 * _PAGE + index * _SLOT, slots[index])
        self._hook("prepared")
        _write(self._fd, _PAGE, head)
        _require(_read(self._fd)[1] == head)
        self._hook("committed")
        self._head = head
