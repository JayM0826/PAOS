"""Aggregate views in the trusted Full guest. No app-supplied paths or identifiers.
可信 Full 来宾中的汇总视图。不接受应用传入的路径或标识符。
"""
import json
import os
from pathlib import Path
import re


def _entries(path, limit):
    with os.scandir(path) as entries:
        for index, entry in enumerate(entries):
            if index >= limit:
                raise ValueError("view unavailable")
            yield entry


def _network():
    # sysfs also exposes non-interface attributes like bonding_masters.
    # sysfs 还包含 bonding_masters 等非网卡属性。
    count = external = 0
    for entry in _entries("/sys/class/net", 256):
        if not entry.is_symlink():
            continue
        with (Path(entry.path) / "flags").open("rb") as stream:
            raw = stream.read(12)
        if not re.fullmatch(rb"0x[0-9a-fA-F]{1,8}\n", raw):
            raise ValueError("view unavailable")
        count += 1
        if not int(raw, 16) & 0x8:  # IFF_LOOPBACK
            external += 1
    return {"interfaces": count, "non_loopback": external}


def sample(cap):
    """One synthetic document or failure, never a truncated result.
    返回单个虚拟文档，失败时不提供截断结果。
    """
    try:
        if cap == "process.read":
            count = sum(e.name.isascii() and e.name.isdecimal() for e in _entries("/proc", 8192))
            if not count:
                raise ValueError("view unavailable")
            data = {"processes": count}
        elif cap == "devices.read":
            data = {"block_devices": sum(e.is_symlink() for e in _entries("/sys/block", 1024))}
        elif cap == "network.read":
            data = _network()
        else:
            raise ValueError("unknown view")
    except OSError:
        raise ValueError("view unavailable") from None
    return [(cap.split(".")[0] + ".json", json.dumps(data, separators=(",", ":")))]
