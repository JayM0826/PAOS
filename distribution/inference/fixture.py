"""Loopback protocol fixture. No remote model. / 回环协议测试服务，不调用远程模型。"""

import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from .ratings import CASES


_ADDRESS = "127.0.0.1"
_PATH = "/v1/chat/completions"
_SYSTEM = ("Classify the user request. Use system for system status or resource usage, "
           "service for registered services, task for task status or progress, and unknown for anything else. "
           "Reply with exactly one lowercase label: system, service, task, or unknown.")
_SECONDS = 3.0


def _contexts():
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    server.minimum_version = client.minimum_version = ssl.TLSVersion.TLSv1_3
    # No inherited key logs, trust store or OpenSSL configuration.
    # 不继承环境密钥日志、默认信任库与命令行 OpenSSL 配置。
    with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
        root = Path(tmp)
        (root / "lab.cnf").write_text(
            "[req]\ndistinguished_name=dn\n[dn]\n[leaf]\n"
            "basicConstraints=critical,CA:false\nkeyUsage=critical,digitalSignature\n"
            "extendedKeyUsage=serverAuth\nsubjectAltName=IP:127.0.0.1\n",
            encoding="ascii")
        subprocess.run(
            ["/usr/bin/openssl", "req", "-new", "-x509", "-newkey", "ec",
             "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc", "-sha256",
             "-days", "1", "-subj", "/CN=fixture.invalid", "-extensions", "leaf",
             "-out", "server.crt", "-keyout", "server.key"],
            cwd=tmp, env={"OPENSSL_CONF": "lab.cnf"}, check=True, timeout=10,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            umask=0o077)
        server.load_cert_chain(root / "server.crt", root / "server.key", password=b"")
        client.load_verify_locations(cafile=root / "server.crt")
    return server, client


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("fixture deadline")
    return remaining


def _receive(stream, deadline):
    def read(size):
        stream.settimeout(_remaining(deadline))
        data = stream.recv(size)
        if not data:
            raise ValueError("incomplete fixture request")
        return data

    # A single length-framed POST, no pipelining or transfer encodings.
    # 每条连接处理一个定长请求。
    frame = bytearray()
    while b"\r\n\r\n" not in frame:
        if len(frame) >= 8192:
            raise ValueError("header limit")
        frame.extend(read(8192 - len(frame)))
    head, _, body = frame.partition(b"\r\n\r\n")
    line, *fields = bytes(head).split(b"\r\n")
    headers = {}
    for field in fields:
        name, sep, value = field.partition(b":")
        name = name.lower()
        if (not sep or not re.fullmatch(rb"[a-z0-9-]+", name) or name in headers
                or not re.fullmatch(rb"[\x20-\x7e]+", value)):
            raise ValueError("invalid field")
        headers[name] = value.strip()
    size = headers.get(b"content-length", b"")
    if b"transfer-encoding" in headers or not re.fullmatch(rb"[1-9][0-9]{0,4}", size):
        raise ValueError("invalid framing")
    count = int(size)
    if count > 16384 or len(body) > count:
        raise ValueError("body limit")
    while len(body) < count:
        body.extend(read(count - len(body)))
    return line, headers, body


def _unique(pairs):
    record = dict(pairs)
    if len(pairs) != len(record):
        raise ValueError("duplicate field")
    return record


def _reply(body):
    data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique)
    if (type(data) is not dict or type(data.get("model")) is not str or len(data["model"]) > 64
            or not re.fullmatch(r"[a-zA-Z0-9._-]+(?:/[a-zA-Z0-9._-]+)*", data["model"])):
        raise ValueError("invalid model")
    qwen = data["model"].rsplit("/", 1)[-1].lower() == "qwen3.7-plus"
    fields = {"model", "messages", "max_tokens", "stream", "temperature"}
    if qwen:
        fields.add("enable_thinking")
        if data.get("enable_thinking") is not False:
            raise ValueError("expected non-thinking mode")
    if (set(data) != fields or type(data["max_tokens"]) is not int or not 1 <= data["max_tokens"] <= 256
            or data["stream"] is not False or type(data["temperature"]) is not int
            or data["temperature"] != 0):
        raise ValueError("invalid request")
    messages = data["messages"]
    if (type(messages) is not list or len(messages) != 2
            or messages[0] != {"role": "system", "content": _SYSTEM}
            or type(messages[1]) is not dict or set(messages[1]) != {"role", "content"}
            or messages[1]["role"] != "user"):
        raise ValueError("invalid messages")
    prompt = messages[1]["content"]
    if (type(prompt) is not str or not prompt.strip() or "\0" in prompt
            or len(prompt.encode("utf-8")) > 4096):
        raise ValueError("invalid prompt")
    # The assistant's public task is outside the status-v1 rating set.
    # 助理机新增的公开任务不计入 status-v1 评分。
    label = "system" if prompt == "compare device memory" else dict(CASES).get(prompt, "unknown")
    message = {"role": "assistant", "content": label}
    if qwen:
        message.update(reasoning_content=None, tool_calls=[])
    return json.dumps({
        "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
        "usage": {"prompt_tokens": 48, "completion_tokens": 1, "total_tokens": 49},
    }).encode("ascii")


class Fixture:
    """One disposable HTTPS listener. / 单轮临时 HTTPS 监听。"""

    def __init__(self):
        self.calls = 0
        self._stop = threading.Event()

    def __enter__(self):
        if sys.platform != "linux" or os.geteuid() == 0 or hasattr(self, "_socket"):
            raise ValueError("use a fresh fixture on an unprivileged Linux account")
        server, self.context = _contexts()
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self._socket.bind((_ADDRESS, 0))
            self._socket.listen(4)
            self._socket.settimeout(0.1)
            self._host = f"{_ADDRESS}:{self._socket.getsockname()[1]}"
            self.endpoint = f"https://{self._host}{_PATH}"
            self.api_key = secrets.token_hex(24)
            self._worker = threading.Thread(target=self._serve, args=(server,), daemon=True)
            self._worker.start()
            return self
        except BaseException:
            self.api_key = ""
            self._socket.close()
            raise

    def __exit__(self, *exc):
        self._stop.set()
        self._socket.close()
        self._worker.join(_SECONDS + 1)
        self.api_key = ""
        if self._worker.is_alive():
            raise RuntimeError("fixture did not stop")

    def _serve(self, context):
        while not self._stop.is_set():
            try:
                peer, address = self._socket.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            with peer:
                if address[0] != _ADDRESS:
                    continue
                try:
                    end = time.monotonic() + _SECONDS
                    peer.settimeout(_SECONDS)
                    with context.wrap_socket(peer, server_side=True) as stream:
                        self._request(stream, end)
                except (OSError, ValueError):
                    # Drop failed TLS and incomplete frames without logging peer input.
                    # 握手或报文不完整时静默断开，不记录请求。
                    continue

    def _request(self, stream, end):
        line, headers, body = _receive(stream, end)
        self.calls += 1
        status, content = b"400 Bad Request", b"{}"
        if not secrets.compare_digest(headers.get(b"authorization", b""),
                                      b"Bearer " + self.api_key.encode("ascii")):
            status = b"401 Unauthorized"
        elif (line == f"POST {_PATH} HTTP/1.1".encode("ascii")
              and headers.get(b"host") == self._host.encode("ascii")
              and headers.get(b"content-type") == b"application/json"):
            try:
                content = _reply(body)
                status = b"200 OK"
            except (ValueError, RecursionError):
                pass
        stream.settimeout(_remaining(end))
        stream.sendall(b"HTTP/1.1 " + status + b"\r\nContent-Type: application/json\r\n"
                       b"Connection: close\r\nContent-Length: " + str(len(content)).encode("ascii")
                       + b"\r\n\r\n" + content)
