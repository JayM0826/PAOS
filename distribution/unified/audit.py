"""Check the two stopped guest volumes under the caller's exclusive lock.
由调用方持有独占锁，在双端停机后只读核对状态卷。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from ..resident import core, identity, inspect_store as reader
from . import provision, reports, notestore, filestore


_ROOT = {**reader._ROOT, "enroll": "040700/0/0", "users": "040700/1101/1101"}
_USERS = {".": _ROOT["users"], "..": _ROOT["."]}


class AuditError(RuntimeError):
    """No authority to start or repair a guest. / 不提供启动或修复权限。"""


def _check(condition):
    if not condition:
        raise AuditError("unified pair audit blocked")


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _snapshot(stack, path, pin):
    first = path.lstat()
    _check(first.st_mode == stat.S_IFREG | 0o600 and first.st_nlink == 1
           and first.st_uid == os.geteuid() and first.st_size == reader._VOLUME)
    source = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    stack.callback(os.close, source)
    _check(_stamp(os.fstat(source)) == _stamp(first))
    data = os.pread(source, reader._VOLUME, 0)
    _check(len(data) == reader._VOLUME)
    disk = os.memfd_create("unified-audit", os.MFD_ALLOW_SEALING)
    stack.callback(os.close, disk)
    # Recheck the sealed bytes before passing them to any filesystem tool.
    # 仅把重新核对过摘要的密封副本交给文件系统工具。
    digest = sha256(data).hexdigest()
    _check(pin is None or pin == digest)
    reader._image(source, disk, digest)
    return disk, _stamp(first)


def _read(fd, folder, sizes, name, limit=8192):
    _check(0 < sizes[name] <= limit)
    data = reader._tool(fd, "cat " + folder + name, limit=limit)
    _check(len(data) == sizes[name])
    return data


def _record(raw, role, domain, enrollment):
    fields = json.loads(raw)
    _check(type(fields) is dict)
    fields.pop("sha256")
    record = identity._Record(**fields)
    _check(record.encode() == raw and record.role == role and type(record.grant) is bool
           and record.domain == domain and record.enrollment == enrollment
           and re.fullmatch("[0-9a-f]{64}", record.nonce)
           and type(record.generation) is int and record.generation == 1
           and type(record.boots) is int and 1 <= record.boots <= 32
           and type(record.revision) is int and record.boots <= record.revision <= identity._MAX)
    if role == "edge":
        _check(record.grant and record.revision == record.boots)
    elif record.grant:
        _check(record.revision > record.boots)
    return record


def _history(data, role, record, cli):
    # Tasks and boots are independent. Count first using the read-only Core, then
    # verify all events and receipts. / 启动次数与任务数独立，先只读计数，再逐条核对。
    with tempfile.TemporaryDirectory(dir="/dev/shm") as temp:
        db = Path(temp).resolve(strict=True) / "core.db"
        with db.open("xb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(data)
        client = core.Client(db, record.domain, read_only=True)
        client.args[0] = str(cli)
        with client:
            count = client.call("status")["tasks"]
        _check(type(count) is int and 0 <= count <= core.BUDGET)
        info = SimpleNamespace(domain=record.domain, generation=count,
                               enrollments={role: record.enrollment})
        history = tuple(reader._receipts(db, role, info, cli))
        _check(list(db.parent.iterdir()) == [db] and db.read_bytes() == data)
        return history


def _role(fd, role, cli):
    reader._tool(fd)
    root = reader._listing(fd, "/", _ROOT)
    reader._listing(fd, "/lost+found", {".": _ROOT["lost+found"], "..": _ROOT["."]})
    _check(_read(fd, "/", root, "PAOS-RESIDENT-90") == b"PAOS-ASSIST-60\n")
    _check(_read(fd, "/", root, ".resident-role") == role.encode("ascii") + b"\n")
    domain, enrollment = provision.enrollment(fd, role)
    pins = json.loads(reader._tool(fd, "cat /enroll/pins.json"))
    session = reader._listing(fd, "/session", reader._SESSION)
    _check(session["core.lock"] == 0)
    record = _record(_read(fd, "/session/", session, "identity.json"), role, domain, enrollment)
    history = _history(_read(fd, "/session/", session, "core.db", 8 << 20), role, record, cli)
    rows = ()
    if role == "desktop":
        users = provision._user_files(fd, {**_USERS, "reports.json": "100600/1101/1101"})
        if "files.json" in users:
            filestore.verify(_read(fd, "/users/", users, "files.json", filestore.MAX_BYTES),
                             domain, enrollment, identity.Identity(record).device)
        if "notes.json" in users:
            notestore.verify(_read(fd, "/users/", users, "notes.json", notestore.MAX_BYTES),
                             domain, enrollment, identity.Identity(record).device)
        raw = _read(fd, "/users/", users, "reports.json", reports.MAX_BYTES)
        rows = reports.verify(raw, domain, enrollment, history)
        _check(len(rows) == len(history))
        if history and not record.grant:
            _check(record.revision >= record.boots + 2)
    else:
        reader._listing(fd, "/users", _USERS)
    return record, pins, history, len(rows)


def inspect_pair(root: Path, cli: Path, *, pins=None) -> dict:
    """Stopped pair only. The caller keeps the lock across validation and inspection.
    仅检查停机卷对，调用方在校验与检查期间须持续持锁。
    """
    try:
        _check(sys.platform == "linux" and os.geteuid() != 0 and root.is_absolute()
               and root.resolve(strict=True) == root and cli.is_absolute()
               and cli.resolve(strict=True) == cli and cli.is_file() and os.access(cli, os.X_OK))
        folder = root.lstat()
        _check(folder.st_mode == stat.S_IFDIR | 0o700 and folder.st_uid == os.geteuid())
        paths = [root / "desktop.img", root / "edge.img"]
        with os.scandir(root) as entries:
            expected = {p.name for p in paths}
            for entry in entries:
                _check(entry.name in expected)
                expected.remove(entry.name)
            _check(not expected)
        if pins is not None:
            _check(type(pins) is dict and pins.keys() == {"desktop", "edge"}
                   and all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in pins.values())
                   and pins["desktop"] != pins["edge"])
        with ExitStack() as stack:
            copies = [_snapshot(stack, p, pins[p.stem] if pins is not None else None) for p in paths]
            desktop, left, history, total = _role(copies[0][0], "desktop", cli)
            edge, right, peers, _ = _role(copies[1][0], "edge", cli)
            _check(history == peers and desktop.boots == edge.boots
                   and desktop.domain == edge.domain and desktop.enrollment != edge.enrollment
                   and identity.Identity(desktop).device != identity.Identity(edge).device
                   and left["local"][1] == right["peers"]["desktop"]
                   and right["local"][1] == left["peers"]["edge"])
            _check(_stamp(root.lstat()) == _stamp(folder)
                   and all(_stamp(p.lstat()) == stamp for p, (_, stamp) in zip(paths, copies)))
        return {"boots": desktop.boots, "completed": len(history), "reports": total,
                "allowed": desktop.grant}
    except (RuntimeError, OSError, ValueError, TypeError, KeyError, AttributeError, IndexError,
            RecursionError, subprocess.SubprocessError, OverflowError):
        raise AuditError("unified pair audit blocked") from None
