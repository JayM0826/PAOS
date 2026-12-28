"""Owner-only Linux counts. / 仅向操作员提供 Linux 计数。

Count entries in the guest's trusted procfs/sysfs mounts without opening any
child, following device links or collecting names. Counts can change mid-scan.
只枚举来宾可信伪文件系统，不打开子项、不跟随设备链接、不保存名称。计数可能在扫描时变化。
"""
import os
import sys


_SOURCES = {
    "process": ("/proc/self/task", "threads"),
    "network": ("/sys/class/net", "interfaces"),
    "device": ("/sys/block", "block_devices"),
}
_LIMIT = 4096


def snapshot(kind):
    if sys.platform != "linux" or type(kind) is not str or kind not in _SOURCES:
        raise ValueError("unsupported resource status")
    path, field = _SOURCES[kind]
    count = 0
    try:
        with os.scandir(path) as entries:
            for _ in entries:
                count += 1
                if count > _LIMIT:
                    raise ValueError("resource count exceeds limit")
    except OSError:
        raise ValueError("resource status unavailable") from None
    if kind == "process" and not count:
        raise ValueError("missing current thread")
    return {"kind": kind, field: count}
