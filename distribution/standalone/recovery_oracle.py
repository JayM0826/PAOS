"""Independent byte checks for the four fixed Full recovery snapshots.
独立核对 Full 恢复实验四个指定时点的盘面字节。
"""
from hashlib import sha256
import re


# Pages 1 and 18 hold markers. Page 35 holds the last synced generation.
# 第 1、18 页为标记，第 35 页为已同步的高水位。页号从零开始。
_PHASES = {
    # high water, slot 0 payload, slot 1 payload
    "seed": (1, "empty", "pending"),
    "prepared": (1, "cancelled", "pending"),
    "committed": (2, "cancelled", "pending"),
    "done": (3, "uncertain", "done"),
}
_GENERATIONS = {"empty": 0, "pending": 1, "cancelled": 2, "uncertain": 2, "done": 3}
_PIN = b"aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635"
# Compare the wire spelling directly, without parsing or reserializing JSON.
# 直接比对规定的字节表示，避免复用 JSON 解析或序列化路径。
_RECORD = (
    rb'{"allowed":%s,"app":"{\"api\":1,\"id\":\"org.demo.meter\",'
    rb'\"capability\":\"memory.read\",\"view\":\"available_mib\"}",'
    rb'"files":{"demo":"%s"},"generation":%d,"identity":"%s","pin":"%s",'
    b'"result":%s,"task":"%s"}\n'
)


def _check(condition):
    if not condition:
        raise ValueError("unexpected recovery snapshot")


def _record(data, task):
    identity = re.search(rb'"identity":"([0-9a-f]{64})"', data)
    _check(identity)
    result = b"null"
    if task == "done":
        reading = re.search(rb'"result":(0|[1-9][0-9]{0,4}),', data)
        _check(reading and int(reading[1]) <= 65536)
        result = reading[1]
    expected = _RECORD % (
        b"true" if task == "pending" else b"false",
        b"after" if task == "cancelled" else b"before",
        _GENERATIONS[task], identity[1], _PIN, result, task.encode("ascii"),
    )
    _check(data == expected)
    return identity[1]


def _slot(image, page, task, unpublished=False):
    start = page * 4096
    marker = image[start:start + 4096]
    payload = image[start + 4096:start + 17 * 4096]
    data = payload.rstrip(b"\0")
    _check(len(data) <= 4096)
    if unpublished:
        _check(not any(marker))
    else:
        _check(int.from_bytes(marker[:8], "big") == _GENERATIONS[task])
        _check(int.from_bytes(marker[8:12], "big") == len(data))
        _check(marker[12:44] == sha256(data).digest())
        _check(not any(marker[44:4063]))
        _check(marker[4063:4095] == sha256(marker[:44]).digest() and marker[4095] == 165)
    if task == "empty":
        _check(not data)
        return None
    return _record(data, task)


def verify(image: bytes, phase: str) -> None:
    """Check one snapshot. The caller compares identities across boots.
    核对单份盘面，跨次启动身份由调用方比对。
    """
    _check(type(image) is bytes and len(image) == 1048576)
    _check(type(phase) is str and phase in _PHASES)
    water, even, odd = _PHASES[phase]
    _check(image[:4096].rstrip(b"\0") == b"PAOS-JOURNAL-V1\n")
    offset = 35 * 4096
    _check(int.from_bytes(image[offset:offset + 8], "big") == water)
    digest = sha256(b"high-water-v1" + image[offset:offset + 8]).digest()
    _check(image[offset + 8:offset + 40] == digest)
    _check(image.count(b"\0", offset + 40) == len(image) - offset - 40)
    first = _slot(image, 1, even, phase == "prepared")
    second = _slot(image, 18, odd)
    _check(first is None or first == second)
