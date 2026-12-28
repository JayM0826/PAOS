"""Trusted built-ins and live owner inventory. / 内置能力与所有者可见的实时资源。

Discovery confers no authority. Inspect validated state under the domain lock.
发现不产生授权。调用方持本地域锁读取已验证的状态。
"""

_SERVICES = (
    ("file.inspect", "file-version", "bytes", "name", "read"),
    ("file.protect", "file-version", "locked", "name", "protect"),
    ("memory.read", "available", "MiB", None, "read"),
)
FILE_CAPS = tuple(row[0] for row in _SERVICES if row[1] == "file-version")


def services():
    return [dict(cap=cap, version=1, scope=scope, unit=unit, effect=effect,
                 approval="once", outbound=False, input=argument)
            for cap, scope, unit, argument, effect in _SERVICES]


def can_protect(state, name):
    return (name in state["files"] and name not in state["protected"] and not any(
        t["cap"] == "file.protect" and t["name"] == name and t["status"] in ("draft", "approved")
        for t in state["tasks"]))


def discover(state):
    # Zero is the discovery sentinel for an unversioned resource, never a file version.
    # 零仅表示无版本的资源，不表示文件版本。
    rows = [dict(cap="memory.read", name="", version=0)]
    for name, item in sorted(state["files"].items()):
        for cap in FILE_CAPS:
            if cap != "file.protect" or can_protect(state, name):
                rows.append(dict(cap=cap, name=name, version=item["version"]))
    return rows


def available(state, cap, name, version):
    return (type(cap) is str and type(name) is str and type(version) is int
            and dict(cap=cap, name=name, version=version) in discover(state))
