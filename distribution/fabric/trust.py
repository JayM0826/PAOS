"""Guest mutual TLS and session-local admission. / 来宾双向认证与会话准入。"""

import hashlib
import json
import os
from pathlib import Path
import socket
import ssl
import stat
from threading import Lock
from weakref import WeakSet

PEERS = {"desktop": ("server", "edge"), "edge": ("desktop",), "server": ("desktop",)}
TIMEOUT = 5.0


def fingerprint(cert: bytes) -> str:
    return hashlib.sha256(cert).hexdigest()


def _private(path: Path, mode: int) -> None:
    info = path.lstat()
    if info.st_uid != os.geteuid() or info.st_mode != mode:
        raise PermissionError("expected private enrollment")


def _pins(role: str, root: Path) -> dict[str, str]:
    if type(role) is not str or role not in PEERS:
        raise PermissionError("unknown local role")
    _private(root, stat.S_IFDIR | 0o700)
    for name in ("pins.json", "ca.crt", "peer.crt", "peer.key"):
        _private(root / name, stat.S_IFREG | 0o600)
    raw = (root / "pins.json").read_text(encoding="ascii")
    manifest = json.loads(raw)
    if (not isinstance(manifest, dict) or set(manifest) != {"local", "peers"}
            or raw != json.dumps(manifest, sort_keys=True)
            or not isinstance(manifest["peers"], dict)
            or set(manifest["peers"]) != set(PEERS[role])):
        raise PermissionError("invalid enrollment")
    pins = manifest["peers"]
    own = ssl.PEM_cert_to_DER_cert((root / "peer.crt").read_text(encoding="ascii"))
    if (manifest["local"] != [role, fingerprint(own)]
            or any(type(pin) is not str or len(pin) != 64
                   or any(c not in "0123456789abcdef" for c in pin) for pin in pins.values())
            or len({fingerprint(own), *pins.values()}) != len(pins) + 1):
        raise PermissionError("invalid device pin")
    return pins


def _context(root: Path, server: bool) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.verify_flags |= ssl.VERIFY_X509_STRICT
    if server:
        ctx.num_tickets = 0
    else:
        ctx.hostname_checks_common_name = False
    ctx.load_verify_locations(cafile=root / "ca.crt")
    ctx.load_cert_chain(root / "peer.crt", root / "peer.key", password=b"")
    return ctx


class Trust:
    """One instance per boot. Recheck allowed() at dispatch.
    每次启动共用同一实例。派发时再查准入。
    """

    def __init__(self, role: str, directory: Path = Path("/state")):
        self._pins = _pins(role, directory)
        self._client = _context(directory, False)
        self._server = _context(directory, True)
        self._lock = Lock()
        self._active = {peer: WeakSet() for peer in self._pins}

    def allowed(self, role: str) -> bool:
        with self._lock:
            return type(role) is str and role in self._pins

    def revoke(self, role: str) -> None:
        with self._lock:
            if type(role) is not str or role not in self._active:
                raise PermissionError("unknown peer")
            self._pins.pop(role, None)
            live = list(self._active[role])
        for channel in live:
            try:
                channel.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # Another thread or peer closed first. / 对方或其他线程已关闭。
            channel.close()

    def client(self, sock: socket.socket, expected_role: str) -> ssl.SSLSocket:
        return self._connect(sock, expected_role, False)

    def server(self, sock: socket.socket, expected_role: str) -> ssl.SSLSocket:
        return self._connect(sock, expected_role, True)

    def _connect(self, sock, role, server):
        # Consume the supplied socket. Release application traffic only after both
        # endpoints acknowledge the exact peer, including on a fresh reconnect.
        # 接管套接字。每次连接均须双方确认对端后再开放业务通信。
        try:
            if not self.allowed(role):
                raise PermissionError("peer not admitted")
            hostname = role + ".paos.invalid"
            timeout = sock.gettimeout()
            sock.settimeout(TIMEOUT if timeout is None else min(timeout, TIMEOUT))
            ctx = self._server if server else self._client
            sock = ctx.wrap_socket(sock, server_side=server,
                                   server_hostname=None if server else hostname)
            cert = sock.getpeercert()
            pin = fingerprint(sock.getpeercert(binary_form=True))
            with self._lock:
                if (sock.version() != "TLSv1.3" or sock.session_reused
                        or cert.get("subjectAltName") != (("DNS", hostname),)
                        or self._pins.get(role) != pin):
                    raise PermissionError("peer not enrolled for role")
                self._active[role].add(sock)
            sock.sendall(b"S" if server else b"C")
            if sock.recv(1) != (b"C" if server else b"S") or not self.allowed(role):
                raise PermissionError("peer did not confirm admission")
            return sock
        except BaseException:
            sock.close()
            raise
