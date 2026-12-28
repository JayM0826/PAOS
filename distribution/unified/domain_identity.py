"""Local owner and scoped grants for two fixed agents. / 本地所有者与双智能体限权委托。

Assume a private device, trusted operator, process binding and intact volume.
Random labels are not keys. Neither a malicious disk restore nor a forged RTC
is covered. Serialize mutations and commit with the task before dispatch.
假设设备私有，操作者、进程绑定和卷可信。随机标识不是密钥，无法抵御恶意
回滚整卷或伪造时钟。调用方串行修改，授权扣次与任务同卷提交后才能派发。
"""

from copy import deepcopy
import os
import re
import time

from .resource_registry import FILE_CAPS


_ACTORS = ("alpha", "beta")
_MAX = 2**63 - 1
MAX_GRANTS = 32
MAX_USES = 32
MAX_SECONDS = 86400
_FIELDS = {"gid", "actor", "epoch", "cap", "name", "version", "uses", "remaining",
           "issued", "expires", "revoked"}


def _require(ok):
    if not ok:
        raise ValueError("invalid identity or delegation")


def _integer(n, low=1, high=_MAX):
    return type(n) is int and low <= n <= high


def _scope(actor, cap, name, version):
    _require(type(actor) is str and actor in _ACTORS and type(cap) is str and type(name) is str)
    if cap == "memory.read":
        _require(name == "" and version is None)
    else:
        _require(cap in FILE_CAPS and _integer(version)
                 and re.fullmatch("[a-z][a-z0-9]{0,11}", name))


def _now():
    now = int(time.time())
    _require(_integer(now))
    return now


def new():
    ids = dict(owner=os.urandom(16).hex(), clock=_now(), grants=[],
               agents={a: dict(id=os.urandom(16).hex(), epoch=1) for a in _ACTORS})
    validate(ids)
    return ids


def validate(ids):
    """Check stored structure without requiring a live clock. / 仅校验卷内结构，不依赖当前时钟。"""
    _require(type(ids) is dict and ids.keys() == {"owner", "clock", "agents", "grants"})
    agents, grants, clock = ids["agents"], ids["grants"], ids["clock"]
    _require(_integer(clock) and type(agents) is dict and agents.keys() == set(_ACTORS))
    labels = [ids["owner"]]
    for item in agents.values():
        _require(type(item) is dict and item.keys() == {"id", "epoch"} and _integer(item["epoch"]))
        labels.append(item["id"])
    _require(all(type(s) is str and re.fullmatch("[0-9a-f]{32}", s) for s in labels)
             and len(set(labels)) == len(labels))
    _require(type(grants) is list and len(grants) <= MAX_GRANTS)
    # GIDs are append-only. Old epochs survive only as revoked records.
    # 编号只追加不复用。历史身份代次仅可保留已撤销的记录。
    prior = dict.fromkeys(_ACTORS, 1)
    issued = 1
    for gid, row in enumerate(grants, 1):
        _require(type(row) is dict and row.keys() == _FIELDS and _integer(row["gid"], gid, gid))
        actor = row["actor"]
        _scope(actor, row["cap"], row["name"], row["version"])
        current = agents[actor]["epoch"]
        _require(_integer(row["epoch"], prior[actor], current)
                 and type(row["revoked"]) is bool and (row["epoch"] == current or row["revoked"])
                 and _integer(row["uses"], 1, MAX_USES)
                 and _integer(row["remaining"], 0, row["uses"])
                 and _integer(row["issued"], issued, clock)
                 and _integer(row["expires"], row["issued"] + 1, min(_MAX, row["issued"] + MAX_SECONDS)))
        prior[actor], issued = row["epoch"], row["issued"]


def info(ids):
    """Owner-only snapshot. / 仅供所有者查询的独立快照。"""
    validate(ids)
    return deepcopy(ids)


def observe(ids):
    """Persist this watermark even on expiry denial. / 即使因过期拒绝也要持久保存时间水位。"""
    validate(ids)
    now = _now()
    _require(now >= ids["clock"])
    ids["clock"] = now
    return now


def grant(ids, actor, cap, name, version, uses, seconds):
    _scope(actor, cap, name, version)
    _require(_integer(uses, 1, MAX_USES) and _integer(seconds, 1, MAX_SECONDS))
    now = observe(ids)
    grants = ids["grants"]
    _require(len(grants) < MAX_GRANTS and now <= _MAX - seconds)
    gid = len(grants) + 1
    grants.append(dict(gid=gid, actor=actor, epoch=ids["agents"][actor]["epoch"], cap=cap,
                       name=name, version=version, uses=uses, remaining=uses, issued=now,
                       expires=now + seconds, revoked=False))
    return gid


def _record(ids, gid):
    _require(_integer(gid, 1, len(ids["grants"])))
    return ids["grants"][gid - 1]


# Revocation and rotation remain possible during clock rollback.
# 即使时钟回拨，所有者仍可撤权或轮换身份代次。
def revoke(ids, gid):
    validate(ids)
    row = _record(ids, gid)
    _require(not row["revoked"])
    ids["clock"] = max(ids["clock"], _now())
    row["revoked"] = True


def rotate(ids, actor):
    validate(ids)
    _require(type(actor) is str and actor in _ACTORS)
    agent = ids["agents"][actor]
    _require(agent["epoch"] < _MAX)
    ids["clock"] = max(ids["clock"], _now())
    agent["epoch"] += 1
    for row in ids["grants"]:
        if row["actor"] == actor:
            row["revoked"] = True


def consume(ids, gid, actor, cap, name, version):
    """Use the caller's trusted actor and current file version. / 由服务传入可信主体和当前文件版本。"""
    _scope(actor, cap, name, version)
    now = observe(ids)
    row = _record(ids, gid)
    _require(row["actor"] == actor and row["epoch"] == ids["agents"][actor]["epoch"]
             and row["cap"] == cap and row["name"] == name and row["version"] == version
             and not row["revoked"] and now < row["expires"] and row["remaining"] > 0)
    row["remaining"] -= 1
