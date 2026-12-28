"""Review a durable Full goal offline. / 离线核对已保存的 Full 目标。"""
import json
import re
import sys

_LIMIT = 12288
_PLANS = {
    "audit": ["memory.read", "file.inspect"],
    "guard": ["file.inspect", "file.protect"],
    "survey": ["memory.read", "file.inspect", "file.protect"],
}


def require(ok):
    if not ok:
        raise ValueError("invalid snapshot")


def number(n, limit=2**63 - 1):
    return type(n) is int and 1 <= n <= limit


def name_ok(name):
    return type(name) is str and re.fullmatch("[a-z][a-z0-9]{0,11}", name)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def reply(line):
    obj = json.loads(line.decode("ascii"), object_pairs_hook=unique)
    require(type(obj) is dict and obj.keys() == {"ok", "data"} and obj["ok"] is True)
    return obj["data"]


def inventory(rows):
    require(type(rows) is list and 1 <= len(rows) <= 65)
    seen, files = set(), {}
    for item in rows:
        require(type(item) is dict and item.keys() == {"cap", "name", "version"})
        name, cap, version = item["name"], item["cap"], item["version"]
        require(type(cap) is str and type(name) is str and (cap, name) not in seen)
        if cap == "memory.read":
            require(name == "" and type(version) is int and version == 0)
        else:
            require(cap in ("file.inspect", "file.protect") and name_ok(name) and number(version))
            require(files.setdefault(name, version) == version and len(files) <= 32)
        seen.add((cap, name))
    require(("memory.read", "") in seen and all(("file.inspect", name) in seen for name in files))
    return seen, files


def preview(raw):
    require(len(raw) <= _LIMIT)
    goal_line, resource_line = raw.splitlines()
    row = reply(goal_line)
    seen, files = inventory(reply(resource_line))
    require(type(row) is dict and row.keys() - {"superseded"} == {
        "id", "actor", "epoch", "goal", "name", "version", "caps", "tasks", "status"})
    gid, name, version = row["id"], row["name"], row["version"]
    require(number(gid, 32) and name_ok(name) and number(version) and files.get(name, 0) >= version)
    require(row["actor"] in ("alpha", "beta") and number(row["epoch"]))
    caps, done, old = row["caps"], row["tasks"], row.get("superseded", [])
    require(type(row["goal"]) is str and caps == _PLANS.get(row["goal"]) and type(caps) is list)
    require(type(done) is list and type(old) is list and len(done) < len(caps))
    require(row["status"] == ("paused" if done else "preview"))
    require(all(number(n, 128) for n in done + old) and len(set(done + old)) == len(done + old))
    require(done == sorted(done) and old == sorted(old))
    if "superseded" in row:
        require(row["goal"] != "audit" and 0 < len(old) < version)
        prefix = int(row["goal"] == "survey")
        require(len(done) >= prefix and (not prefix or done[0] < old[0]))
        require(all(n > old[-1] for n in done[prefix:]))
    # Require the entire remaining path. A changed document invalidates its inspection.
    # 核对剩余路径。文档改变后必须重新检查新版本。
    changed = files[name] > version
    start = min(len(done), caps.index("file.inspect")) if changed else len(done)
    require(all((cap, "" if cap == "memory.read" else name) in seen for cap in caps[start:]))
    if changed:
        return f"Review | goal replan {gid} {files[name]}"
    return f"Review {caps[start]} | goal step {gid} G"


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 1)
        print(preview(sys.stdin.buffer.read(_LIMIT + 1)))
    except (ValueError, OSError, RecursionError):
        sys.exit("Stop. Review fresh goal and resource snapshots with the operator.")
