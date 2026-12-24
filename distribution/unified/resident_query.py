"""Guest HTTPS for a consumed public sample only. / 仅处理已扣减次数的公开样本。"""
import os
import re
import socket

from ..inference import guest_status, provider
from . import alpha_guest as control, doc_task


def _attempt(*, lease=None, isolated=False):
    provider._require(type(isolated) is bool)
    if isolated:
        provider._require(lease is not None and os.geteuid() == os.getegid() == 1102)
        lease.check_owner()
    else:
        provider._require(os.geteuid() == os.getegid() == 1101)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as channel:
        channel.settimeout(control._TIMEOUT)
        channel.connect(control._ADDRESS)
        host, model, pin, ca_pem = control._config(channel)
        provider._require(host == "llmapi.paratera.com" and model == doc_task.MODEL)
        if isolated:
            lease.bind_peer(host, model, pin)
        requested = received = False

        def read_key():
            # READY follows TLS and leaf validation. Consume before sending.
            # TLS 和叶证书校验后才发送 READY。发送前即消耗本次机会。
            nonlocal requested, received
            provider._require(not requested)
            requested = True
            channel.settimeout(control._TIMEOUT)
            channel.sendall(b"READY\n")
            value = control._line(channel, 512)
            provider._require(re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", value))
            received = True
            return value

        def release():
            if isolated:
                return lease.take(host, model, read_key, pin=pin)
            return read_key() if lease is None else lease.take(host, model, read_key)

        reply = guest_status.query(host, model, pin, ca_pem, release, document=True)
        provider._require(received and type(reply) is provider.Reply and reply.label == "system"
                          and 1 <= reply.prompt_tokens <= 4096
                          and 1 <= reply.completion_tokens <= doc_task.MAX_OUTPUT)
        return reply


def query(text) -> provider.Reply:
    """Called by doc_task.dispatch after durable consumption. No retries or logs.
    仅由调度器持久化扣减后调用。不重试、不记录通道内容。
    """
    provider._require(type(text) is str and text == doc_task.TEXT)
    try:
        return _attempt()
    except Exception:
        pass
    raise provider.ProviderError("guest classification unavailable") from None
