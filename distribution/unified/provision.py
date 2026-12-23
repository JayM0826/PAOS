"""Offline paired lab volumes. No device paths. / 离线配发双端实验卷，不使用设备路径。"""
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import ssl
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import time_ns
from typing import NamedTuple

from ..fabric import enroll, trust
from ..resident import inspect_store as disk
from . import anchor, lifetime


ROLES = ("desktop", "edge")
SIZE = 32 << 20
_FILES = ("ca.crt", "peer.crt", "peer.key", "pins.json")
_MARKER = "PAOS-ASSIST-60"
_ROOT = {".": "040755/0/0", "..": "040755/0/0", "lost+found": "040700/0/0",
         "enroll": "040700/0/0", "users": "040700/1101/1101"}
_ENROLL = {".": _ROOT["enroll"], "..": _ROOT["."],
           **dict.fromkeys(("role", *_FILES), "100600/0/0")}


class ProvisionError(RuntimeError):
    """No launch or retry authority. / 不允许启动或重试。"""


def _require(ok):
    if not ok:
        raise ProvisionError("unified provision denied")


@contextmanager
def _guard():
    try:
        yield
    except (OSError, ValueError, TypeError, KeyError, RecursionError,
            subprocess.SubprocessError, disk.InspectionError):
        raise ProvisionError("unified provision unavailable") from None


class LaunchWindow:
    """One trusted clock floor from provisioning through boot. / 配发至启动共用时钟下限。"""

    def __init__(self, mode):
        with _guard():
            lifetime.required_seconds(mode)
            self._mode = mode
            self._previous = 0
            self._validity = None
            self._sample()

    def _sample(self):
        now = time_ns()
        _require(type(now) is int and now >= self._previous)
        seconds = lifetime.utc_second(now // 1_000_000_000)
        self._previous = now
        return seconds

    def _check(self, validity):
        previous = self._previous // 1_000_000_000
        return lifetime.preflight(self._mode, validity, now=self._sample(), previous=previous)

    def recheck(self):
        """Only while open_pair holds both locks. / 仅在双卷持锁时复核。"""
        with _guard():
            _require(self._validity is not None)
            return self._check(self._validity)


def _begin(window):
    if window is None:
        return LaunchWindow("once")
    _require(type(window) is LaunchWindow and window._validity is None)
    window._sample()
    return window


def _directory(path):
    info = path.lstat()
    _require(path.resolve(strict=True) == path and info.st_uid == os.geteuid()
             and info.st_mode == stat.S_IFDIR | 0o700)
    return info


def _parent(root):
    _require(sys.platform == "linux" and os.geteuid() != 0 and isinstance(root, Path) and root.is_absolute()
             and root.name and ".." not in root.parts)
    _directory(root.parent)
    _require(not root.is_relative_to(Path(__file__).resolve().parents[2]))
    _require(not any(os.path.lexists(path / name) for path in root.parents
                     for name in (".git", "manifest.json", "paos-live-x86_64.img")))
    _require(not any(os.path.lexists(root.parent / name) for name in
                     ("vault.json", "identity.json", "peer.key", "desktop.img", "edge.img")))


def _write(path, data, mode=0o600):
    with path.open("xb") as out:
        os.fchmod(out.fileno(), mode)
        _require(out.write(data) == len(data))
        out.flush()
        os.fsync(out.fileno())


def _build(folder, role):
    # mkfs and debugfs only write this freshly allocated anonymous file.
    # 格式化和属主设置仅写入本次新建的匿名内存文件。
    tree = folder / ("seed-" + role)
    tree.mkdir(mode=0o755)
    tree.chmod(0o755)
    (tree / "users").mkdir(mode=0o700)
    (tree / "enroll").mkdir(mode=0o700)
    _write(tree / _MARKER, b"PAOS-ASSIST-60\n", 0o644)
    _write(tree / "enroll/role", (role + "\n").encode("ascii"))
    for name in _FILES:
        _write(tree / "enroll" / name, (folder / role / name).read_bytes())
    owners = {"/users": 1101, "/enroll": 0, "/" + _MARKER: 0}
    owners.update(("/enroll/" + name, 0) for name in ("role", *_FILES))
    commands = "".join(f"set_inode_field {name} {field} {uid}\n"
                       for name, uid in owners.items() for field in ("uid", "gid"))
    with os.fdopen(os.memfd_create("unified-seed"), "w+b") as image:
        fd = image.fileno()
        os.ftruncate(fd, SIZE)
        target = f"/proc/self/fd/{fd}"
        options = dict(pass_fds=(fd,), timeout=20, check=True, cwd="/", env={"LC_ALL": "C"},
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["/usr/sbin/mkfs.ext4", "-q", "-L", "PAOSSTATE", "-E",
                        "root_owner=0:0,nodiscard,lazy_itable_init=0,lazy_journal_init=0",
                        "-d", tree, target], stdin=subprocess.DEVNULL, **options)
        subprocess.run(["/usr/sbin/debugfs", "-w", "-f", "-", target],
                       input=commands.encode("ascii"), **options)
        data = os.pread(fd, SIZE, 0)
        _require(len(data) == os.fstat(fd).st_size == SIZE)
        return data


def _cat(fd, folder, sizes, name):
    _require(0 < sizes[name] <= 8192)
    value = disk._tool(fd, "cat " + folder + name)
    _require(len(value) == sizes[name])
    return value


class _Credentials(NamedTuple):
    domain: str
    binding: str
    pins: dict
    dates: dict
    issuer: str


def _user_files(fd, users):
    mode = "100600/1101/1101"
    try:
        return _optional(fd, "/users", users, "notes.json", mode)
    except disk.InspectionError:
        return _optional(fd, "/users", {**users, "files.json": mode}, "notes.json", mode)


def _optional(fd, folder, required, name, mode):
    # Both alternatives are exact allowlists on the same sealed snapshot.
    # 同一密封快照只接受两种精确的目录结构。
    try:
        return disk._listing(fd, folder, required)
    except disk.InspectionError:
        return disk._listing(fd, folder, {**required, name: mode})


def _credentials(fd, role, launch, *, renewal=False):
    import fcntl
    required = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
    _require(role in ROLES and os.fstat(fd).st_size == SIZE
             and fcntl.fcntl(fd, fcntl.F_GET_SEALS) & required == required)
    sizes = _optional(fd, "/enroll", _ENROLL, "anchor.json", "100600/0/0")
    _require(_cat(fd, "/enroll/", sizes, "role") == (role + "\n").encode("ascii"))
    data = {key: _cat(fd, "/enroll/", sizes, key) for key in _FILES}
    with TemporaryDirectory(dir="/dev/shm") as tmp:
        work = Path(tmp).resolve()
        for name, raw in data.items():
            _write(work / name, raw)
        _require(re.fullmatch(rb"-----BEGIN PRIVATE KEY-----\n[A-Za-z0-9+/=\n]+"
                              rb"-----END PRIVATE KEY-----\n", data["peer.key"]))
        trust.Trust(role, work)
        opts = dict(cwd=work, env={"OPENSSL_CONF": "/dev/null"}, check=True, timeout=10,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dates = {}
        for name in ("ca.crt", "peer.crt"):
            der = ssl.PEM_cert_to_DER_cert(data[name].decode("ascii"))
            _require(ssl.DER_cert_to_PEM_cert(der).encode("ascii") == data[name])
            if launch and not renewal:
                subprocess.run(["/usr/bin/openssl", "x509", "-in", name,
                                "-checkend", str(lifetime.FLOOR_SECONDS), "-noout"], **opts)
        for purpose in ("sslclient", "sslserver"):
            subprocess.run(["/usr/bin/openssl", "verify", "-no-CApath", "-no-CAstore",
                            "-CAfile", "ca.crt", "-x509_strict", "-check_ss_sig", "-purpose",
                            purpose, "-verify_hostname", role + ".paos.invalid", "peer.crt"], **opts)
        if launch:
            for name in ("ca.crt", "peer.crt"):
                result = subprocess.run(["/usr/bin/openssl", "x509", "-in", name,
                                         "-noout", "-dates", "-dateopt", "iso_8601"],
                                        **dict(opts, stdout=subprocess.PIPE))
                dates[name] = lifetime.certificate_dates(result.stdout)
    # Match the guest's stable enrollment without rebinding its module globals.
    # 保持与来宾相同的登记编码，不更改来宾模块全局变量。
    transport = anchor.wire(role, data)
    logical = transport
    if "anchor.json" in sizes:
        logical = anchor.resolve(_cat(fd, "/enroll/", sizes, "anchor.json"), role, *transport)
    return _Credentials(*logical, json.loads(data["pins.json"]), dates, transport[0])


def enrollment(fd, role):
    """Return public domain and enrollment digests from a checked, sealed volume.
    从已核验且密封的卷读取域与登记摘要。
    """
    with _guard():
        return _credentials(fd, role, False)[:2]


def _check_disk(fd, role, fresh, *, renewal=False):
    disk._tool(fd)
    expected = {**_ROOT, _MARKER: "100644/0/0"} if fresh else {**_ROOT, **disk._ROOT}
    root = disk._listing(fd, "/", expected)
    disk._listing(fd, "/lost+found", {".": _ROOT["lost+found"], "..": _ROOT["."]})
    marker = _MARKER if fresh else "PAOS-RESIDENT-90"
    _require(_cat(fd, "/", root, marker) == b"PAOS-ASSIST-60\n")
    users = {".": _ROOT["users"], "..": _ROOT["."]}
    if not fresh:
        _require(_cat(fd, "/", root, ".resident-role") == (role + "\n").encode("ascii"))
        session = disk._listing(fd, "/session", disk._SESSION)
        _require(session["core.lock"] == 0 and 0 < session["identity.json"] <= 8192
                 and 0 < session["core.db"] <= 8 << 20)
        if role == "desktop":
            users["reports.json"] = "100600/1101/1101"
    if fresh:
        disk._listing(fd, "/enroll", _ENROLL)
    sizes = (_user_files(fd, users)
             if "reports.json" in users else disk._listing(fd, "/users", users))
    if "files.json" in sizes:
        _require(0 < sizes["files.json"] <= 4096)
    if "notes.json" in sizes:
        _require(0 < sizes["notes.json"] <= 1024)
    if "reports.json" in sizes:
        _require(0 < sizes["reports.json"] <= 524288)
    return _credentials(fd, role, True, renewal=renewal)


def _disk(path):
    info = path.lstat()
    _require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFREG | 0o600
             and info.st_nlink == 1 and info.st_size == SIZE)
    return info


def _lock(stack, path, info, flags):
    import fcntl
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NOCTTY | os.O_NONBLOCK)
    stack.callback(os.close, fd)
    _require(os.path.samestat(info, os.fstat(fd)))
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return fd


def _pair(stack, root, pins, fresh, writable, window, *, renewal=False):
    _require(type(renewal) is bool and not (renewal and (fresh or writable)))
    _parent(root)
    _require(type(fresh) is bool and type(pins) is dict and pins.keys() == set(ROLES)
             and all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in pins.values())
             and pins["desktop"] != pins["edge"])
    directory = _lock(stack, root, _directory(root), os.O_DIRECTORY)
    with os.scandir(directory) as entries:
        allowed = {role + ".img" for role in ROLES}
        for entry in entries:
            _require(entry.name in allowed)
            allowed.remove(entry.name)
        _require(not allowed)
    files, records = {}, {}
    for role in ROLES:
        path = root / (role + ".img")
        info = _disk(path)
        fd = _lock(stack, path, info, os.O_RDWR if writable else os.O_RDONLY)
        files[role] = fd
        with (open(f"/proc/self/fd/{fd}", "rb") as source,
              os.fdopen(os.memfd_create("unified-check", os.MFD_ALLOW_SEALING), "w+b") as snapshot):
            _require(os.path.samestat(info, os.fstat(source.fileno())))
            disk._image(source.fileno(), snapshot.fileno(), pins[role])
            records[role] = (_check_disk(snapshot.fileno(), role, fresh, renewal=True) if renewal
                             else _check_disk(snapshot.fileno(), role, fresh))
    ca = records["desktop"].dates["ca.crt"]
    _require(records["desktop"].issuer == records["edge"].issuer)
    _require(records["desktop"].domain == records["edge"].domain and ca == records["edge"].dates["ca.crt"])
    validity = {"ca": ca}
    for role, peer in (("desktop", "edge"), ("edge", "desktop")):
        _require(records[role].pins["peers"][peer] == records[peer].pins["local"][1])
        validity[role] = records[role].dates["peer.crt"]
        fd = files[role]
        info = os.fstat(fd)
        _require(os.path.samestat(_disk(root / (role + ".img")), info)
                 and sha256(os.pread(fd, SIZE, 0)).hexdigest() == pins[role])
        # A previous volume write also sets a lower bound across invocations.
        # 跨次启动时，上次写卷的时间也构成下限。
        window._previous = max(window._previous, info.st_mtime_ns)
    _require(os.path.samestat(_directory(root), os.fstat(directory)))
    try:
        window._check(validity)
    except lifetime.RenewalRequired:
        if not renewal:
            raise
    return files, validity


@contextmanager
def open_pair(root: Path, pins, *, fresh=False, window=None):
    """Hold both verified writable file descriptors until the two guests have exited.
    双端退出前持续独占两个经过核验的可写文件描述符。
    """
    with ExitStack() as stack:
        with _guard():
            window = _begin(window)
            volumes, window._validity = _pair(stack, root, pins, fresh, True, window)
        try:
            yield volumes
        finally:
            window._validity = None


def validate(root: Path, pins, *, fresh=True, window=None, renewal=False):
    """Read-only pair verification. / 停机核验。续期检查不授予启动权。"""
    with _guard(), ExitStack() as stack:
        _, validity = _pair(stack, root, pins, fresh, False, _begin(window), renewal=renewal)
        return validity


def create(root: Path, *, window=None):
    """Create a private pair exactly once and return the verified seed digests.
    仅在全新私有目录中创建一对镜像，返回核验过的初始摘要。
    """
    with _guard(), ExitStack() as stack:
        window = _begin(window)
        _parent(root)
        parent = _lock(stack, root.parent, _directory(root.parent), os.O_DIRECTORY)
        root.mkdir(mode=0o700)
        os.fsync(parent)
        _directory(root)
        pins = {}
        with TemporaryDirectory(dir="/dev/shm") as tmp:
            folder = Path(tmp).resolve()
            enroll.provision(folder, approve=True)
            for role in ROLES:
                data = _build(folder, role)
                pins[role] = sha256(data).hexdigest()
                _write(root / (role + ".img"), data)
                del data
        directory = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        validate(root, pins, window=window)
        return pins
