"""One guest classification, then a fixed local capacity check.
来宾只分类一次，再执行固定的本地空间检查。
"""
import json
import os
import re
import socket
import sys
import time

from ..inference import guest_status, provider


_ADDRESS = ("10.0.2.101", 444)
_MAX_CONFIG = 64 << 10
_TIMEOUT = 15
_PHASES = ("config", "tunnel", "certificate", "credential", "https", "response", "policy")


def _require(ok):
    if not ok:
        raise ValueError("alpha guest denied")


def _line(channel, limit):
    deadline = time.monotonic() + _TIMEOUT
    buf = bytearray()
    while len(buf) <= limit:
        left = deadline - time.monotonic()
        _require(left > 0)
        channel.settimeout(left)
        part = channel.recv(min(16384, limit+1-len(buf)))
        _require(part)
        buf.extend(part)
        if b"\n" in part:
            _require(len(buf) <= limit+1 and buf.endswith(b"\n") and buf.count(b"\n") == 1 and b"\r" not in buf)
            return buf[:-1].decode("ascii")
    raise ValueError("line too long")


def _fields(items):
    result = dict(items)
    _require(len(result) == len(items))
    return result


def _config(channel):
    data = json.loads(_line(channel, _MAX_CONFIG), object_pairs_hook=_fields)
    _require(type(data) is dict and data.keys() == {"host", "model", "pin", "ca_pem"}
             and all(type(v) is str and v.isascii() and v for v in data.values()))
    host, model = data["host"], data["model"]
    _require(re.fullmatch("[a-z0-9.-]{1,253}", host) and re.fullmatch("[a-f0-9]{64}", data["pin"])
             and "-----BEGIN CERTIFICATE-----" in data["ca_pem"])
    provider.validate_endpoint(f"https://{host}/v1/chat/completions")
    provider.validate_model(model)
    return host, model, data["pin"], data["ca_pem"]


def _storage():
    state = os.statvfs("/state")
    _require(type(state.f_bavail) is int and state.f_bavail >= 0
             and type(state.f_frsize) is int and state.f_frsize > 0)
    return "ready" if state.f_bavail * state.f_frsize >= (8 << 20) else "low"


def main():
    stage = "identity"
    try:
        _require(os.geteuid() == os.getegid() == 1101)
        stage = "connect"
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as channel:
            channel.settimeout(_TIMEOUT)
            channel.connect(_ADDRESS)
            stage = "config"
            host, model, pin, ca_pem = _config(channel)
            requested = received = False

            def read_key():
                # Called only after the TLS peer has been verified. Consume before sending.
                # 仅在 TLS 对端核验后回调，发送前即消耗本次机会。
                nonlocal requested, received, stage
                stage = "credential"
                _require(not requested)
                requested = True
                channel.settimeout(_TIMEOUT)
                channel.sendall(b"READY\n")
                value = _line(channel, 512)
                _require(re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", value))
                received = True
                stage = "https"
                return value

            stage = "query"
            reply = guest_status.query(host, model, pin, ca_pem, read_key)
            stage = "response"
            _require(received and type(reply) is provider.Reply and reply.label == "system"
                     and type(reply.prompt_tokens) is int and 1 <= reply.prompt_tokens <= 1_000_000
                     and type(reply.completion_tokens) is int and 1 <= reply.completion_tokens <= 32)
        stage = "storage"
        result = dict(action="system", storage=_storage(), prompt_tokens=reply.prompt_tokens,
                      completion_tokens=reply.completion_tokens, state="DONE")
    except (Exception, KeyboardInterrupt) as exc:
        if (type(exc) is provider.ProviderError and len(exc.args) == 1
                and type(exc.args[0]) is str and exc.args[0] in _PHASES):
            stage = exc.args[0]
        print("PAOS_ALPHA_ERROR", stage, flush=True)
        return 1
    print("PAOS_ALPHA", json.dumps(result, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
