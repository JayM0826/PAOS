"""Single-use TLS peer for an isolated guest. / 隔离来宾专用的一次性 TLS 替身。"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock
import time

from ..inference import fixture as protocol


_HOST = "api.example.org"
_MODEL = "Qwen3.7-Plus"
_SAMPLE = "Show system storage status."
_SECONDS = 45


def _body(sample):
    return json.dumps({
        "model": _MODEL, "stream": False, "temperature": 0, "max_tokens": 32,
        "messages": [{"role": "system", "content": protocol._SYSTEM},
                     {"role": "user", "content": sample}],
        "enable_thinking": False,
    }, separators=(",", ":")).encode("ascii")


_REPLY = json.dumps({
    "model": _MODEL,
    "choices": [{"index": 0, "finish_reason": "stop",
                 "message": {"role": "assistant", "content": "system"}}],
    "usage": {"prompt_tokens": 48, "completion_tokens": 1, "total_tokens": 49},
}).encode("ascii")


def _identity(host):
    def check_sni(stream, name, context):
        if name != host:
            return ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME

    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.minimum_version = ssl.TLSVersion.TLSv1_3
    server.sni_callback = check_sni
    # Discard both private files before handing out public configuration.
    # 返回公开配置前销毁两份临时私钥文件。
    with TemporaryDirectory(dir="/dev/shm") as tmp:
        root = Path(tmp)
        (root / "lab.cnf").write_text(
            "[req]\ndistinguished_name=dn\n[dn]\n[ca]\n"
            "basicConstraints=critical,CA:true,pathlen:0\nkeyUsage=critical,keyCertSign\n"
            "subjectKeyIdentifier=hash\n[leaf]\nbasicConstraints=critical,CA:false\n"
            "keyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n"
            "authorityKeyIdentifier=keyid:always\nsubjectKeyIdentifier=hash\n"
            f"subjectAltName=DNS:{host}\n", encoding="ascii")
        for name, issuer in (("ca", []), ("leaf", ["-CA", "ca.crt", "-CAkey", "ca.key"])):
            subprocess.run(
                ["/usr/bin/openssl", "req", "-new", "-x509", "-newkey", "ec",
                 "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc", "-sha256",
                 "-days", "1", "-subj", f"/CN={name}", "-extensions", name,
                 "-out", name + ".crt", "-keyout", name + ".key", *issuer],
                cwd=root, env={"OPENSSL_CONF": "lab.cnf"}, check=True, timeout=10, umask=0o077,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        server.load_cert_chain(root / "leaf.crt", root / "leaf.key", password=b"")
        leaf = ssl.PEM_cert_to_DER_cert((root / "leaf.crt").read_text(encoding="ascii"))
        ca = (root / "ca.crt").read_text(encoding="ascii")
    return server, dict(host=host, model=_MODEL, pin=sha256(leaf).hexdigest(), ca_pem=ca)


def _respond(stream, key, deadline, host, expected):
    line, headers, body = protocol._receive(stream, deadline)
    if (line != b"POST /v1/chat/completions HTTP/1.1"
            or not secrets.compare_digest(headers.pop(b"authorization", b""), b"Bearer " + key.encode("ascii"))
            or headers != {b"host": host.encode("ascii"), b"accept-encoding": b"identity",
                           b"content-type": b"application/json", b"connection": b"close",
                           b"content-length": str(len(expected)).encode("ascii")}
            or body != expected):
        raise ValueError("unexpected status request")
    stream.settimeout(protocol._remaining(deadline))
    stream.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
                   b"Content-Length: %d\r\n\r\n" % len(_REPLY) + _REPLY)


@contextmanager
def fixture(*, document=False):
    """Consume one connected Unix stream, including failed attempts.
    仅接管一条已连接的 Unix 字节流，失败也消耗机会。
    """
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("unprivileged Linux lab required")
    # These names appear only in the disposable TLS namespace. No DNS or public socket.
    # 仅使用一次性 TLS 域名，不访问 DNS 或公网。
    if type(document) is not bool:
        raise ValueError("unexpected fixture")
    host = "llmapi.paratera.com" if document else _HOST
    expected = _body("show memory" if document else _SAMPLE)
    server, config = _identity(host)
    key = secrets.token_hex(24)
    lock = Lock()

    def serve(conn):
        nonlocal server
        with lock:
            context, server = server, None
            token = key
        try:
            with conn:
                if (context is None or conn.family != socket.AF_UNIX or conn.type != socket.SOCK_STREAM):
                    raise ValueError("single Unix stream required")
                conn.getpeername()
                deadline = time.monotonic() + _SECONDS
                conn.settimeout(_SECONDS)
                with context.wrap_socket(conn, server_side=True) as stream:
                    _respond(stream, token, deadline, host, expected)
                return
        except (OSError, ValueError):
            pass
        raise ValueError("status fixture rejected")

    try:
        yield config, key, serve
    finally:
        with lock:
            server, key = None, ""
