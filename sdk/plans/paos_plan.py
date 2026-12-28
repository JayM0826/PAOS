"""Review a single Full plan offline. / 离线核对单个 Full 计划。"""
import json
import re
import sys

_LIMIT = 2048
_CAPS = {"inspect": "file.inspect", "protect": "file.protect", "memory": "memory.read"}


def require(ok):
    if not ok:
        raise ValueError("invalid proposal")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def preview(raw, label):
    """No transport or execution. / 不连接服务，不执行命令。"""
    require(len(raw) <= _LIMIT)
    reply = json.loads(raw.decode("ascii"), object_pairs_hook=unique)
    require(type(reply) is dict and reply.keys() == {"ok", "data"} and reply["ok"] is True)
    row = reply["data"]
    require(type(row) is dict and row.keys() == {
        "id", "actor", "name", "text", "epoch", "version", "tools", "label", "status", "task"})
    require(row["status"] == "preview" and row["label"] is None and row["task"] is None)
    plan, actor, epoch = row["id"], row["actor"], row["epoch"]
    name, version, tools, text = row["name"], row["version"], row["tools"], row["text"]
    require(type(plan) is int and 1 <= plan <= 32 and actor in ("alpha", "beta"))
    require(type(epoch) is int and 1 <= epoch < 2**63)
    require(type(text) is str and 1 <= len(text) <= 80 and text.isascii() and text.isprintable() and text.strip())
    require(type(name) is str and type(version) is int)
    if name:
        require(re.fullmatch("[a-z][a-z0-9]{0,11}", name) and 0 < version < 2**63)
        require(tools in (["inspect"], ["inspect", "protect"]))
    else:
        require(version == 0 and tools == ["memory"])

    # Never interpolate the request text into commands. / 不将请求正文拼入命令。
    if label == "unsupported":
        return f"Stop without a grant | plan select {plan} unsupported"
    require(label in tools)
    return (f"Review selection | plan select {plan} {label}\n"
            f"Only after approval | resource grant {actor} {_CAPS[label]} {name or '-'} {version} 1 300\n"
            f"After checking grant G | plan run {plan} G")


if __name__ == "__main__":
    try:
        _, selected = sys.argv
        print(preview(sys.stdin.buffer.read(_LIMIT + 1), selected))
    except (ValueError, RecursionError, OSError):
        sys.exit("No preview. Check the plan ask JSON and the proposed label.")
