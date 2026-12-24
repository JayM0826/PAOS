"""One operator-pinned IPv4 connection. No discovery, proxy or retry.
单次直连操作者核准的 IPv4 地址，不做解析、代理或重试。
"""
from hashlib import sha256
import ipaddress
import json
import os
import re
import select
import socket
import stat
import sys
import time

from ..inference import guest_status, provider, tunnel_trial
from . import doc_task


_HOST = "llmapi.paratera.com"
_MODEL = "Qwen3.7-Plus"
_PATH = "/v1/chat/completions"


def check_fd(fd):
    """The trusted launcher supplies a read-only anonymous pipe.
    由受信启动器供应匿名管道的只读端。
    """
    provider._require(sys.platform == "linux" and type(fd) is int and fd >= 3)
    import fcntl

    info = os.fstat(fd)
    provider._require(stat.S_ISFIFO(info.st_mode) and info.st_nlink == 1
                      and os.readlink(f"/proc/self/fd/{fd}") == f"pipe:[{info.st_ino}]"
                      and fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY)


def _read(fd, deadline, limit):
    ready = select.poll()
    ready.register(fd, select.POLLIN)
    data = bytearray()
    while len(data) <= limit:
        try:
            part = os.read(fd, 1)
        except BlockingIOError:
            provider._require(ready.poll(int(1000 * provider._remaining(deadline))))
            continue
        provider._require(part and part != b"\r")
        if part == b"\n":
            return data.decode("ascii")
        data.extend(part)
    raise ValueError("bad frame")


def _config(line):
    cfg = json.loads(line, object_pairs_hook=provider._unique)
    provider._require(type(cfg) is dict and cfg.keys() == {"ip", "pin", "ca_pem"}
                      and all(type(v) is str and v.isascii() for v in cfg.values())
                      and re.fullmatch("[0-9a-f]{64}", cfg["pin"]))
    ip = ipaddress.IPv4Address(cfg["ip"])
    provider._require(str(ip) == cfg["ip"] and ip.is_global and not ip.is_reserved
                      and not ip.is_multicast and not ip.is_loopback and not ip.is_link_local)
    return str(ip), cfg["pin"], guest_status._context(cfg["ca_pem"])


def _key(fd, deadline):
    # A preprovisioned pipe must end immediately after the credential.
    # 预供应管道在凭据行后必须立即结束。
    key = _read(fd, deadline, 512)
    provider._require(re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", key) and os.read(fd, 1) == b"")
    return key


def _attempt(fd, lease):
    """Internal only. credential.query owns the descriptor and redacts errors.
    仅供内部调用。由 credential.query 负责关闭描述符并隐去异常细节。
    """
    check_fd(fd)
    lease.check_owner()
    os.set_inheritable(fd, False)
    os.set_blocking(fd, False)
    deadline = time.monotonic() + 25
    # Do not read ahead into the credential while parsing the public envelope.
    # 解析公开配置时禁止预读后面的凭据字节。
    ip, pin, ctx = _config(_read(fd, deadline, 65536))
    lease.bind_peer(_HOST, _MODEL, pin)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
        raw.settimeout(provider._remaining(deadline))
        raw.connect((ip, 443))
        raw.settimeout(provider._remaining(deadline))
        with ctx.wrap_socket(raw, server_hostname=_HOST) as tls:
            leaf = tls.getpeercert(binary_form=True)
            provider._require(type(leaf) is bytes and leaf and sha256(leaf).hexdigest() == pin)
            provider._remaining(deadline)
            key = lease.take(_HOST, _MODEL, lambda: _key(fd, deadline), pin=pin)
            body = provider._payload(_MODEL, key, doc_task.TEXT, doc_task.MAX_OUTPUT, provider.SYSTEM)
            data = provider._exchange(tls, _HOST, 443, _PATH, key, body, deadline)
            reply = tunnel_trial._decode(data, _MODEL, provider.Reply)
            provider._remaining(deadline)
            provider._require(reply.label == "system" and 1 <= reply.prompt_tokens <= 4096
                              and 1 <= reply.completion_tokens <= doc_task.MAX_OUTPUT)
            return reply
