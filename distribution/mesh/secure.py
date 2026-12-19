"""One authenticated frame between trusted in-process lab gateways.
在受信实验进程内的网关之间传输一帧，双向验证网关身份。
"""
import os
from pathlib import Path
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock


PEERS = ("edge", "server-a", "server-b", "micro")
CONTROLLER = "controller"
LIMIT = 127


class LinkError(ValueError):
    """No authenticated delivery. / 未完成认证交付。"""


def _provision(folder):
    # Only fixed names enter certificate requests. The CA never leaves this directory.
    # 证书请求只使用预设名称。签发密钥仅在此目录内使用。
    binary = shutil.which("openssl")
    if not binary or not Path(binary).is_absolute() or not ssl.HAS_TLSv1_3:
        raise LinkError("OpenSSL and TLS 1.3 required")
    config = Path(folder) / "lab.cnf"
    config.write_text(
        "[req]\ndistinguished_name = dn\n[dn]\n"
        "[issuer]\nbasicConstraints = critical,CA:true,pathlen:0\n"
        "keyUsage = critical,keyCertSign\nsubjectKeyIdentifier = hash\n", encoding="ascii")

    def issue(*args):
        subprocess.run([binary, *args], cwd=folder, check=True, timeout=10,
                       env={**os.environ, "OPENSSL_CONF": "lab.cnf"},
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    request = ("req", "-new", "-nodes", "-sha256", "-newkey", "ec",
               "-pkeyopt", "ec_paramgen_curve:prime256v1")
    issue(*request, "-x509", "-days", "1", "-extensions", "issuer", "-subj", "/CN=PAOS lab",
          "-keyout", "ca.key", "-out", "ca.pem")
    contexts, pins = {}, {}
    for serial, name in enumerate((CONTROLLER, *PEERS), start=1):
        client = name == CONTROLLER
        usage = "clientAuth" if client else "serverAuth"
        (Path(folder) / "leaf.cnf").write_text(
            "basicConstraints = critical,CA:false\nkeyUsage = critical,digitalSignature\n"
            "subjectKeyIdentifier = hash\nauthorityKeyIdentifier = keyid:always\n"
            f"extendedKeyUsage = critical,{usage}\nsubjectAltName = DNS:{name}\n", encoding="ascii")
        issue(*request, "-subj", f"/CN={name}", "-keyout", "leaf.key", "-out", "leaf.csr")
        issue("x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
              "-sha256", "-days", "1", "-set_serial", str(serial), "-extfile", "leaf.cnf",
              "-out", "leaf.pem")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT if client else ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.verify_mode = ssl.CERT_REQUIRED
        context.verify_flags |= ssl.VERIFY_X509_STRICT
        if client:
            context.hostname_checks_common_name = False
        else:
            context.num_tickets = 0
        context.load_verify_locations(cafile=Path(folder) / "ca.pem")
        leaf = Path(folder) / "leaf.pem"
        context.load_cert_chain(leaf, Path(folder) / "leaf.key")
        pins[name] = ssl.PEM_cert_to_DER_cert(leaf.read_text(encoding="ascii"))
        contexts[name] = context
    return contexts, pins


def _handshake(client, server):
    # Cross-connected BIOs carry records immediately. Both handshakes must finish.
    # 交叉连接的内存 BIO 直接传递记录，必须等待双方握手完成。
    waiting = [client, server]
    for _ in range(8):
        for end in waiting.copy():
            try:
                end.do_handshake()
            except ssl.SSLWantReadError:
                continue
            waiting.remove(end)
        if not waiting:
            return
    raise LinkError("incomplete TLS handshake")


def _verify(end, name, pins):
    certificate = end.getpeercert()
    if (end.version() != "TLSv1.3" or end.session_reused
            or end.context.verify_mode != ssl.CERT_REQUIRED
            or not certificate or certificate.get("subjectAltName") != (("DNS", name),)
            or end.getpeercert(binary_form=True) != pins.get(name)):
        raise LinkError("gateway identity mismatch")


class Links:
    """Single-use lab context. Each frame gets a fresh TLS session.
    实验上下文仅可启用一次，每帧独立建立 TLS 会话。
    """

    def __init__(self):
        self._lock = Lock()
        self._started = False
        self._contexts = {}
        self._pins = {}

    def __enter__(self):
        with self._lock:
            if self._started:
                raise LinkError("cannot reuse gateway credentials")
            self._started = True
            try:
                with TemporaryDirectory(prefix="paos-links-") as folder:
                    contexts, pins = _provision(folder)
            except (OSError, subprocess.SubprocessError, ValueError):
                raise LinkError("gateway setup failed") from None
            self._contexts, self._pins = contexts, pins
            return self

    def __exit__(self, *_):
        with self._lock:
            self._contexts.clear()
            self._pins.clear()

    def _require(self, peer):
        if (type(peer) is not str or peer not in PEERS
                or any(name not in self._contexts or name not in self._pins
                       for name in (peer, CONTROLLER))):
            raise LinkError("unavailable gateway")

    def require(self, peer: str) -> None:
        """Recheck local revocation before dispatch. / 下发前复核本地撤销状态。"""
        with self._lock:
            self._require(peer)

    def revoke(self, peer: str) -> None:
        with self._lock:
            self._require(peer)
            del self._contexts[peer]
            del self._pins[peer]

    def exchange(self, peer: str, line: str, *, reverse=False) -> str:
        with self._lock:
            self._require(peer)
            if (type(reverse) is not bool or type(line) is not str or not 1 <= len(line) <= LIMIT
                    or not line.isascii() or not line.isprintable()):
                raise LinkError("invalid gateway frame")
            frame = line.encode("ascii") + b"\n"
            forward, backward = ssl.MemoryBIO(), ssl.MemoryBIO()
            try:
                client = self._contexts[CONTROLLER].wrap_bio(backward, forward, server_hostname=peer)
                server = self._contexts[peer].wrap_bio(forward, backward, server_side=True)
                _handshake(client, server)
                _verify(client, peer, self._pins)
                _verify(server, CONTROLLER, self._pins)
                sender, receiver = (server, client) if reverse else (client, server)
                if sender.write(frame) != len(frame):
                    raise LinkError("incomplete gateway write")
                received = receiver.read(LIMIT + 2)
                if received != frame or receiver.pending() or forward.pending or backward.pending:
                    raise LinkError("invalid gateway delivery")
            except (OSError, KeyError):
                raise LinkError("gateway TLS failed") from None
            return received[:-1].decode("ascii")
