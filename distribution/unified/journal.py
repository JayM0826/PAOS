"""Two-slot journal for an already selected private virtual disk descriptor.
双槽日志仅操作调用方已选定的私有虚拟盘描述符。摘要检测意外损坏，不证明来源。
"""
from contextlib import contextmanager
from hashlib import sha256
import os
import stat
import struct
import threading


SIZE = 1 << 20
MAX_BYTES = 1 << 16
_PAGE = 4096
_HEADER = b"PAOS-JOURNAL-V1\n".ljust(_PAGE, b"\0")
_SLOT = _PAGE + MAX_BYTES
_WATER = _PAGE + 2 * _SLOT
_END = _WATER + _PAGE
_META = struct.Struct(">QI32s")
_guard = threading.Lock()
_busy = set()


def _require(condition):
    if not condition:
        raise ValueError("journal rejected")


def _marker(generation, data):
    meta = _META.pack(generation, len(data), sha256(data).digest())
    return meta.ljust(_PAGE - 33, b"\0") + sha256(meta).digest() + b"\xa5"


def _water(generation):
    prefix = generation.to_bytes(8, "big")
    return (prefix + sha256(b"high-water-v1" + prefix).digest()).ljust(_PAGE, b"\0")


def blank() -> bytes:
    """Create image bytes only. Generation zero is itself committed.
    仅生成镜像字节，初始零代也有有效提交标记。
    """
    initial = (_HEADER + _marker(0, b"")).ljust(_WATER, b"\0")
    return (initial + _water(0)).ljust(SIZE, b"\0")


@contextmanager
def _locked(fd):
    import fcntl

    _require(type(fd) is int and fd >= 0)
    info = os.fstat(fd)
    _require(stat.S_ISREG(info.st_mode) or stat.S_ISBLK(info.st_mode))
    _require(not fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_APPEND)
    # flock alone does not exclude a reentrant caller using dup(fd).
    # 同一打开文件描述的副本可重复取得 flock，进程内另行互斥。
    key = (info.st_dev, info.st_ino)
    with _guard:
        if key in _busy:
            raise BlockingIOError("journal busy")
        _busy.add(key)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        with _guard:
            _busy.remove(key)


def _current(fd):
    image = os.pread(fd, SIZE + 1, 0)
    _require(len(image) == SIZE and image.startswith(_HEADER))
    _require(image.count(b"\0", _END) == SIZE - _END)
    water = int.from_bytes(image[_WATER:_WATER + 8], "big")
    _require(image[_WATER:_END] == _water(water))
    valid = []
    for slot in range(2):
        start = _PAGE + slot * _SLOT
        marker = image[start:start + _PAGE]
        # A torn marker is ambiguous. Only a fully cleared marker is absent.
        # 撕裂标记状态未决，仅全零标记视为未发布。
        if marker == bytes(_PAGE):
            continue
        generation, length, _ = _META.unpack_from(marker)
        _require(generation % 2 == slot and length <= MAX_BYTES and (generation == 0) == (length == 0))
        page = image[start + _PAGE:start + _SLOT]
        data = page[:length]
        _require(marker == _marker(generation, data) and page == data.ljust(MAX_BYTES, b"\0"))
        valid.append((generation, data))
    valid.sort()
    _require(valid and (len(valid) == 1 or valid[0][0] + 1 == valid[1][0]))
    # A crash between publication and high-water sync can leave both intact.
    # 发布与高水位同步间中断时，新旧两槽均应完整。
    latest = valid[-1][0]
    _require(water == latest or (water + 1 == latest and len(valid) == 2))
    return valid[-1], water


def read(fd) -> tuple[int, bytes]:
    with _locked(fd):
        return _current(fd)[0]


def _write(fd, offset, block):
    if os.pwrite(fd, block, offset) != len(block):
        raise OSError("short journal write")
    os.fsync(fd)
    if os.pread(fd, len(block), offset) != block:
        raise OSError("journal verification failed")


def commit(fd, expected: int, data: bytes, hook=lambda stage: None) -> int:
    """After any failure inspect the disk again before deciding what to do.
    失败后需重新读取并判断提交结果，不自动重放。
    """
    _require(type(expected) is int and 0 <= expected < (1 << 64) - 1)
    _require(type(data) is bytes and 1 <= len(data) <= MAX_BYTES and callable(hook))
    with _locked(fd):
        (current, _), water = _current(fd)
        _require(current == expected)
        if water != current:
            _write(fd, _WATER, _water(current))
        generation = expected + 1
        start = _PAGE + generation % 2 * _SLOT
        _write(fd, start, bytes(_PAGE))
        _write(fd, start + _PAGE, data.ljust(MAX_BYTES, b"\0"))
        hook("prepared")
        _write(fd, start, _marker(generation, data))
        _write(fd, _WATER, _water(generation))
        hook("committed")
        return generation
