"""Operator-only single synthetic task. / 操作者单次合成任务验证。"""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import time

from . import provider as p


@dataclass(frozen=True)
class Route:
    endpoint: str
    proxy_port: int

    def host(self):
        host, port, path = p._target(self.endpoint, None)
        p._require(port == 443 and path == "/v1/chat/completions"
                   and type(self.proxy_port) is int and 1024 <= self.proxy_port <= 65535)
        return host


def _connect(raw, host, deadline):
    # CONNECT carries no credentials or sample. / 隧道握手不含凭据与样本。
    raw.settimeout(p._remaining(deadline))
    raw.sendall(f"CONNECT {host}:443 HTTP/1.1\r\nHost: {host}:443\r\n\r\n".encode("ascii"))
    data = bytearray()
    while not data.endswith(b"\r\n\r\n"):
        p._require(len(data) < 4096)
        raw.settimeout(p._remaining(deadline))
        part = raw.recv(1)
        p._require(part)
        data.extend(part)
    status, *headers = bytes(data[:-4]).split(b"\r\n")
    p._require(re.fullmatch(rb"HTTP/1\.[01] 200(?: [ -~]*)?", status))
    for line in headers:
        p._require(re.fullmatch(rb"[A-Za-z0-9-]+:[ -~]*", line)
                   and line.split(b":", 1)[0].lower() not in
                   (b"transfer-encoding", b"content-length", b"location"))


@contextmanager
def _channel(route, deadline):
    host = route.host()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_default_certs()
    p._require(ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
               and ctx.keylog_filename is None)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
        raw.settimeout(p._remaining(deadline))
        raw.connect(("127.0.0.1", route.proxy_port))
        _connect(raw, host, deadline)
        raw.settimeout(p._remaining(deadline))
        with ctx.wrap_socket(raw, server_hostname=host) as tls:
            yield tls, sha256(tls.getpeercert(binary_form=True)).hexdigest()


def inspect_route(route):
    """No POST, key or prompt. / 不发 POST，不接触密钥或提示词。"""
    host = route.host()
    try:
        p._public_address(host, 443, time.monotonic() + 5)
        direct = "public"
    except Exception:
        direct = "unavailable_or_disallowed"
    try:
        with _channel(route, time.monotonic() + 10) as (tls, pin):
            return dict(direct=direct, tunnel="verified", version=tls.version(), pin=pin)
    except Exception:
        return dict(direct=direct, tunnel="unverified")


def _write(root, name, record):
    with (root / name).open("x", encoding="ascii") as out:
        json.dump(record, out, sort_keys=True)
        out.flush()
        os.fsync(out.fileno())
    if os.name == "posix":
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _intent(route, model, pin, pressure):
    route.host()
    p.validate_model(model)
    p._require(type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin))
    if type(pressure) is str and pressure == "status":
        return dict(endpoint=route.endpoint, port=route.proxy_port, model=model, pin=pin,
                    sample="Show system storage status.", instruction=p.SYSTEM,
                    action="system", minimum_free_mib=512, max_tokens=32, requests=1,
                    pricing="unverified")
    return dict(endpoint=route.endpoint, port=route.proxy_port, model=model, pin=pin,
                sample=p.memory_prompt(pressure), instruction=p.MEMORY_SYSTEM,
                action="review_memory" if pressure == "low" else "monitor",
                memory_mib=[4096, 3840 if pressure == "low" else 2048, 512],
                max_tokens=32, requests=1, pricing="unverified")


def approval_digest(route, model, pin, root, pressure="low"):
    encoded = json.dumps([Path(root).as_posix(), _intent(route, model, pin, pressure)], sort_keys=True)
    return sha256(encoded.encode("ascii")).hexdigest()


def _review_memory(snapshot):
    total, occupied, reserve = snapshot
    free = total - occupied
    return dict(free_mib=free, shortfall_mib=max(0, reserve - free),
                decision="defer" if free < reserve else "admit")


def _decode(raw, model, reply_type):
    # Validate a bounded projection and trim ASCII whitespace.
    # 校验有界字段并去除标签两端的 ASCII 空白。
    packet = json.loads(raw.decode("utf-8"), object_pairs_hook=p._unique,
                        parse_constant=p._number, parse_float=p._number)
    p._require(packet["model"] == model)
    message = packet["choices"][0]["message"]
    p._require(type(message) is dict)
    # Check control fields independently of extra provider metadata.
    # 仅投影已知协议字段，额外元数据不进入任务。
    for name in ("reasoning", "images", "reasoning_details", "tool_call_id", "tools"):
        p._require(message.get(name) in (None, "", []))
    known = ("role", "content", "refusal", "annotations", "audio", "tool_calls",
             "function_call", "reasoning_content")
    packet["choices"][0]["message"] = message = {
        name: message[name] for name in known if name in message}
    label = message["content"]
    p._require(type(label) is str)
    message["content"] = label.strip(" \t\r\n")
    return p._parse(json.dumps(packet).encode(), 32, reply_type)


def run_once(route, model, pin, root, read_key, *, approval=None, pressure="low"):
    """One fresh private operator directory per authorization. No automatic retry.
    每次授权使用全新私有目录。禁止自动重试。
    """
    host = route.host()
    root = Path(root)
    intent = _intent(route, model, pin, pressure)
    p._require(type(approval) is str and approval == approval_digest(route, model, pin, root, pressure)
               and callable(read_key) and root.is_absolute()
               and root.parent.resolve(strict=True) == root.parent)
    root.mkdir(mode=0o700)
    _write(root, "intent.json", intent)
    phase = "tunnel"
    attempted = False
    deadline = time.monotonic() + 25
    try:
        with _channel(route, deadline) as (tls, actual):
            phase = "certificate"
            p._require(actual == pin)
            phase = "credential"
            key = read_key()
            body = p._payload(model, key, intent["sample"], 32, intent["instruction"])
            phase = "intent"
            _write(root, "started.json", dict(started=True))
            phase = "https"
            attempted = True
            raw = p._exchange(tls, host, 443, "/v1/chat/completions", key, body, deadline)
            phase = "response"
            reply = _decode(raw, model, p.Reply if pressure == "status" else p.MemoryReply)
            p._remaining(deadline)
        phase = "policy"
        p._require(reply.label == intent["action"])
        # Fixed local action only. Never interpret model text as commands.
        # 仅执行固定本地动作，不将模型文本解释为命令。
        phase = "task"
        if reply.label == "system":
            space = shutil.disk_usage(root)
            result = dict(storage="ready" if space.free >= intent["minimum_free_mib"] * 2**20
                          else "low")
        else:
            result = _review_memory(intent["memory_mib"])
        record = dict(state="DONE", action=reply.label, sample=pressure, result=result,
                      prompt_tokens=reply.prompt_tokens,
                      completion_tokens=reply.completion_tokens)
        _write(root, "result.json", record)
        return record
    except Exception:
        result = dict(state="UNCERTAIN" if attempted else "NOT_SENT", phase=phase)
    # Never chain a secret-bearing exception to a diagnostic write failure.
    # 原异常可能含敏感文本，退出异常处理后再记录固定诊断。
    try:
        _write(root, "failure.json", result)
    except Exception:
        return dict(result, failure_recorded=False)
    return result
