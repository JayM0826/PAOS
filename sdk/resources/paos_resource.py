"""Preview one Full domain request offline. / 离线预览一次 Full 域请求。"""
import json
import re
import sys


def require(condition):
    if not condition:
        raise ValueError("invalid discovery")


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def preview(raw, actor, target):
    """Return text for operator review only. / 只返回供操作员审核的文本。"""
    require(actor in ("alpha", "beta") and len(raw) <= 8192)
    reply = json.loads(raw.decode("ascii"), object_pairs_hook=unique)
    require(type(reply) is dict and reply.keys() == {"ok", "data"} and reply["ok"] is True)
    rows = reply["data"]
    require(type(rows) is list and len(rows) <= 65)
    seen = set()
    files = {}
    for row in rows:
        require(type(row) is dict and row.keys() == {"cap", "name", "version"})
        cap, name, version = row["cap"], row["name"], row["version"]
        require(type(name) is str and type(cap) is str and type(version) is int)
        require((cap, name) not in seen)
        seen.add((cap, name))
        if cap == "memory.read":
            require(name == "" and version == 0)
        else:
            require(cap in ("file.inspect", "file.protect") and 0 < version < 2**63)
            require(re.fullmatch("[a-z][a-z0-9]{0,11}", name))
            require(files.setdefault(name, version) == version and len(files) <= 32)
    require(("file.inspect", target) in seen)
    return (f"Review only | resource grant {actor} file.inspect {target} {files[target]} 1 300\n"
            f"After approval | resource call {actor} G")


if __name__ == "__main__":
    try:
        _, agent, filename = sys.argv
        print(preview(sys.stdin.buffer.read(8193), agent, filename))
    except (ValueError, RecursionError, OSError):
        sys.exit("No preview. Check ACTOR NAME and the resource list JSON.")
