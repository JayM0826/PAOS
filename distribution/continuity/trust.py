"""Disposable local proof of key possession. / 一次性本地密钥持有证明。"""

import hashlib
import os
from pathlib import Path
import socket
import ssl
import stat
import subprocess
from tempfile import TemporaryDirectory


def _clients() -> tuple[str, ...]:
    return ("user", "user2", "device", "device2")


def _private(path: Path, mode: int) -> None:
    info = path.lstat()
    if info.st_uid != os.geteuid() or info.st_mode != mode:
        raise PermissionError
    if stat.S_ISREG(mode) and (info.st_nlink != 1 or not 0 < info.st_size <= 8192):
        raise PermissionError


def _issue(folder: Path, name: str, serial: int, profile: str, *issuer: str) -> None:
    # Keep the fabric lab's fixed OpenSSL profile, separating client and server use.
    # 沿用 fabric 实验的固定 OpenSSL 配置，分开客户端与服务端用途。
    (folder / "cert.cnf").write_text(
        "[req]\ndistinguished_name=dn\n[dn]\n[profile]\nsubjectKeyIdentifier=hash\n"
        + profile, encoding="ascii")
    subprocess.run(
        ["/usr/bin/openssl", "req", "-config", "cert.cnf", "-new", "-x509",
         "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc",
         "-extensions", "profile", "-sha256", "-days", "1", "-set_serial", str(serial),
         "-subj", f"/CN={name}", "-keyout", name + ".key", "-out", name + ".crt", *issuer],
        cwd=folder, env={"OPENSSL_CONF": "cert.cnf"}, umask=0o077, timeout=10, check=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def provision(root: Path) -> None:
    """Create a private one-day lab PKI. / 创建私有实验凭据，有效期一天。"""
    try:
        root.mkdir(mode=0o700, exist_ok=True)
        _private(root, stat.S_IFDIR | 0o700)
        if any(root.iterdir()):
            raise PermissionError
        with TemporaryDirectory(dir=root) as workspace:
            folder = Path(workspace)
            _issue(folder, "ca", 1, "basicConstraints=critical,CA:true,pathlen:0\n"
                   "keyUsage=critical,keyCertSign\n")
            for serial, name in enumerate(("bridge", *_clients()), 2):
                usage = "serverAuth" if name == "bridge" else "clientAuth"
                _issue(folder, name, serial, "basicConstraints=critical,CA:false\n"
                       "keyUsage=critical,digitalSignature\nauthorityKeyIdentifier=keyid:always\n"
                       f"extendedKeyUsage=critical,{usage}\nsubjectAltName=DNS:{name}.paos.invalid\n",
                       "-CA", "ca.crt", "-CAkey", "ca.key")
            # Publish only complete fixtures. / 仅发布完整的测试凭据。
            (folder / "ca.key").unlink()
            (folder / "cert.cnf").unlink()
            folder.rename(root / "pki")
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError("lab enrollment failed") from None


def _context(folder: Path, name: str, *, server: bool) -> ssl.SSLContext:
    cert, key = folder / (name + ".crt"), folder / (name + ".key")
    ca = folder / "ca.crt"
    for path in (ca, cert, key):
        _private(path, stat.S_IFREG | 0o600)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.verify_flags |= ssl.VERIFY_X509_STRICT
    if server:
        ctx.num_tickets = 0
    else:
        ctx.hostname_checks_common_name = False
    ctx.load_verify_locations(cafile=ca)
    ctx.load_cert_chain(cert, key, password=b"")
    return ctx


def _handshake(client: ssl.SSLSocket, server: ssl.SSLSocket) -> None:
    # In TLS 1.3 the client can finish before the server rejects it. Drive both ends.
    # TLS 1.3 客户端可能在服务端拒绝前完成握手，必须等待两端都成功。
    waiting = [client, server]
    for _ in range(8):
        for end in waiting.copy():
            try:
                end.do_handshake()
            except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
                continue
            waiting.remove(end)
        if not waiting:
            return
    raise PermissionError


def _observe(end: ssl.SSLSocket, expected: str) -> str:
    if (end.version() != "TLSv1.3" or end.session_reused
            or end.context.verify_mode != ssl.CERT_REQUIRED
            or (end.getpeercert() or {}).get("subjectAltName") != (
                ("DNS", expected + ".paos.invalid"),)):
        raise PermissionError
    der = end.getpeercert(binary_form=True)
    if not der:
        raise PermissionError
    return hashlib.sha256(der).hexdigest()


def prove(root: Path, name: str) -> str:
    """Observe the verified client's DER digest. / 提取已认证客户端的 DER 证书摘要。"""
    try:
        if type(name) is not str or name not in _clients():
            raise PermissionError
        _private(root, stat.S_IFDIR | 0o700)
        folder = root / "pki"
        _private(folder, stat.S_IFDIR | 0o700)
        client = _context(folder, name, server=False)
        server = _context(folder, "bridge", server=True)
        left, right = socket.socketpair(socket.AF_UNIX)
        with left, right:
            left.setblocking(False)
            right.setblocking(False)
            with client.wrap_socket(left, server_hostname="bridge.paos.invalid",
                                    do_handshake_on_connect=False) as outgoing, \
                    server.wrap_socket(right, server_side=True,
                                       do_handshake_on_connect=False) as incoming:
                _handshake(outgoing, incoming)
                _observe(outgoing, "bridge")
                return _observe(incoming, name)
    except (OSError, ValueError):
        raise RuntimeError("lab authentication failed") from None
