"""Resident device label and admission state. / 常驻设备标识与准入状态。"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import ssl
import stat
import subprocess

from distribution.fabric import trust


ROOT = Path("/persist/session")
STATE = Path("/state")
_FILE = "identity.json"
_CORE = {"core.lock", "core.db", "core.db-journal"}
_MAX = 2**63 - 1


class IdentityError(RuntimeError):
    """Stop on missing, stale, corrupted or uncertain state. / 状态缺失、过时、损坏或不明时停止。"""


def _check(ok):
    if not ok:
        raise IdentityError("resident identity denied")


@contextmanager
def _guard():
    try:
        yield
    except (OSError, ValueError, TypeError, RecursionError, subprocess.SubprocessError):
        raise IdentityError("resident identity unavailable") from None


def _directory(path):
    info = path.lstat()
    _check(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.geteuid()
           and path.resolve(strict=True) == path)
    return info


def _private(path):
    info = path.lstat()
    _check(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid()
           and info.st_nlink == 1 and 0 < info.st_size <= 8192)
    return info


def _load(path):
    info = _private(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    with os.fdopen(fd, "rb") as stream:
        _check(os.path.samestat(info, os.fstat(stream.fileno())))
        data = stream.read(8193)
    _check(len(data) == info.st_size)
    return data


def _digest(data):
    return sha256(data).hexdigest()


def _binding(role, *, verify=False):
    _check(type(role) is str and role in ("desktop", "edge"))
    _directory(STATE)
    _private(STATE / "peer.key")
    ca = _load(STATE / "ca.crt")
    leaf = _load(STATE / "peer.crt")
    manifest = _load(STATE / "pins.json")
    if verify:
        # Reuse fabric's exact role, peer set, certificate pins and key pairing.
        # 复用 fabric 的角色、对端集合、证书固定及密钥匹配校验。
        trust.Trust(role, STATE)
        for pem in (ca, leaf):
            der = ssl.PEM_cert_to_DER_cert(pem.decode("ascii"))
            _check(ssl.DER_cert_to_PEM_cert(der).encode("ascii") == pem)
        subprocess.run(
            ["/usr/bin/openssl", "verify", "-no-CApath", "-no-CAstore", "-CAfile", "ca.crt",
             "-x509_strict", "-check_ss_sig", "-purpose", "sslclient",
             "-verify_hostname", role + ".paos.invalid", "peer.crt"],
            cwd=STATE, env={"OPENSSL_CONF": "/dev/null"}, check=True, timeout=10,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    domain = _digest(ca)
    binding = "|".join(("resident-v1", role, domain, _digest(leaf), _digest(manifest)))
    transport = domain, _digest(binding.encode("ascii"))
    # Only unified PID 1 copies this reference from the protected enrollment.
    # 统一系统由 PID 1 从受保护的登记目录载入映射，首次配发仍使用原绑定。
    if os.path.lexists(STATE / "anchor.json"):
        from distribution.unified.anchor import resolve
        return resolve(_load(STATE / "anchor.json"), role, *transport)
    return transport


@dataclass(frozen=True, slots=True)
class _Record:
    role: str
    domain: str
    enrollment: str
    nonce: str
    generation: int
    boots: int
    revision: int
    grant: bool

    def encode(self):
        fields = asdict(self)
        # Corruption detection only. / 仅检测意外损坏。
        fields["sha256"] = _digest(json.dumps(fields, sort_keys=True).encode("ascii"))
        return json.dumps(fields, sort_keys=True).encode("ascii") + b"\n"


def _record(role):
    _directory(ROOT)
    raw = _load(ROOT / _FILE)
    fields = json.loads(raw)
    _check(type(fields) is dict)
    fields.pop("sha256", None)
    record = _Record(**fields)
    _check(record.encode() == raw and record.role == role and type(record.grant) is bool
           and re.fullmatch("[0-9a-f]{64}", record.nonce)
           and all(type(n) is int and 1 <= n <= _MAX
                   for n in (record.generation, record.boots, record.revision))
           and record.revision >= record.generation + record.boots - 1
           and (record.domain, record.enrollment) == _binding(role))
    return record


@contextmanager
def _writer():
    import fcntl  # Linux guest only. / 仅用于 Linux 来宾。

    info = _directory(ROOT)
    fd = os.open(ROOT, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        _check(os.path.samestat(info, os.fstat(fd)))
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


def _require_idle():
    # The directory lock excludes a new Core opener while we check its lifetime lease.
    # 检查账本生命周期锁期间，目录锁会阻止其他 Core 新开账本。
    import fcntl
    path = ROOT / "core.lock"
    info = path.lstat()
    _check(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid()
           and info.st_nlink == 1 and info.st_size == 0)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    try:
        _check(os.path.samestat(info, os.fstat(fd)))
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        os.close(fd)


def _save(record, directory):
    _check(record.revision <= _MAX)
    temporary = ROOT / ".identity.next"
    fd = os.open(temporary, os.O_WRONLY | os.O_EXCL | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as dest:
            dest.write(record.encode())
            dest.flush()
            os.fsync(dest.fileno())
        _private(temporary)
        os.replace(temporary, ROOT / _FILE)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
    try:
        os.fsync(directory)
    except OSError:
        raise IdentityError("identity publication uncertain") from None


class Identity:
    def __init__(self, record):
        self._current = record

    @property
    def device(self):
        return _digest(bytes.fromhex(self._current.nonce))[:16]

    @property
    def domain(self):
        return self._current.domain

    @property
    def enrollment(self):
        return self._current.enrollment

    @property
    def generation(self):
        return self._current.generation

    @property
    def boots(self):
        return self._current.boots

    @property
    def allowed(self):
        # Re-read before dispatch. A stale handle cannot silently adopt a new grant.
        # 派发前复读，旧句柄不会自动继承新授权。
        with _guard():
            return self._current.grant and _record(self._current.role) == self._current

    def _update(self, grant, rotate=False):
        with _guard(), _writer() as directory:
            old = self._current
            _check(old == _record(old.role))
            if rotate:
                new = replace(old, nonce=os.urandom(32).hex(), generation=old.generation + 1,
                              grant=False, revision=old.revision + 1)
                _check(new.nonce != old.nonce)
            else:
                new = replace(old, grant=grant, revision=old.revision + 1)
            _save(new, directory)
            self._current = new

    def allow(self):
        self._update(True)

    def revoke(self):
        self._update(False)

    def rotate(self):
        self._update(False, rotate=True)


def read(role):
    """Read without taking a second lock inside a Core transaction. / Core 事务内只读，不重复上锁。"""
    with _guard():
        return Identity(_record(role))


def boot(role):
    """PID 1 distinguishes a newly created session from recovery. / 由初始进程区分首次和恢复启动。"""
    with _guard(), _writer() as directory:
        domain, enrollment = _binding(role, verify=True)
        fresh = os.environ.get("RESIDENT_FRESH")
        entries = set(os.listdir(directory))
        if fresh == "1":
            _check(not entries)
            record = _Record(role, domain, enrollment, os.urandom(32).hex(), 1, 1, 1, role == "edge")
        else:
            _check(fresh == "0" and _FILE in entries and entries <= {_FILE, *_CORE})
            if "core.lock" in entries:
                _require_idle()
            previous = _record(role)
            _check((domain, enrollment) == (previous.domain, previous.enrollment))
            record = replace(previous, boots=previous.boots + 1, revision=previous.revision + 1)
        _save(record, directory)
        return Identity(record)
