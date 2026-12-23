"""Bounded Full documents. Names are never paths. / Full 小文档，名称不作路径。"""
from contextlib import contextmanager
import errno
from hashlib import sha256
import json
import os
import re
import stat

from . import notes, reports


MAX_BYTES = 4096
MAX_FILES = 8
NAME_LIMIT = 12
_NAME = "files.json"
_NEXT = ".files.next"


class StoreError(RuntimeError):
    """Invalid operation or unavailable storage. / 操作无效或存储不可用。"""


def _require(ok):
    if not ok:
        raise StoreError("files rejected")


@contextmanager
def _guard():
    try:
        yield
    except (reports.ReportError, OSError, TypeError, KeyError, ValueError,
            RecursionError, OverflowError):
        raise StoreError("files unavailable") from None


def _identity(domain, enrollment, device):
    _require(all(type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
                 for value in (domain, enrollment))
             and type(device) is str and re.fullmatch("[0-9a-f]{16}", device))
    return domain, enrollment, device


def _name(name):
    _require(type(name) is str and 1 <= len(name) <= NAME_LIMIT and re.fullmatch("[a-z0-9]+", name))


def _snapshot(files, domain, enrollment, device):
    _require(type(files) is dict and len(files) <= MAX_FILES)
    for name, text in files.items():
        _name(name)
        notes._validate_text(text)
    data = dict(version=1, app="files", domain=domain, enrollment=enrollment,
                device=device, files=files)
    # Accidental corruption only. / 仅检测意外损坏。
    data["sha256"] = sha256(reports._json(data)).hexdigest()
    raw = reports._json(data) + b"\n"
    _require(len(raw) <= MAX_BYTES)
    return raw


def verify(raw, domain, enrollment, device):
    """Verify all logical documents against the active identity. / 以当前身份核验全部文档。"""
    with _guard():
        _require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES)
        files = json.loads(raw.decode("utf-8"))["files"]
        _require(raw == _snapshot(files, *_identity(domain, enrollment, device)))
        return files


def _load(directory, identity):
    entries = reports._entries(directory)
    if _NAME not in entries:
        return {}
    fd = os.open(_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY,
                 dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        _require(info == entries[_NAME] and 0 < info.st_size <= MAX_BYTES)
        raw = stream.read(MAX_BYTES + 1)
        _require(len(raw) == info.st_size)
    return verify(raw, *identity)


def _discard(directory):
    os.unlink(_NEXT, dir_fd=directory)
    os.fsync(directory)


def _prepare(directory, raw):
    # Never reuse a stage left by a previous writer. / 不接管前次遗留的临时文件。
    fd = os.open(_NEXT, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory)
    try:
        try:
            _require(os.write(fd, raw) == len(raw))
            os.fsync(fd)
            info = os.fstat(fd)
            _require(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1
                     and info.st_uid == reports.UID and info.st_gid == reports.GID
                     and info == os.stat(_NEXT, dir_fd=directory, follow_symlinks=False)
                     and info.st_size == len(raw) and os.pread(fd, MAX_BYTES + 1, 0) == raw)
        finally:
            os.close(fd)
    except (OSError, StoreError):
        _discard(directory)
        raise


class FileStore:
    def __init__(self, device):
        self._identity = _identity(getattr(device, "domain", None),
                                   getattr(device, "enrollment", None),
                                   getattr(device, "device", None))
        self._uncertain = False

    def load(self):
        _require(not self._uncertain)
        with _guard(), reports._directory() as directory:
            return _load(directory, self._identity)

    @contextmanager
    def _edit(self):
        _require(not self._uncertain)
        with _guard(), reports._directory() as directory:
            files = _load(directory, self._identity)
            yield files
            _prepare(directory, _snapshot(files, *self._identity))
            # A failed publication requires a fresh verified open. / 发布未决须重新打开核验。
            self._uncertain = True
            try:
                os.replace(_NEXT, _NAME, src_dir_fd=directory, dst_dir_fd=directory)
            except OSError as error:
                if error.errno in (errno.ENOSPC, errno.EDQUOT):
                    _discard(directory)
                    self._uncertain = False
                raise
            os.fsync(directory)
        self._uncertain = False

    def save(self, name, text):
        _name(name)
        with self._edit() as files:
            files[name] = text

    def rename(self, old, new):
        _name(old)
        _name(new)
        with self._edit() as files:
            _require(old in files and new not in files)
            files[new] = files.pop(old)

    def remove(self, name):
        _name(name)
        with self._edit() as files:
            _require(name in files)
            del files[name]
