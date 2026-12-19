"""Two cold boots with one disposable QEMU USB volume. No real model or target.
隔离实验专用。只有 PID 1 在卸载成功后才输出验收标记。
"""
from contextlib import closing
import ctypes
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys

from receipts import QUESTION, Receipt, _initialize, _Volume


_MOUNT = Path("/lab-data")
_OPERATOR = 1101
_REQUEST = "memory-once"
_EXPECTED = Receipt(_REQUEST, 1, "fixture-memory-v1")


def _require(ok):
    if not ok:
        raise RuntimeError("invalid state experiment")


def _mounts(text, device):
    expected = {"/dev": "devtmpfs", "/proc": "proc", "/sys": "sysfs", "/lab-data": "vfat"}
    seen = set()
    for line in text.splitlines():
        before, after = line.split(" - ", 1)
        fields = before.split()
        number, root, target, flags = fields[2:6]
        fs, source, _ = after.split()
        _require(target not in seen and root == "/")
        seen.add(target)
        if target == "/":
            _require(fs in {"rootfs", "tmpfs", "ramfs"})
        else:
            _require(expected.get(target) == fs)
        if target == "/lab-data":
            _require(number == device and source == "/dev/sda" and
                     {"rw", "nodev", "noexec", "nosuid"} <= set(flags.split(",")))
        else:
            _require(number != device)
    _require(expected.keys() <= seen)


def _guest(phase):
    # Check the isolated boot contract before opening any database. No block
    # device is opened by Python. / 数据库打开前先验证实验环境，不直接打开块设备。
    _require(sys.platform == "linux" and os.getppid() == 1 and os.getuid() == os.geteuid() == 0)
    cmd = Path("/proc/cmdline").read_text("ascii").split()
    _require([s for s in cmd if s.startswith("rdinit=")] == ["rdinit=/lab-init"])
    _require([s for s in cmd if s.startswith("paos_lab=")] == ["paos_lab=" + phase])
    _require(Path("/sys/class/dmi/id/sys_vendor").read_text("ascii").strip() == "QEMU")
    _require([p.name for p in Path("/sys/class/block").iterdir()] == ["sda"])
    disk = Path("/sys/block/sda").resolve(strict=True)
    _require((disk / "size").read_text("ascii").strip() == "131072")
    _require((disk / "ro").read_text("ascii").strip() == "0")
    usb, = [p for p in disk.parents if re.fullmatch(r"[0-9]+-[0-9]+", p.name)]
    _require((usb / "serial").read_text("ascii").strip() == "PAOS-STATE-FIXTURE")
    node, folder = Path("/dev/sda").lstat(), _MOUNT.lstat()
    _require(stat.S_ISBLK(node.st_mode) and stat.S_ISDIR(folder.st_mode)
             and node.st_rdev == folder.st_dev and folder.st_uid == folder.st_gid == _OPERATOR
             and not folder.st_mode & 0o077)
    number = f"{os.major(node.st_rdev)}:{os.minor(node.st_rdev)}"
    _mounts(Path("/proc/self/mountinfo").read_text("ascii"), number)


def _drop():
    os.umask(0o077)
    os.setgroups([])
    os.setresgid(_OPERATOR, _OPERATOR, _OPERATOR)
    os.setresuid(_OPERATOR, _OPERATOR, _OPERATOR)
    _require(os.getresuid() == os.getresgid() == (_OPERATOR,)*3 and not os.getgroups())
    # PR_SET_NO_NEW_PRIVS, matching the interactive guest.
    _require(ctypes.CDLL(None).prctl(38, 1, 0, 0, 0) == 0)


def _existing():
    # FAT may expose the 8.3 spelling in upper case. No journal or unrelated
    # files may remain between completed transactions. / 拒绝残留日志与多余文件。
    files = list(_MOUNT.iterdir())
    _require(len(files) == 1 and files[0].name.lower() == "r.db")
    entry = files[0].lstat()
    _require(stat.S_ISREG(entry.st_mode) and entry.st_nlink == 1
             and entry.st_dev == _MOUNT.stat().st_dev and 0 < entry.st_size <= 1024*1024)


def _schema(db):
    return db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()


def _verify(store, revoked):
    _existing()
    with closing(sqlite3.connect(":memory:")) as reference:
        _initialize(reference, 1)
        expected = _schema(reference)
    with store._transaction() as db:
        _require(_schema(db) == expected and db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
        _require(db.execute("PRAGMA journal_mode").fetchone() == ("delete",))
        _require(db.execute("SELECT * FROM policy").fetchall() == [(1, 1, 1, int(revoked), 1, 1, 1)])
        _require(store._counts(db) == (1, 1, 1))
        if not revoked:
            _require(db.execute("SELECT request,receipt,result FROM dispatch").fetchall() == [_EXPECTED])


def _denied(store, peer):
    for method in (store.suggest, store.confirm):
        for request in (_REQUEST, "new-request"):
            try:
                method(peer, request, QUESTION)
            except PermissionError as error:
                _require(error.args == ("dispatch grant",))
            else:
                raise RuntimeError("revocation ineffective")
    _verify(store, True)


def _exercise(phase):
    _require(phase in ("1", "2") and not _MOUNT.is_symlink())
    # The CLI never accepts a path. Reopening in mode=rw prevents the second
    # boot from silently recreating state. / 第二次启动不能补建数据库。
    file = _MOUNT / "r.db"
    uri = file.as_uri() + "?mode=rw"
    if phase == "1":
        _require(not any(_MOUNT.iterdir()))
        os.close(os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        with closing(sqlite3.connect(uri, uri=True)) as db, db:
            _initialize(db, 1)
    else:
        _existing()
    peer = object()
    store = _Volume(uri, peer)
    if phase == "2":
        _verify(store, False)
    _require(store.suggest(peer, _REQUEST, QUESTION) == QUESTION)
    _require(store.counts() == (1, int(phase == "2"), 1))
    _require(store.confirm(peer, _REQUEST, QUESTION) == _EXPECTED)
    _verify(store, False)
    if phase == "2":
        store.revoke()
        _denied(store, peer)
        fresh = object()
        _denied(_Volume(uri, fresh), fresh)
    _existing()


def main(args):
    try:
        _require(args in (["1"], ["2"]))
        _guest(args[0])
        _drop()
        _exercise(args[0])
    except Exception:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
