"""Private Linux Full broker. The owner supervisor serializes all calls, authenticates
the actor and pins the active package. Only input bytes reach Wasm. Grants are
session-only; changing packages must invalidate the old and new app's grants.
Full 私有卷资源服务。可信监督进程串行调用、核实主体及已安装包，Wasm 只收到输入字节。
授权不跨重启；更换应用包时必须清除该标识的授权。私有存储不抵御恶意整卷回滚。
"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import time
from typing import NamedTuple


_FILES = 128
_TEXT = 512 * 1024
_REPORT = 256 * 1024
_HISTORY = 8
_LOG = _HISTORY * (_REPORT * 6 + 2048)
_VIEWS = ("process.read", "network.read", "devices.read")
_CAPS = ("documents.read", "files.read", "resources.read", "events.read", *_VIEWS)
_ACTORS = ("owner", "ai")


def _check(ok):
    if not ok:
        raise ValueError("resource denied")


def _identifier(value):
    _check(type(value) is str and re.fullmatch(r"[a-z]{1,24}(?:\.[a-z]{1,24}){2}", value))
    return value


def _digest(value):
    _check(type(value) is str and re.fullmatch("[0-9a-f]{64}", value))
    return value


def _identity(app):
    _check(type(app) is dict and type(app.get("version")) is int and 1 <= app["version"] < 2**63
           and app.get("cap") in _CAPS)
    return _identifier(app.get("id")), _digest(app.get("pin")), app["version"], app["cap"]


def _scope(cap, name):
    _check(type(name) is str and cap in _CAPS)
    if cap == "files.read":
        name, _, leaf = name.partition("/")
        _leaf(leaf)
    if cap in ("documents.read", "files.read"):
        _check(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name))
    else:
        _check(name == "-")


def _leaf(name):
    _check(type(name) is str and name not in ("", ".", "..") and name.isprintable()
           and len(name.encode()) <= 255 and "/" not in name and "\\" not in name)


def _single(name, body):
    _leaf(name)
    _check(type(body) is bytes and len(body) <= _TEXT and "\0" not in body.decode())
    return f"file\t{name.encode().hex()}\t{body.hex()}\n".encode()


def _text(value):
    _check(type(value) is str and "\0" not in value and len(value.encode()) <= _REPORT)


@contextmanager
def _directory(name, parent=None):
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def _key(info):
    return info.st_dev, info.st_ino


def _version(info):
    return _key(info), info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _read(folder, name, limit):
    # Refuse devices, links and pipes before opening. Compare the descriptor
    # with the original entry and reject concurrent edits.
    # 拒绝设备、链接及管道；比对文件身份，拒绝读取期间的更改。
    expected = os.stat(name, dir_fd=folder, follow_symlinks=False)
    _check(stat.S_ISREG(expected.st_mode) and expected.st_nlink == 1 and expected.st_size <= limit
           and expected.st_dev == os.fstat(folder).st_dev)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    with os.fdopen(fd, "rb") as stream:
        _check(_version(os.fstat(fd)) == _version(expected))
        body = stream.read(limit + 1)
        _check(len(body) == expected.st_size and _version(os.fstat(fd)) == _version(expected))
    return body


def _entries(folder):
    before = _version(os.fstat(folder))
    names = []
    with os.scandir(folder) as entries:
        for entry in entries:
            _check(len(names) < _FILES and entry.name.isprintable() and len(entry.name.encode()) <= 255)
            names.append(entry.name)
    remaining = _TEXT
    for name in sorted(names):
        body = _read(folder, name, remaining)
        _check("\0" not in body.decode())
        remaining -= len(body)
        yield name, body
    _check(before == _version(os.fstat(folder)))


def _documents(folder):
    return b"".join(f"file\t{name.encode().hex()}\t{body.hex()}\n".encode()
                    for name, body in _entries(folder))


def _publish(staging, folder, name, raw, check):
    """Staging outside the watched directory avoids input from orphaned writes.
    暂存区位于观察目录以外，避免重启后把未完成写入当作文档。
    """
    tmp = ".writing-" + os.urandom(16).hex()
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=staging)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(fd)
        check()
        os.replace(tmp, name, src_dir_fd=staging, dst_dir_fd=folder)
        os.fsync(folder)
        if staging != folder:
            os.fsync(staging)
    finally:
        try:
            os.unlink(tmp, dir_fd=staging)
        except FileNotFoundError:
            pass


def _resources(volume):
    with open("/proc/meminfo", encoding="ascii") as stream:
        for line in stream:
            if line.startswith("MemAvailable:"):
                available = int(line.split()[1]) // 1024
                break
        else:
            raise ValueError("missing MemAvailable")
    disk = os.fstatvfs(volume)
    cpu = len(os.sched_getaffinity(0))
    return f"cpu\t{cpu}\nmem\t{available}\ndisk\t{disk.f_bavail * disk.f_frsize // 2**20}\n".encode()


class _Grant(NamedTuple):
    identity: tuple
    scope: str
    directory: tuple | None
    until: float


class _Token(NamedTuple):
    grant: _Grant
    event: str
    previous: str


class Broker:
    """Single trusted writer, locally managed app volume. / 私有应用卷，单可信写入方。"""

    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._grants = {}
        self._events = []
        with _directory(self.root) as fd:
            self._volume = _key(os.fstat(fd))
            for name in ("docs", "reports"):
                try:
                    os.mkdir(name, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
                with _directory(name, fd) as child:
                    _check(os.fstat(child).st_dev == self._volume[0])
            os.fsync(fd)

    @contextmanager
    def _folder(self, name):
        with _directory(self.root) as root:
            _check(_key(os.fstat(root)) == self._volume)
            with _directory(name, root) as fd:
                _check(os.fstat(fd).st_dev == self._volume[0])
                yield fd

    def _directory_key(self, scope):
        if scope == "-":
            return None
        with self._folder("docs") as docs, _directory(scope.partition("/")[0], docs) as folder:
            key = _key(os.fstat(folder))
            _check(key[0] == self._volume[0])
            return key

    def _live(self, app, actor):
        identity = _identity(app)
        _check(actor in _ACTORS)
        grant = self._grants.get((identity[0], actor))
        _check(grant and grant.identity == identity and time.monotonic() < grant.until)
        if actor == "ai":
            owner = self._live(app, "owner")
            _check(owner.scope == grant.scope and owner.directory == grant.directory)
        return grant

    def authorize(self, app, actor):
        """Preflight only; snapshot and commit still enforce grants. / 仅预检，不替代执行时校验。"""
        grant = self._live(app, actor)
        _check(self._directory_key(grant.scope) == grant.directory)
        return True

    def watch_scope(self, app):
        return self._live(app, "owner").scope

    def grant(self, app, actor, scope, ttl):
        identity = _identity(app)
        _check(actor in _ACTORS and type(ttl) is int and 1 <= ttl <= 86400)
        _scope(identity[-1], scope)
        directory = self._directory_key(scope)
        if actor == "ai":
            owner = self._live(app, "owner")
            _check(owner.scope == scope and owner.directory == directory)
        else:
            self.invalidate(identity[0])
        self._grants[identity[0], actor] = _Grant(identity, scope, directory, time.monotonic() + ttl)

    def invalidate(self, app_id):
        for actor in _ACTORS:
            self._grants.pop((_identifier(app_id), actor), None)

    def revoke(self, app, actor):
        app_id = _identity(app)[0]
        _check(actor in _ACTORS)
        if actor == "owner":
            self.invalidate(app_id)
        else:
            self._grants.pop((app_id, actor), None)

    @staticmethod
    def _filename(app):
        name, pin, _, _ = _identity(app)
        return f"{name}.{pin}.json"

    def _records(self, app):
        name = self._filename(app)
        with self._folder("reports") as folder:
            try:
                raw = _read(folder, name, _LOG)
            except FileNotFoundError:
                return [], {}
        state = json.loads(raw.decode())
        _check(type(state) is dict and state.keys() == {"reports", "cursors"})
        rows, cursors = state["reports"], state["cursors"]
        _check(type(cursors) is dict)
        for key, cursor in cursors.items():
            actor, _, scope = key.partition("/")
            _check(actor in _ACTORS)
            _scope(app["cap"], scope)
            _check(type(cursor) is dict and cursor.keys() == {"event", "revision"})
            _digest(cursor["event"])
            _digest(cursor["revision"])
        _check(type(rows) is list and 1 <= len(rows) <= _HISTORY)
        for row in rows:
            _check(type(row) is dict and row.keys() == {"actor", "scope", "event", "output", "revision"}
                   and row["actor"] in _ACTORS)
            _scope(app["cap"], row["scope"])
            _digest(row["event"])
            _digest(row["revision"])
            _text(row["output"])
        # Event cursors survive report eviction. / 报告滚动淘汰后仍保留事件游标。
        last = {r["actor"] + "/" + r["scope"]: r for r in rows}
        _check(all(cursors.get(k) == dict(event=r["event"], revision=r["revision"])
                   for k, r in last.items()))
        return rows, cursors

    def history(self, app):
        """Owner console only. / 仅限所有者控制台。"""
        return [row["output"] for row in self._records(app)[0]]

    def forget(self, app):
        """Owner-only logical removal for this pin. Revoke even on sync failure.
        所有者逻辑删除本版本报告。同步失败也保持撤权。
        """
        name = self._filename(app)
        self.invalidate(app["id"])
        with self._folder("reports") as folder:
            try:
                os.unlink(name, dir_fd=folder)
            except FileNotFoundError:
                pass
            os.fsync(folder)

    def record_event(self, kind):
        """Only a bounded count of writes, no actor, path or text. / 仅记录有限写入次数。"""
        _check(type(kind) is str and kind == "put")
        self._events = (self._events + [kind + "\n"])[-32:]

    def _sample(self, grant):
        cap = grant.identity[-1]
        if cap == "events.read":
            return _single("events.txt", "".join(self._events).encode())
        if cap in _VIEWS:
            from .system_views import sample
            (name, text), = sample(cap)
            _check(name == cap.partition(".")[0] + ".json" and type(text) is str)
            return _single(name, text.encode())
        if cap == "resources.read":
            with self._folder("reports") as volume:
                return _resources(volume)
        collection, _, leaf = grant.scope.partition("/")
        with self._folder("docs") as docs, _directory(collection, docs) as folder:
            _check(_key(os.fstat(folder)) == grant.directory)
            if cap == "files.read":
                return _single(leaf, _read(folder, leaf, _TEXT))
            return _documents(folder)

    def _capture(self, app, actor):
        grant = self._live(app, actor)
        rows, cursors = self._records(app)
        cursor = cursors.get(actor + "/" + grant.scope, {})
        _check(self._live(app, actor) is grant)
        packet = self._sample(grant)
        token = _Token(grant, sha256(packet).hexdigest(), cursor.get("revision", ""))
        _check(self._live(app, actor) is grant)
        return token, packet, cursor, rows

    def changed(self, app, actor):
        token, _, cursor, _ = self._capture(app, actor)
        return token.event != cursor.get("event")

    def snapshot(self, app, actor):
        token, data, _, rows = self._capture(app, actor)
        prior = next((r["output"] for r in reversed(rows)
                      if r["actor"] == actor and r["scope"] == token.grant.scope), "").encode().hex()
        packet = data + f"prior\t{prior}\n".encode()
        _check(len(packet) <= 2 * 1024**2)
        return token, packet

    def commit(self, app, actor, token, output):
        """Revalidate at publication. A post-rename fsync failure requires checking history.
        发布前重新验证。重命名后同步失败时先核对历史，不自动重试。
        """
        _check(type(token) is _Token and self._live(app, actor) is token.grant)
        _text(output)
        grant = token.grant
        rows, cursors = self._records(app)
        key = actor + "/" + grant.scope
        _check(cursors.get(key, {}).get("revision", "") == token.previous)
        cursors[key] = dict(event=token.event, revision=os.urandom(32).hex())
        rows.append(dict(actor=actor, scope=grant.scope, output=output, **cursors[key]))
        journal = dict(reports=rows[-_HISTORY:], cursors=cursors)
        raw = json.dumps(journal, ensure_ascii=False, separators=(",", ":")).encode()
        _check(len(raw) <= _LOG)
        with self._folder("reports") as folder:
            def recheck():
                _check(self._live(app, actor) is grant)
                if grant.directory is not None:
                    _check(sha256(self._sample(grant)).hexdigest() == token.event)
                _check(self._live(app, actor) is grant)

            _publish(folder, folder, self._filename(app), raw, recheck)
