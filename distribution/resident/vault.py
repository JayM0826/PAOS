"""Private host vault for the isolated pair. / 隔离双机实验的私有宿主存储。"""
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..assistant.run import STATE_SIZE, fresh_volume
from ..fabric import enroll, trust


_ROLES = ("desktop", "edge")
_CREDENTIALS = ("ca.crt", "peer.crt", "peer.key", "pins.json")
_MANIFEST = "vault.json"
_NEXT = ".vault.next"
_LIMIT = 32


class VaultError(RuntimeError):
    """No permission to launch or retry. / 不允许启动或重试。"""


class PublicationUncertain(VaultError):
    """Stop and inspect the new pair. / 停止并核查新卷对。"""


def _check(ok):
    if not ok:
        raise VaultError("resident vault denied")


@contextmanager
def _guard():
    try:
        yield
    except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.SubprocessError):
        raise VaultError("resident vault unavailable") from None


def _pin(value):
    return type(value) is str and re.fullmatch("[a-f0-9]{64}", value)


def _labels(devices, generation):
    _check(type(devices) is dict and set(devices) == (set(_ROLES) if generation else set())
           and all(type(v) is str and re.fullmatch("[a-f0-9]{16}", v) for v in devices.values())
           and len(set(devices.values())) == len(devices))


def _directory(path):
    info = path.lstat()
    _check(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.geteuid()
           and path.resolve(strict=True) == path)
    return info


def _locked(stack, folder, create):
    _check(sys.platform == "linux" and os.geteuid() != 0 and folder.is_absolute()
           and folder.name and ".." not in folder.parts and folder.name not in (_MANIFEST, _NEXT))
    import fcntl
    _directory(folder.parent)
    if create:
        # Never put a vault in an existing vault or enrollment.
        # 禁止在已有存储或身份目录中嵌套建库。
        for name in (_MANIFEST, _NEXT, "identity.json", "peer.key", "desktop.peer.key"):
            _check(not os.path.lexists(folder.parent / name))
        folder.mkdir(mode=0o700)
        parent = os.open(folder.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    info = _directory(folder)
    fd = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW)
    stack.callback(os.close, fd)
    _check(os.path.samestat(info, os.fstat(fd)))
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return fd


def _plain(path, limit):
    info = path.lstat()
    _check(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFREG | 0o600
           and info.st_nlink == 1 and 0 < info.st_size <= limit)
    return info


def _open(stack, path, limit):
    info = _plain(path, limit)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    stack.callback(os.close, fd)
    _check(os.path.samestat(info, os.fstat(fd)))
    return fd


def _read(path, limit=8192):
    with ExitStack() as stack:
        fd = _open(stack, path, limit)
        data = os.read(fd, limit + 1)
        _check(len(data) == os.fstat(fd).st_size <= limit)
        return data


def _write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        _check(stream.write(data) == len(data))
        stream.flush()
        os.fsync(fd)
        _check(os.path.samestat(_plain(path, len(data)), os.fstat(fd)))


def _encode(state):
    # The checksum detects accidental corruption. Host and account remain trusted.
    # 校验和用于检测意外损坏，宿主与本地账户仍受信任。
    data = json.dumps(state, sort_keys=True).encode("ascii")
    return json.dumps(dict(state=state, sha256=sha256(data).hexdigest()),
                      sort_keys=True).encode("ascii") + b"\n"


def _publish(folder, directory, state, previous=None):
    target = folder / _MANIFEST
    if previous is None:
        _write(target, _encode(state))
    else:
        _check(_read(target) == _encode(previous))
        _write(folder / _NEXT, _encode(state))
        os.replace(folder / _NEXT, target)
    os.fsync(directory)
    _check(_read(target) == _encode(state))


def _volume(role, generation):
    return f"{role}.{generation:02d}.img"


def _bytes(fd):
    info = os.fstat(fd)
    _check(stat.S_ISREG(info.st_mode) and info.st_size == STATE_SIZE)
    data = os.pread(fd, STATE_SIZE, 0)
    block = data[1024:2048]
    _check(len(data) == STATE_SIZE and block[56:60] == b"\x53\xef\x01\x00"
           and block[96] & 0x0c == 0 and block[120:136] == b"PAOSSTATE".ljust(16, b"\x00")
           and block[208:232] == bytes(16) + (8).to_bytes(4, "little") + bytes(4))
    return data


def _save_pair(folder, directory, generation, volumes, previous):
    digests = {}
    for role in _ROLES:
        _check(os.fstat(volumes[role]).st_nlink == 0)
        data = _bytes(volumes[role])
        digest = sha256(data).hexdigest()
        _check(digest not in previous.values() and digest not in digests.values())
        path = folder / _volume(role, generation)
        _write(path, data)
        with ExitStack() as stack:
            _check(sha256(_bytes(_open(stack, path, STATE_SIZE))).hexdigest() == digest)
        digests[role] = digest
    os.fsync(directory)
    return digests


def _enrollment(folder, root, *, expected=None, launch=True):
    """Keep the two leaf keys. No authority key or server credentials leave tmpfs.
    仅保留两端叶密钥，CA 私钥及服务器凭据不离开临时内存目录。
    """
    create = expected is None
    if create:
        enroll.provision(root, approve=True)
    files, bindings, peers = {}, {}, {}
    for role in _ROLES:
        work = root / role
        if not create:
            work.mkdir(mode=0o700)
        for name in _CREDENTIALS:
            key = role + "." + name
            src, dest = folder / key, work / name
            if create:
                src, dest = dest, src
            data = _read(src)
            files[key] = sha256(data).hexdigest()
            _check(create or expected[key] == files[key])
            _write(dest, data)
        # Keep this encoding identical to identity._binding, without changing guest globals.
        # 与 identity._binding 编码一致，不修改来宾全局变量。
        domain = files[role + ".ca.crt"]
        binding = "|".join(("resident-v1", role, domain, files[role + ".peer.crt"],
                            files[role + ".pins.json"]))
        bindings[role] = sha256(binding.encode("ascii")).hexdigest()
        trust.Trust(role, work)
        peers[role] = json.loads(_read(work / "pins.json"))
        if launch:
            subprocess.run(
                ["/usr/bin/openssl", "verify", "-no-CApath", "-no-CAstore", "-CAfile", "ca.crt",
                 "-x509_strict", "-check_ss_sig", "-purpose", "sslclient",
                 "-verify_hostname", role + ".paos.invalid", "peer.crt"],
                cwd=work, env={"OPENSSL_CONF": "/dev/null"}, check=True, timeout=10,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _check(files["desktop.ca.crt"] == files["edge.ca.crt"])
    for local, remote in (("desktop", "edge"), ("edge", "desktop")):
        _check(peers[local]["peers"][remote] == peers[remote]["local"][1])
    return files, bindings


@dataclass(frozen=True, repr=False)
class Snapshot:
    generation: int
    dirty: bool
    image_sha256: str
    micro_sha256: str
    devices: dict
    domain: str
    enrollments: dict
    volumes: dict
    images: dict


def _load(stack, path, root, launch):
    raw = _read(path / _MANIFEST)
    state = json.loads(raw)["state"]
    _check(type(state) is dict and set(state) == {"v", "generation", "dirty", "image_sha256",
           "micro_sha256", "devices", "files", "images"} and raw == _encode(state))
    generation = state["generation"]
    _check(type(state["v"]) is int and state["v"] == 1 and type(state["dirty"]) is bool
           and type(generation) is int and 0 <= generation <= _LIMIT
           and _pin(state["image_sha256"]) and _pin(state["micro_sha256"]))
    if launch:
        _check(not state["dirty"] and generation < _LIMIT)
    _labels(state["devices"], generation)
    names = {_MANIFEST, *(_volume(role, generation) for role in _ROLES)}
    names.update(role + "." + name for role in _ROLES for name in _CREDENTIALS)
    with os.scandir(path) as entries:
        for item in entries:
            _check(item.name in names)
            names.remove(item.name)
    _check(not names and type(state["files"]) is dict)
    files, bindings = _enrollment(path, root, expected=state["files"], launch=launch)
    _check(state["files"] == files)
    volumes, images = {}, {}
    for role in _ROLES:
        fd = volumes[role] = _open(stack, path / _volume(role, generation), STATE_SIZE)
        images[role] = sha256(_bytes(fd)).hexdigest()
    _check(images == state["images"] and images["desktop"] != images["edge"])
    info = Snapshot(generation, state["dirty"], state["image_sha256"], state["micro_sha256"],
                    dict(state["devices"]), files["desktop.ca.crt"], bindings, volumes, images)
    return state, info


def _private(stack):
    return Path(stack.enter_context(TemporaryDirectory(dir="/dev/shm"))).resolve()


@contextmanager
def inspect(path):
    """Read only the last complete pair. A dirty snapshot grants no authority.
    只读最近完整卷对，未决状态不授予任何操作权限。
    """
    with ExitStack() as stack:
        with _guard():
            folder = Path(path)
            _locked(stack, folder, False)
            _, info = _load(stack, folder, _private(stack), False)
        yield info


class _Session:
    def __init__(self, stack, folder, directory, root, state, info):
        self._folder, self._directory, self._state = folder, directory, state
        self._original = info.volumes
        self.root, self.domain = root, info.domain
        self.generation, self.devices = info.generation, info.devices
        self._phase = "ready"
        self._volumes = {}
        for role, fd in info.volumes.items():
            stream = stack.enter_context(os.fdopen(os.memfd_create("resident-" + role), "w+b"))
            data = _bytes(fd)
            # Validate the actual launch bytes, even after a successful inspection.
            # 首次核查通过后，仍须验证实际交给来宾的字节。
            _check(sha256(data).hexdigest() == state["images"][role])
            _check(stream.write(data) == len(data))
            stream.seek(0)
            self._volumes[role] = stream.fileno()

    @property
    def volumes(self):
        return dict(self._volumes)

    def begin(self):
        with _guard():
            _check(self._phase == "ready")
            self._phase = "blocked"
            dirty = dict(self._state, dirty=True)
            _publish(self._folder, self._directory, dirty, self._state)
            self._state = dirty
            self._phase = "running"

    def commit(self, devices):
        with _guard():
            _check(self._phase == "running")
            self._phase = "blocked"
            generation = self._state["generation"] + 1
            _labels(devices, generation)
            _check(not self._state["devices"] or devices == self._state["devices"])
            images = _save_pair(self._folder, self._directory, generation, self.volumes,
                                self._state["images"])
            # Point to both new images durably before retiring either old image.
            # 新卷对的指针持久化之后才能清理任一旧卷。
            staged = dict(self._state, generation=generation, images=images, devices=dict(devices))
            _publish(self._folder, self._directory, staged, self._state)
            for role, fd in self._original.items():
                old = self._folder / _volume(role, generation - 1)
                _check(os.path.samestat(_plain(old, STATE_SIZE), os.fstat(fd)))
                old.unlink()
            os.fsync(self._directory)
            clean = dict(staged, dirty=False)
            try:
                _publish(self._folder, self._directory, clean, staged)
            except (OSError, VaultError):
                # A rename can be visible before its directory sync fails. Mark
                # the same new generation dirty again if the clean record matches.
                # 替换可能先于目录同步失败而可见。仅对匹配的新代次重新标记未决。
                try:
                    if _read(self._folder / _MANIFEST) == _encode(clean):
                        _publish(self._folder, self._directory, staged, clean)
                except (OSError, VaultError):
                    raise PublicationUncertain("vault publication and quarantine uncertain") from None
                raise PublicationUncertain("vault publication uncertain") from None
            self.generation, self.devices = generation, dict(devices)
            self._phase = "committed"


@contextmanager
def session(path, image_sha256, micro_sha256, *, create=False, approve=False):
    """Explicit private creation or recovery. Start no guest before begin() returns.
    显式创建或重开私有库。begin() 成功返回前不得启动任何来宾。
    """
    with ExitStack() as stack:
        with _guard():
            _check(approve is True and type(create) is bool and _pin(image_sha256) and _pin(micro_sha256))
            path = Path(path)
            directory = _locked(stack, path, create)
            if create:
                with ExitStack() as seed:
                    work = _private(seed)
                    files, _ = _enrollment(path, work)
                    volumes = {role: fresh_volume(seed, work / role) for role in _ROLES}
                    images = _save_pair(path, directory, 0, volumes, {})
                    _publish(path, directory, dict(v=1, generation=0, dirty=False, devices={},
                             image_sha256=image_sha256, micro_sha256=micro_sha256,
                             files=files, images=images))
            root = _private(stack)
            state, info = _load(stack, path, root, True)
            _check(info.image_sha256 == image_sha256 and info.micro_sha256 == micro_sha256)
            current = _Session(stack, path, directory, root, state, info)
        try:
            yield current
        finally:
            current._phase = "closed"
