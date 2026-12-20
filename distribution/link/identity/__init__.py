"""Private Linux lab certificate store. / Linux 私有实验室证书库。"""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import ssl
import stat
import subprocess
from tempfile import TemporaryDirectory


_ROLES = ("full", "edge")
_FILES = {role + suffix for role in ("ca", *_ROLES) for suffix in (".pem", ".key")}
_FLAGS = os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
_STATE = "identity.json"
_ROOT_PIN = "authority.sha256"


class RevokedError(RuntimeError):
    """A fully validated store records a revoked role. / 已验证的库明确记录撤销。"""


class PublicationUncertainError(RuntimeError):
    """Rename succeeded but durability or cleanup failed. / 已替换，同步或清理失败。"""


def _require(ok):
    if not ok:
        raise ValueError


@contextmanager
def _guard():
    visible = False

    def published():
        nonlocal visible
        visible = True

    try:
        _require(os.geteuid() != 0)
        yield published
    except (ValueError, OSError, subprocess.SubprocessError, TypeError, RecursionError):
        if visible:
            raise PublicationUncertainError("lab identity published, inspect before retry") from None
        raise RuntimeError("lab identity denied") from None


def _private(path, mode):
    info = path.lstat()
    _require(info.st_uid == os.geteuid() and info.st_mode == mode)
    return info


def _entry(path):
    path = Path(path).absolute()
    _require(path.name and ".." not in path.parts and
             path.parent.resolve(strict=True) == path.parent)
    _private(path.parent, stat.S_IFDIR | 0o700)
    # Never nest a store or an export inside another credentials directory.
    # 禁止在已有凭据目录内嵌套身份库或导出。
    reserved = {_STATE, _ROOT_PIN, "ca.pem", "cert.pem", "key.pem", "peer.sha256"}
    _require(path.name not in reserved and reserved.isdisjoint(os.listdir(path.parent)))
    return path


def _fresh(path):
    _require(not os.path.lexists(path))


def _sync(directory):
    fd = os.open(directory, _FLAGS | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _read(path, limit):
    info = _private(path, stat.S_IFREG | 0o600)
    _require(info.st_nlink == 1 and 0 < info.st_size <= limit)
    with open(path, "rb", opener=lambda p, f: os.open(p, f | _FLAGS)) as src:
        _require(os.path.samestat(info, os.fstat(src.fileno())))
        data = src.read(limit + 1)
    _require(len(data) == info.st_size)
    return data


def _write(path, data):
    with open(path, "xb", opener=lambda p, f: os.open(p, f | _FLAGS, 0o600)) as dest:
        _require(dest.write(data) == len(data))
        dest.flush()
        os.fsync(dest.fileno())
    _private(path, stat.S_IFREG | 0o600)


def _ssl(directory, *args):
    return subprocess.run(
        ["/usr/bin/openssl", *args], cwd=directory, env={"OPENSSL_CONF": "/dev/null"},
        check=True, timeout=10, umask=0o077, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def _issue(work, role):
    profile = ("[req]\ndistinguished_name=dn\n[dn]\n[profile]\n"
               "subjectKeyIdentifier=hash\n")
    issuer = []
    if role == "ca":
        profile += "basicConstraints=critical,CA:true,pathlen:0\nkeyUsage=critical,keyCertSign\n"
    else:
        eku = "clientAuth" if role == "full" else "serverAuth"
        profile += ("basicConstraints=critical,CA:false\nkeyUsage=critical,digitalSignature\n"
                    "authorityKeyIdentifier=keyid:always\n"
                    f"extendedKeyUsage=critical,{eku}\nsubjectAltName=DNS:{role}.paos.invalid\n")
        issuer = ["-CA", "ca.pem", "-CAkey", "ca.key"]
    config = role + ".cnf"
    _write(work / config, profile.encode("ascii"))
    serial = str(1 + secrets.randbelow(2**128 - 1))
    _ssl(work, "req", "-new", "-x509", "-config", config, "-extensions", "profile",
         "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc",
         "-sha256", "-days", "365" if role == "ca" else "30", "-set_serial", serial,
         "-subj", "/CN=" + role + ".paos.invalid", "-out", role + ".pem",
         "-keyout", role + ".key", *issuer)


def _pin(pem):
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


def _validate(work):
    files = {}
    for name in _FILES:
        value = _read(work / name, 4096)
        label = b"PRIVATE KEY" if name.endswith(".key") else b"CERTIFICATE"
        _require(re.fullmatch(b"-----BEGIN " + label + b"-----\n[a-zA-Z0-9+/=\n]+"
                              b"-----END " + label + b"-----\n", value))
        files[name] = value.decode("ascii")
    _require(_ssl(work, "x509", "-in", "ca.pem", "-pubkey", "-noout") ==
             _ssl(work, "pkey", "-in", "ca.key", "-pubout"))
    for role, purpose in (("full", "sslclient"), ("edge", "sslserver")):
        _ssl(work, "verify", "-no-CApath", "-no-CAstore", "-CAfile", "ca.pem",
             "-x509_strict", "-check_ss_sig", "-purpose", purpose,
             "-verify_hostname", role + ".paos.invalid", role + ".pem")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(work / (role + ".pem"), work / (role + ".key"), password=b"")
    return files


def _encode(state):
    # A checksum detects accidental damage. The private workspace is the trust boundary.
    # 校验和检测意外损坏，信任边界为私有工作区。
    plain = json.dumps(state, sort_keys=True, separators=(",", ":")).encode("ascii")
    return json.dumps({"sha256": hashlib.sha256(plain).hexdigest(), "state": state},
                      sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n"


def _publish(folder, target, published):
    _private(folder, stat.S_IFDIR | 0o700)
    _sync(folder)
    _fresh(target)
    folder.rename(target)
    published()
    _sync(target.parent)


def create(root):
    """Enroll two new lab peers. Never replace an existing store. / 只创建新库。"""
    with _guard() as published:
        root = _entry(root)
        _fresh(root)
        with TemporaryDirectory(dir=root.parent) as tmp:
            work = Path(tmp)
            for role in ("ca", *_ROLES):
                _issue(work, role)
            files = _validate(work)
            stage = work / "new"
            stage.mkdir(mode=0o700)
            _write(stage / _ROOT_PIN, (_pin(files["ca.pem"]) + "\n").encode("ascii"))
            _write(stage / _STATE, _encode(dict(v=1, generation=1, revoked=None, files=files)))
            _publish(stage, root, published)


@contextmanager
def _store(root):
    root = _entry(root)
    info = _private(root, stat.S_IFDIR | 0o700)
    fd = os.open(root, _FLAGS | os.O_DIRECTORY)
    try:
        _require(os.path.samestat(info, os.fstat(fd)))
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _require(set(os.listdir(fd)) == {_ROOT_PIN, _STATE})
        data = _read(root / _STATE, 32768)
        envelope = json.loads(data)
        _require(type(envelope) is dict)
        state = envelope.get("state")
        _require(type(state) is dict and set(state) == {"v", "generation", "revoked", "files"}
                 and _encode(state) == data and type(state["v"]) is int and state["v"] == 1
                 and type(state["generation"]) is int and 1 <= state["generation"] < 2**63
                 and (state["revoked"] is None or
                      (state["revoked"] in _ROLES and state["generation"] > 1)))
        files = state["files"]
        _require(type(files) is dict and set(files) == _FILES)
        with TemporaryDirectory(dir=root.parent) as tmp:
            work = Path(tmp)
            for name, pem in files.items():
                _require(type(pem) is str)
                _write(work / name, pem.encode("ascii"))
            _require(_validate(work) == files)
            _require(_read(root / _ROOT_PIN, 65) ==
                     (_pin(files["ca.pem"]) + "\n").encode("ascii"))
            if state["revoked"] is not None:
                raise RevokedError("lab identity revoked")
            yield root, work, state
    finally:
        os.close(fd)


def reopen(root):
    """Check both identities before returning public pins. / 复核双端身份后返回公钥证书摘要。"""
    with _guard(), _store(root) as (_, _, state):
        return {role: _pin(state["files"][role + ".pem"]) for role in _ROLES}


def _update(root, role, revoke_only):
    with _guard() as published, _store(root) as (root, work, state):
        _require(type(role) is str and role in _ROLES and state["generation"] < 2**63 - 1)
        if revoke_only:
            state["revoked"] = role
        else:
            old = state["files"][role + ".pem"]
            _issue(work, role)
            state["files"] = _validate(work)
            _require(old != state["files"][role + ".pem"])
        state["generation"] += 1
        _write(work / "next", _encode(state))
        os.replace(work / "next", root / _STATE)
        published()
        _sync(root)


def rotate(root, role):
    """Replace a leaf key and certificate together. / 同时更新叶证书及其私钥。"""
    _update(root, role, False)


def revoke(root, role):
    """Terminally block the pair. / 任意一端撤销后，双端均禁止继续导出。"""
    _update(root, role, True)


def export(root, role, dest):
    """Publish only the selected identity and peer pin. / 只交付本端凭据及对端证书摘要。"""
    with _guard() as published, _store(root) as (root, _, state):
        _require(type(role) is str and role in _ROLES)
        dest = _entry(dest)
        _require(root not in dest.parents)
        _fresh(dest)
        other = "edge" if role == "full" else "full"
        files = state["files"]
        with TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / "export"
            stage.mkdir(mode=0o700)
            for name, key in (("ca.pem", "ca.pem"), ("cert.pem", role + ".pem"),
                              ("key.pem", role + ".key")):
                _write(stage / name, files[key].encode("ascii"))
            _write(stage / "peer.sha256", (_pin(files[other + ".pem"]) + "\n").encode("ascii"))
            _publish(stage, dest, published)
