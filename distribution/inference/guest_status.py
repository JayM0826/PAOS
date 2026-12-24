"""One approved guest status classification. / 一次获批的来宾状态分类。"""

from hashlib import sha256
import re
import socket
import ssl
import time

from . import provider, tunnel_trial


_ADDRESS = ("10.0.2.100", 443)
_PATH = "/v1/chat/completions"
_SAMPLE = "Show system storage status."


def _context(ca_pem):
    provider._require(type(ca_pem) in (str, bytes) and 0 < len(ca_pem) <= 1 << 20)
    if type(ca_pem) is bytes:
        ca_pem = ca_pem.decode("ascii")
    provider._require(ca_pem.isascii() and "-----BEGIN CERTIFICATE-----" in ca_pem)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.hostname_checks_common_name = False
    ctx.load_verify_locations(cadata=ca_pem)
    provider._require(ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
                      and ctx.keylog_filename is None)
    return ctx


def _attempt(host, model, pin, ca_pem, read_key, *, document=False):
    phase = "config"
    try:
        deadline = time.monotonic() + 25
        provider._require(type(host) is str and 1 <= len(host) <= 253
                          and type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin)
                          and callable(read_key))
        provider._require(provider._target("https://" + host + _PATH, None) == (host, 443, _PATH))
        provider.validate_model(model)
        provider._require(type(document) is bool)
        if document:
            provider._require(host == "llmapi.paratera.com" and model == "Qwen3.7-Plus")
        ctx = _context(ca_pem)

        # Transparent TCP relay only. The guest authenticates the origin, and
        # never sends HTTP CONNECT, DNS queries or credentials to a proxy.
        # 透明 TCP 转发，来宾自行验证源站，不向代理发送 CONNECT、DNS 或凭据。
        phase = "tunnel"
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
            raw.settimeout(provider._remaining(deadline))
            raw.connect(_ADDRESS)
            phase = "certificate"
            raw.settimeout(provider._remaining(deadline))
            with ctx.wrap_socket(raw, server_hostname=host) as tls:
                leaf = tls.getpeercert(binary_form=True)
                provider._require(type(leaf) is bytes and leaf and sha256(leaf).hexdigest() == pin)
                provider._remaining(deadline)
                phase = "credential"
                key = read_key()
                body = provider._payload(model, key, "show memory" if document else _SAMPLE, 32, provider.SYSTEM)
                provider._remaining(deadline)
                phase = "https"
                data = provider._exchange(tls, host, 443, _PATH, key, body, deadline)
                phase = "response"
                reply = tunnel_trial._decode(data, model, provider.Reply)
                provider._remaining(deadline)
                phase = "policy"
                provider._require(reply.label == "system")
        return reply
    except Exception:
        return phase


def query(host, model, pin, ca_pem, read_key, *, document=False) -> provider.Reply:
    """Caller owns admission, durable intent and a bounded credential callback.
    调用方负责准入、持久化意图和受限的凭据回调。失败后不重试。
    """
    result = _attempt(host, model, pin, ca_pem, read_key, document=document)
    if type(result) is provider.Reply:
        return result
    # Raise outside the sensitive frame and any active exception handler.
    # 离开含敏感值的调用帧及异常处理块后，仅传递固定阶段。
    del read_key, ca_pem
    raise provider.ProviderError(result) from None
