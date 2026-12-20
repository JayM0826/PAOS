"""Cold v2 Core archives for private Linux storage. / Linux 私有存储上的 v2 Core 冷归档。"""

from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys

_MAX_SIZE = 16 * 1024 * 1024
_SIDECARS = ("-journal", "-shm", "-wal")
# Pin system-init DDL, independent of root page allocation. See STORAGE.md.
# 固定 system-init 建表结构，不依赖根页的实际分配，详见 STORAGE.md。
_SCHEMA = "311ea4509f61b99ce46243ec7c23b37013590a7245f0690c3238003f6dfc5c1a"


def _require(valid):
    if not valid:
        raise RuntimeError("invalid or unstable Core snapshot")


def _schema_digest(db):
    rows = db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name")
    digest = hashlib.sha256()
    for row in rows:
        digest.update(json.dumps(row, separators=(",", ":")).encode() + b"\n")
    return digest.hexdigest()


def _check_image(data, owner, *, seal=False):
    # Parse only private, bounded bytes in memory. Never open the source via SQLite.
    # SQLite 只在内存中解析已限大小的私有副本，不直接打开源文件。
    _require(data[:16] == b"SQLite format 3\0" and data[18:20] == b"\x01\x01")
    size = int.from_bytes(data[16:18], "big")
    page_size = 65536 if size == 1 else size
    _require(len(data) == page_size * int.from_bytes(data[28:32], "big"))
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY;"
                         "PRAGMA foreign_keys=ON;")
        db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        db.deserialize(data)
        _require(_schema_digest(db) == _SCHEMA)
        _require(db.execute("PRAGMA integrity_check(1)").fetchall() == [("ok",)])
        _require(db.execute("PRAGMA foreign_key_check").fetchone() is None)
        rows = db.execute("SELECT version, owner, archived FROM core_meta LIMIT 2")
        _require(rows.fetchall() == [(2, owner, 0 if seal else 1)])
        if seal:
            with db:
                _require(db.execute("UPDATE core_meta SET archived=1").rowcount == 1)
            return db.serialize()
        return data


def _absent(directory, name):
    try:
        os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise RuntimeError("occupied Core path")


def _check_directory(path, directory):
    _require(path.parent.resolve(strict=True) == path.parent)
    info = path.parent.lstat()
    _require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFDIR | 0o700
             and os.path.samestat(info, os.fstat(directory)))
    for suffix in _SIDECARS:
        _absent(directory, path.name + suffix)


@contextmanager
def _directory(path):
    _require(isinstance(path, Path) and path.is_absolute() and path.name
             and not path.name.endswith(_SIDECARS))
    directory = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        _check_directory(path, directory)
        yield directory
    finally:
        os.close(directory)


def _stamp(info, links=1):
    _require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFREG | 0o600
             and info.st_nlink == links and 0 < info.st_size <= _MAX_SIZE)
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _file(directory, name):
    return _stamp(os.stat(name, dir_fd=directory, follow_symlinks=False))


def _read(directory, name):
    info = os.stat(name, dir_fd=directory, follow_symlinks=False)
    original = _stamp(info)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=directory), "rb") as stream:
        _require(_stamp(os.fstat(stream.fileno())) == original)
        data = stream.read(info.st_size + 1)
        _require(len(data) == info.st_size and _stamp(os.fstat(stream.fileno())) == original)
    return data, original


def _copy(source, target, owner, *, restoring, digest=None):
    _require(sys.platform == "linux" and os.geteuid() != 0 and type(owner) is str
             and re.fullmatch(r"[A-Za-z0-9._:-]{1,96}", owner))
    if restoring:
        _require(type(digest) is str and re.fullmatch(r"[a-f0-9]{64}", digest))
    try:
        with _directory(source) as src, _directory(target) as dst:
            _absent(dst, target.name)
            data, original = _read(src, source.name)
            if restoring:
                _require(hashlib.sha256(data).hexdigest() == digest)
            data = _check_image(data, owner, seal=not restoring)
            _require(0 < len(data) <= _MAX_SIZE)

            # Keep incomplete writes unnamed. linkat via /proc publishes this inode once.
            # 写入完成前保持匿名，通过 /proc 和 linkat 发布该描述符对应的文件，禁止覆盖。
            fd = os.open(".", os.O_TMPFILE | os.O_RDWR, 0o600, dir_fd=dst)
            with os.fdopen(fd, "w+b") as out:
                _require(out.write(data) == len(data))
                out.flush()
                os.fsync(fd)
                out.seek(0)
                _require(out.read(len(data) + 1) == data)
                _check_image(data, owner)
                _stamp(os.fstat(fd), links=0)
                _check_directory(source, src)
                _check_directory(target, dst)
                _require(_file(src, source.name) == original)
                os.link(f"/proc/self/fd/{fd}", target.name, dst_dir_fd=dst, follow_symlinks=True)
                os.fsync(dst)
                _check_directory(source, src)
                _check_directory(target, dst)
                _require(_file(src, source.name) == original)
                published = _stamp(os.fstat(fd))
                out.seek(0)
                _require(out.read(len(data) + 1) == data and _file(dst, target.name) == published)
                return hashlib.sha256(data).hexdigest()
    except (OSError, sqlite3.Error, ValueError):
        raise RuntimeError("Core snapshot I/O or validation failed") from None


def save(source: Path, target: Path, owner: str) -> str:
    """Seal a stopped live store and return the archive SHA-256. / 归档停机库并返回归档摘要。"""
    return _copy(source, target, owner, restoring=False)


def restore(source: Path, target: Path, owner: str, digest: str) -> None:
    """Recover a pinned archive into a fresh read-only copy. / 按预存摘要恢复至新只读副本。"""
    _copy(source, target, owner, restoring=True, digest=digest)
