"""Single public document adapter for a trusted operator only. Never packaged.
仅供受信操作者使用的单次公开文档适配器。不得打入镜像。
"""
from pathlib import Path
import re
import time

from . import provider as p, tunnel_trial as tunnel


_ROUTE = tunnel.Route("https://llmapi.paratera.com/v1/chat/completions", 7897)
_MODEL = "Qwen3.7-Plus"


def query_once(text, certificate, read_key, marker):
    """Invoke only from an authorized dispatch after durable consumption.
    仅在已授权的调度持久扣减后调用。标记必须位于独占私有目录。
    """
    p._require(type(text) is str and text == "show memory" and callable(read_key)
               and type(certificate) is str and re.fullmatch("[0-9a-f]{64}", certificate))
    marker = Path(marker)
    p._require(marker.is_absolute() and marker.parent.resolve(strict=True) == marker.parent)
    deadline = time.monotonic() + 25
    try:
        with tunnel._channel(_ROUTE, deadline) as (tls, actual):
            p._require(actual == certificate)
            marker.mkdir(mode=0o700)
            key = read_key()
            body = p._payload(_MODEL, key, text, 32, p.SYSTEM)
            raw = p._exchange(tls, _ROUTE.host(), 443, "/v1/chat/completions", key, body, deadline)
            reply = tunnel._decode(raw, _MODEL, p.Reply)
            p._remaining(deadline)
            p._require(reply.label == "system" and reply.prompt_tokens <= 4096)
            return reply
    except Exception:
        pass
    raise p.ProviderError("document broker stopped, do not retry")
