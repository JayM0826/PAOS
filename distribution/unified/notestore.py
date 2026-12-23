"""Explicit desktop note saves. / 桌面便签的主动保存。"""
from contextlib import contextmanager
import errno
from hashlib import sha256
import json
import os
import re
import stat

from . import notes, reports


MAX_BYTES = 1024
_NAME = "notes.json"
_NEXT = ".notes.next"


class StoreError(RuntimeError):
    """Unavailable, invalid or uncertain storage. / 存储不可用、无效或状态未决。"""


def _require(ok):
    if not ok:
        raise StoreError("notes rejected")


@contextmanager
def _guard():
    try:
        yield
    except (reports.ReportError, OSError, TypeError, KeyError, ValueError,
            RecursionError, OverflowError):
        raise StoreError("notes unavailable") from None


def _identity(domain, enrollment, device_id):
    _require(all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v)
                 for v in (domain, enrollment))
             and type(device_id) is str and re.fullmatch("[0-9a-f]{16}", device_id))
    return domain, enrollment, device_id


def _snapshot(slots, domain, enrollment, device_id):
    _require(type(slots) is list and len(slots) == notes.SLOTS)
    for text in slots:
        notes._validate_text(text)
    data = dict(version=1, app="notes", domain=domain, enrollment=enrollment,
                device=device_id, slots=slots)
    # Corruption detection only. / 仅用于检测意外损坏。
    data["sha256"] = sha256(reports._json(data)).hexdigest()
    raw = reports._json(data) + b"\n"
    _require(len(raw) <= MAX_BYTES)
    return raw


def verify(raw, domain, enrollment, device_id):
    """Rebuild from the expected identity and validated slots. / 按预期身份与合法槽内容重建。"""
    with _guard():
        _require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES)
        slots = json.loads(raw.decode("utf-8"))["slots"]
        _require(raw == _snapshot(slots, *_identity(domain, enrollment, device_id)))
        return tuple(slots)


def _read_file(directory, name):
    info = os.stat(name, dir_fd=directory, follow_symlinks=False)
    _require(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1
             and info.st_uid == reports.UID and info.st_gid == reports.GID
             and 0 < info.st_size <= MAX_BYTES)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY,
                 dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        _require(info == os.fstat(fd))
        raw = stream.read(MAX_BYTES + 1)
        _require(len(raw) == info.st_size)
        return raw


def _load(directory, identity):
    found = False
    with os.scandir(directory) as entries:
        for entry in entries:
            _require(entry.name in (_NAME, "reports.json"))
            if entry.name == _NAME:
                found = True
    if not found:
        return ("",) * notes.SLOTS
    return verify(_read_file(directory, _NAME), *identity)


def _prepare(directory, raw):
    # Only remove our own failed preparation. Never adopt a leftover stage.
    # 仅清理本次准备失败的文件，绝不接管已有临时文件。
    fd = os.open(_NEXT, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            _require(stream.write(raw) == len(raw))
            stream.flush()
            os.fsync(fd)
        _require(_read_file(directory, _NEXT) == raw)
    except (OSError, StoreError):
        os.unlink(_NEXT, dir_fd=directory)
        os.fsync(directory)
        raise


class NotesStore:
    def __init__(self, device):
        self._identity = _identity(getattr(device, "domain", None),
                                   getattr(device, "enrollment", None),
                                   getattr(device, "device", None))
        self._uncertain = False

    def load(self):
        _require(not self._uncertain)
        with _guard(), reports._directory() as directory:
            return _load(directory, self._identity)

    def save(self, slot, text):
        _require(not self._uncertain and type(slot) is int and 1 <= slot <= notes.SLOTS)
        with _guard(), reports._directory() as directory:
            notes._validate_text(text)
            slots = list(_load(directory, self._identity))
            slots[slot - 1] = text
            _prepare(directory, _snapshot(slots, *self._identity))
            # From replace onward, require a fresh open if publication fails.
            # 从替换开始若发布失败，须重新打开核验。
            self._uncertain = True
            try:
                os.replace(_NEXT, _NAME, src_dir_fd=directory, dst_dir_fd=directory)
            except OSError as error:
                # Linux rejected the rename for space. Other failures keep the stage.
                # Linux 因空间不足拒绝替换，其他失败保留临时文件。
                if error.errno in (errno.ENOSPC, errno.EDQUOT):
                    os.unlink(_NEXT, dir_fd=directory)
                    os.fsync(directory)
                    self._uncertain = False
                raise
            os.fsync(directory)
        self._uncertain = False
