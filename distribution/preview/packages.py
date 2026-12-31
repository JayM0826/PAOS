"""PAOS2 Linux package store. The owner serializes reads, mutations and launches.
Use a dedicated private directory. Reviewed pins bind bytes, not publishers.
Invalidate grants across changes. An I/O error after rename is indeterminate:
reopen and inspect before retrying. User data belongs outside this directory.

PAOS2 本地包存储。所有者串行读取、更新与启动，使用独立私有目录。
审核摘要只绑定字节，不能认证发布者。更换包须清除授权。更名后写盘失败时，
重新打开并核验状态，禁止盲重试。用户数据在此目录之外单独保存。
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat


# Standalone SDK and guest share this PAOS2 contract. / SDK 与来宾使用同一包契约。
CAPABILITIES = ("documents.read", "resources.read", "files.read", "process.read",
                "network.read", "devices.read", "events.read")
MAGIC = b"PAOS2\n"
WASM = b"\x00asm\x01\x00\x00\x00"
QUOTA = 64 * 1024**2
MAX_MODULE = 8 * 1024**2
_CHUNK = 64 * 1024
_INDEX_LIMIT = 4 * 1024**2
_PIN = re.compile("[0-9a-f]{64}")
_ID = re.compile(r"[a-z]{1,24}(?:\.[a-z]{1,24}){2}")
_TOOL = re.compile(r"[a-z]{1,24}\.[a-z]{1,24}")
_FIELDS = {"id", "version", "cap", "tool", "wasm", "asset"}


def _check(ok):
    if not ok:
        raise ValueError("invalid package or registry")


def _encode(value):
    return json.dumps(value, separators=(",", ":")).encode("ascii") + b"\n"


def _decode(line):
    try:
        obj = json.loads(line.decode("ascii"))
    except (ValueError, RecursionError):
        raise ValueError("bad encoding") from None
    _check(type(obj) is dict and _encode(obj) == line)
    return obj


def _validate(m):
    _check(type(m) is dict and m.keys() == _FIELDS
           and type(m["id"]) is str and _ID.fullmatch(m["id"])
           and type(m["tool"]) is str and _TOOL.fullmatch(m["tool"])
           and m["cap"] in CAPABILITIES
           and type(m["version"]) is int and 0 < m["version"] < 2**63
           and type(m["wasm"]) is int and len(WASM) <= m["wasm"] <= MAX_MODULE
           and type(m["asset"]) is int and 0 <= m["asset"] < 2**63)


def _read(path):
    # No FIFOs, links, devices or mutable aliases. / 拒绝管道、链接、设备及别名。
    info = path.lstat()
    _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    def opener(p, flags):
        fd = os.open(p, flags | os.O_NOFOLLOW | os.O_NONBLOCK)
        if not os.path.samestat(info, os.fstat(fd)):
            os.close(fd)
            raise ValueError("package changed")
        return fd

    return open(path, "rb", buffering=_CHUNK, opener=opener)


def _sync(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _copy(source, n, digest, out=None):
    while n:
        buf = source.read(min(n, _CHUNK))
        _check(buf)
        n -= len(buf)
        digest.update(buf)
        if out is not None:
            out.write(buf)


def _write(path, fill):
    with path.open("xb") as out:
        os.fchmod(out.fileno(), 0o600)
        fill(out)
        out.flush()
        os.fsync(out.fileno())


def _size(entry):
    m = {k: v for k, v in entry.items() if k != "pin"}
    return len(MAGIC) + len(_encode(m)) + m["wasm"] + m["asset"]


def _metadata(registry):
    """Each active app has at most one rollback image. / 每个应用只保留一份回滚版本。"""
    pins, tools = set(), set()
    for name, versions in registry.items():
        _check(type(versions) is list and 1 <= len(versions) <= 2)
        last = 2**63
        for entry in versions:
            _check(type(entry) is dict and entry.keys() == _FIELDS | {"pin"})
            _validate({k: v for k, v in entry.items() if k != "pin"})
            pin = entry["pin"]
            _check(type(pin) is str and _PIN.fullmatch(pin) and pin not in pins
                   and name == entry["id"] and last > entry["version"])
            pins.add(pin)
            last = entry["version"]
        tool = versions[0]["tool"]
        _check(tool not in tools)
        tools.add(tool)
    return pins


def _private(path):
    info = path.lstat()
    _check(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
           and not info.st_mode & 0o077)


class Store:
    """The supplied validator must raise or return False for a rejected module.
    校验回调收到模块路径，拒绝时抛出异常或返回 False。
    """
    def __init__(self, root, *, quota=QUOTA, validate=None):
        self.root = Path(root).absolute()
        _check(self.root.resolve() == self.root and type(quota) is int and quota > 0)
        self.quota = quota
        self.validate = validate
        self.index = self.root / "index"
        self.next = self.root / ".next"
        self.stage = self.root / ".stage"
        self.root.mkdir(mode=0o700, exist_ok=True)
        _private(self.root)
        _sync(self.root.parent)
        if not os.path.lexists(self.index):
            _check(all(p == self.next for p in self.root.iterdir()))
            self.next.unlink(missing_ok=True)
            self._publish({})
        self._recover()

    def _publish(self, registry):
        _metadata(registry)
        body = _encode(registry)
        _check(len(body) <= _INDEX_LIMIT)
        raw = sha256(body).hexdigest().encode("ascii") + b"\n" + body
        _write(self.next, lambda out: out.write(raw))
        os.replace(self.next, self.index)
        _sync(self.root)

    def _load(self):
        _private(self.root)
        with _read(self.index) as f:
            header = f.read(65)
            body = f.read(_INDEX_LIMIT + 1)
        _check(len(body) <= _INDEX_LIMIT and
               header == sha256(body).hexdigest().encode("ascii") + b"\n")
        rows = _decode(body)
        _metadata(rows)
        return rows

    def _recover(self):
        # Sync visible index BEFORE orphan removal, also after uncertain fsync.
        # 先确认可见索引落盘，再清理孤立对象，兼顾上次同步结果不明的情况。
        rows = self._load()
        _sync(self.root)
        live = {m["pin"] for versions in rows.values() for m in versions}
        self.next.unlink(missing_ok=True)
        for path in self.root.iterdir():
            if path == self.stage or (_PIN.fullmatch(path.name) and path.name not in live):
                _private(path)
                for name in ("module.wasm", "asset.bin"):
                    (path / name).unlink(missing_ok=True)
                path.rmdir()
        return rows

    def _verify(self, entry):
        folder = self.root / entry["pin"]
        _private(folder)
        raw = {k: v for k, v in entry.items() if k != "pin"}
        digest = sha256(MAGIC + _encode(raw))
        for name, length in (("module.wasm", entry["wasm"]), ("asset.bin", entry["asset"])):
            with _read(folder / name) as source:
                _copy(source, length, digest)
                _check(not source.read(1))
        _check(digest.hexdigest() == entry["pin"])
        return entry

    @staticmethod
    def _lookup(rows, name):
        _check(type(name) is str and name in rows)
        return rows[name]

    def get(self, name):
        return self._verify(self._lookup(self._load(), name)[0])

    def module(self, name):
        return self.root / self.get(name)["pin"] / "module.wasm"

    def asset(self, name):
        return self.root / self.get(name)["pin"] / "asset.bin"

    def list(self):
        rows = self._load()
        return [self._verify(rows[name][0]) for name in sorted(rows)]

    def install(self, path, pin):
        """Pin the exact wire stream, then validate and publish. / 对完整包核验摘要再发布。"""
        _check(type(pin) is str and _PIN.fullmatch(pin))
        rows = self._recover()
        path = Path(path)
        _check(path.absolute() == path.resolve())
        with _read(path) as stream:
            length = os.fstat(stream.fileno()).st_size
            _check(length <= self.quota and stream.read(len(MAGIC)) == MAGIC)
            line = stream.readline(1025)
            _check(len(line) <= 1024)
            manifest = _decode(line)
            _validate(manifest)
            entry = dict(manifest, pin=pin)
            _check(length == _size(entry))
            name = entry["id"]
            previous = rows.get(name, [])[:1]
            if previous:
                self._verify(previous[0])
            # Peak accounting includes rollback data until the switch is durable.
            # 计入切换落盘前的全部在用版本，防止暂存突破配额。
            used = sum(_size(m) for group in rows.values() for m in group)
            _check(used + length <= self.quota)
            rows[name] = [entry] + previous
            _metadata(rows)
            self.stage.mkdir(mode=0o700)
            digest = sha256(MAGIC + line)
            for field, target in (("wasm", "module.wasm"), ("asset", "asset.bin")):
                _write(self.stage / target, lambda out: _copy(stream, entry[field], digest, out))
            _check(not stream.read(1) and digest.hexdigest() == pin)
        with _read(self.stage / "module.wasm") as module:
            _check(module.read(len(WASM)) == WASM)
        if self.validate is not None:
            _check(self.validate(self.stage / "module.wasm") is not False)
        _sync(self.stage)
        os.rename(self.stage, self.root / pin)
        _sync(self.root)
        self._publish(rows)
        self._recover()
        return entry

    def rollback(self, name):
        rows = self._recover()
        versions = self._lookup(rows, name)
        _check(len(versions) == 2)
        restored = self._verify(versions[1])
        rows[name] = [restored]
        self._publish(rows)
        self._recover()
        return restored

    def uninstall(self, name):
        rows = self._recover()
        removed = self._lookup(rows, name)[0]
        del rows[name]
        self._publish(rows)
        self._recover()
        return removed
