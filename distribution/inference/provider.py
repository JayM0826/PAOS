"""One bounded HTTPS classification. / 单次有界 HTTPS 意图分类。"""

from dataclasses import dataclass
import http.client
import io
import ipaddress
import json
import math
from queue import Queue
import re
import socket
import ssl
import threading
import time

LABELS = ("system", "service", "task", "unknown")
SYSTEM = ("Classify the user request. Use system for system status or resource usage, "
          "service for registered services, task for task status or progress, and unknown "
          "for anything else. Reply with exactly one lowercase label: system, service, task, or unknown.")
ADVICE = ("review_memory", "monitor")
MEMORY_SYSTEM = ("Suggest a next step for the memory report. Low available memory calls for "
                 "review_memory. Normal availability calls for monitor. "
                 "Reply with exactly one label: review_memory or monitor.")
MAX_PROMPT = 4096
MAX_OUTPUT = 256
MAX_WIRE = 64 * 1024
_LOOKUPS = threading.BoundedSemaphore(4)
_URL = re.compile(r"https://([a-z0-9.-]{1,253})(?::([1-9][0-9]{0,4}))?"
                  r"((?:/[A-Za-z0-9._~-]{1,64})*/chat/completions)")


class ProviderError(ValueError):
    """A failed call must not be retried implicitly. / 失败后不能隐式重试。"""


def _require(ok):
    if not ok:
        raise ProviderError("provider rejected request or response")


@dataclass(frozen=True)
class _Reply:
    label: str
    prompt_tokens: int
    completion_tokens: int

    def __post_init__(self):
        _require(type(self.label) is str and self.label in self.labels)
        _require(type(self.prompt_tokens) is int and 1 <= self.prompt_tokens <= 1_000_000)
        _require(type(self.completion_tokens) is int and 1 <= self.completion_tokens <= MAX_OUTPUT)


@dataclass(frozen=True)
class Reply(_Reply):
    labels = LABELS


@dataclass(frozen=True)
class MemoryReply(_Reply):
    labels = ADVICE


def memory_prompt(pressure: str) -> str:
    _require(type(pressure) is str and pressure in ("low", "normal"))
    return "Available memory: " + pressure


def validate_model(model: str) -> None:
    _require(type(model) is str and 1 <= len(model) <= 64
             and re.fullmatch(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*", model))


def _target(endpoint, context):
    _require(type(endpoint) is str and len(endpoint) <= 512)
    match = _URL.fullmatch(endpoint)
    _require(match)
    host, port, path = match.groups()
    port = int(port or "443")
    _require(port <= 65535 and all(segment not in (".", "..") for segment in path.split("/")))
    if context is None:
        names = host.split(".")
        _require(len(names) > 1 and names[-1].isalpha() and names[-1] not in
                 ("localhost", "local", "internal", "invalid", "test", "example", "onion")
                 and all(1 <= len(s) <= 63 and s[0] != "-" and s[-1] != "-" for s in names))
    else:
        _require(host == "127.0.0.1" and match.group(2) and type(context) is ssl.SSLContext
                 and context.protocol == ssl.PROTOCOL_TLS_CLIENT and context.check_hostname
                 and context.verify_mode == ssl.CERT_REQUIRED and context.keylog_filename is None
                 and context.minimum_version >= ssl.TLSVersion.TLSv1_2)
    return host, port, path


def validate_endpoint(endpoint: str, *, context: ssl.SSLContext | None = None) -> None:
    """Syntax and transport profile only. No DNS or network. / 仅做离线校验。"""
    _target(endpoint, context)


def _remaining(deadline):
    seconds = deadline - time.monotonic()
    _require(seconds > 0)
    return seconds


def _public_address(host, port, deadline):
    # A slow resolver cannot hold the caller or send a deferred request. Only
    # the host name reaches the bounded resolver pool. / 超时解析不会延迟派发。
    answers = Queue(maxsize=1)
    _require(_LOOKUPS.acquire(blocking=False))

    def resolve():
        try:
            answers.put(socket.getaddrinfo(host + ".", port, type=socket.SOCK_STREAM))
        except OSError:
            answers.put([])
        finally:
            _LOOKUPS.release()

    try:
        threading.Thread(target=resolve, daemon=True).start()
    except RuntimeError:
        _LOOKUPS.release()
        raise
    records = answers.get(timeout=_remaining(deadline))
    _require(1 <= len(records) <= 32)
    for family, _, _, _, address in records:
        ip = ipaddress.ip_address(address[0])
        _require(family in (socket.AF_INET, socket.AF_INET6) and ip.is_global
                 and not ip.is_reserved and not ip.is_multicast
                 and (ip.version == 4 or (ip.ipv4_mapped is None and ip.sixtofour is None
                                          and ip.teredo is None and not ip.is_site_local)))
    # Pin a validated numerical address. Never re-resolve or try a second server.
    # 固定已检查的数值地址，不再解析或切换服务器。
    return records[0][0], (records[0][4][0], port)


class _Wire(io.RawIOBase):
    """Limit elapsed time and decrypted bytes including headers and chunk framing.
    首部、分块编码和正文共用同一时间及字节上限。
    """
    def __init__(self, tls, deadline):
        self.tls = tls
        self.deadline = deadline
        self.left = MAX_WIRE

    def readable(self):
        return True

    def makefile(self, mode):
        _require(mode == "rb")
        return io.BufferedReader(self)

    def readinto(self, target):
        _require(self.left > 0)
        self.tls.settimeout(_remaining(self.deadline))
        size = self.tls.recv_into(target, min(len(target), self.left))
        self.left -= size
        return size

    def sendall(self, data):
        self.tls.settimeout(_remaining(self.deadline))
        self.tls.sendall(data)


def _read(wire):
    with http.client.HTTPResponse(wire) as response:
        response.begin()
        h = response.headers
        _require(response.status == 200 and not h.defects)
        _require(len(h.get_all("Content-Type", [])) == 1
                 and re.fullmatch(r'application/json(?:\s*;\s*charset=(?:"utf-8"|utf-8))?',
                                  h["Content-Type"].lower()))
        _require("Content-Encoding" not in h and "Trailer" not in h)
        lengths = h.get_all("Content-Length", [])
        encodings = h.get_all("Transfer-Encoding", [])
        if lengths:
            _require(len(lengths) == 1 and not encodings
                     and re.fullmatch(r"[1-9][0-9]{0,4}", lengths[0])
                     and int(lengths[0]) <= MAX_WIRE)
        else:
            _require(len(encodings) == 1 and response.chunked)
        data = response.read(MAX_WIRE + 1)
        _require(0 < len(data) <= MAX_WIRE and (not lengths or len(data) == int(lengths[0])))
        return data


def _post(host, port, path, key, body, context, deadline):
    if context is None:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_default_certs()
        family, address = _public_address(host, port, deadline)
    else:
        family, address = socket.AF_INET, (host, port)
    with socket.socket(family, socket.SOCK_STREAM) as raw:
        raw.settimeout(_remaining(deadline))
        raw.connect(address)
        raw.settimeout(_remaining(deadline))
        with context.wrap_socket(raw, server_hostname=host) as tls:
            return _exchange(tls, host, port, path, key, body, deadline)


def _exchange(tls, host, port, path, key, body, deadline):
    wire = _Wire(tls, deadline)
    # Use stdlib HTTP framing over the existing TLS socket only.
    # 仅通过已建立的 TLS 套接字使用标准库 HTTP 编解码。
    conn = http.client.HTTPConnection(host, port)
    conn.auto_open = False
    conn.set_debuglevel(0)
    conn.sock = wire
    conn.request("POST", path, body, {"Host": host if port == 443 else f"{host}:{port}",
                                     "Authorization": "Bearer " + key,
                                     "Content-Type": "application/json",
                                     "Connection": "close"})
    return _read(wire)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs))
    return result


def _number(value):
    parsed = float(value)
    _require(math.isfinite(parsed))
    return parsed


def _parse(data, max_tokens, reply_type=Reply):
    packet = json.loads(data.decode("utf-8"), object_pairs_hook=_unique,
                        parse_constant=_number, parse_float=_number)
    _require(type(packet) is dict and "error" not in packet)
    choices = packet["choices"]
    _require(type(choices) is list and len(choices) == 1)
    item = choices[0]
    _require(type(item) is dict and type(item["index"]) is int and item["index"] == 0
             and item["finish_reason"] == "stop" and "delta" not in item)
    message = item["message"]
    _require(type(message) is dict and message["role"] == "assistant"
             and set(message) <= {"role", "content", "refusal", "annotations",
                                  "audio", "tool_calls", "function_call", "reasoning_content"}
             and message.get("annotations", []) == []
             and message.get("reasoning_content") in (None, "")
             and message.get("tool_calls") in (None, [])
             and all(message.get(k) is None for k in ("refusal", "audio", "function_call")))
    usage = packet["usage"]
    _require(type(usage) is dict)
    result = reply_type(message["content"], usage["prompt_tokens"], usage["completion_tokens"])
    _require(result.completion_tokens <= max_tokens)
    if "total_tokens" in usage:
        _require(type(usage["total_tokens"]) is int
                 and usage["total_tokens"] == result.prompt_tokens + result.completion_tokens)
    return result


def classify(endpoint: str, model: str, api_key: str, prompt: str, *, max_tokens: int = 32,
             timeout: float = 10.0, context: ssl.SSLContext | None = None) -> Reply:
    """The caller owns transfer consent and the reservation before calling this method.
    调用方须事先完成数据外发授权和费用预留。
    """
    return _request(endpoint, model, api_key, prompt, max_tokens, timeout, context, SYSTEM, Reply)


def advise_memory(endpoint: str, model: str, api_key: str, pressure: str, *,
                  max_tokens: int = 32, timeout: float = 10.0) -> MemoryReply:
    """One normalized flag only. / 仅接收单个规范化标志。"""
    return _request(endpoint, model, api_key, memory_prompt(pressure), max_tokens, timeout,
                    None, MEMORY_SYSTEM, MemoryReply)


def _request(endpoint, model, api_key, prompt, max_tokens, timeout, context, instruction, reply_type):
    try:
        _require(type(timeout) is float and 0 < timeout <= 30)
        deadline = time.monotonic() + timeout
        host, port, path = _target(endpoint, context)
        validate_model(model)
        body = _payload(model, api_key, prompt, max_tokens, instruction)
        reply = _parse(_post(host, port, path, api_key, body, context, deadline), max_tokens, reply_type)
        _remaining(deadline)
        return reply
    except Exception:
        # Do not attach parser or transport exceptions containing untrusted content.
        # 不传播可能包含敏感输入的底层异常。
        pass
    raise ProviderError("classification unavailable")


def _payload(model, api_key, prompt, max_tokens, instruction):
    _require(type(api_key) is str and 1 <= len(api_key) <= 512
             and re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", api_key))
    _require(type(prompt) is str and 0 < len(prompt) <= MAX_PROMPT and prompt.strip()
             and "\0" not in prompt and len(prompt.encode()) <= MAX_PROMPT)
    _require(type(max_tokens) is int and 1 <= max_tokens <= MAX_OUTPUT)
    request = {"model": model, "stream": False, "temperature": 0,
               "max_tokens": max_tokens,
               "messages": [{"role": "system", "content": instruction},
                            {"role": "user", "content": prompt}]}
    if model.rsplit("/", 1)[-1].lower() == "qwen3.7-plus":
        request["enable_thinking"] = False
    body = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()
    _require(len(body) <= 16384)
    return body
