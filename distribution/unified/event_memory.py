"""Owner preferences persist. Arms never do. / 持久保存偏好，单次触发仅限当前会话。"""
from copy import deepcopy

from . import domain_identity as ids, goal_planner, goal_policy
from .agent_service import error, number, ok, valid_name

_LIMIT = 8
_OBSERVATIONS = 16
_CHANGES = 8
_BASE = {"actor", "name", "goal", "epoch", "version", "enabled", "goal_id"}
_EXT = {"schedule", "count", "review", "observations", "changes", "stopped"}
_SCHEDULE = {"every", "until", "last"}


def require(condition):
    if not condition:
        raise ValueError("invalid file watch")


def _count(n):
    return type(n) is int and 0 <= n < 2**63


def _interval(n):
    return number(n) and n <= 86400


def validate(domain):
    rows, files = domain["memories"], domain["base"]["files"]
    agents, goals = domain["identity"]["agents"], domain.get("goals", [])
    require(type(rows) is list and 1 <= len(rows) <= _LIMIT)
    seen = set()
    for row in rows:
        require(type(row) is dict and row.keys() in (_BASE, _BASE | _EXT))
        actor, name, n = row["actor"], row["name"], row["goal_id"]
        goal_planner.compile_goal(row["goal"], name)
        require(type(actor) is str and actor in agents and name in files and (actor, name) not in seen)
        seen.add((actor, name))
        require(number(row["epoch"]) and row["epoch"] == agents[actor]["epoch"])
        require(type(row["enabled"]) is bool and number(row["version"])
                and row["version"] <= files[name]["version"]
                and (not row["enabled"] or row["version"] == files[name]["version"]))
        if n is not None:
            require(number(n) and n <= len(goals))
            require(all(row[k] == goals[n-1][k] for k in ("actor", "epoch", "goal", "name")))
        if _EXT <= row.keys():
            _validate_history(row, files[name], domain["identity"]["clock"])


def _validate_history(row, file, clock):
    schedule, obs, changes = row["schedule"], row["observations"], row["changes"]
    total, stopped = row["count"], row["stopped"]
    require(type(obs) is list and len(obs) <= _OBSERVATIONS)
    # A full window discards its oldest half only on explicit rescheduling.
    # 仅在手动重设已满的时间表时，丢弃较早的一半记录。
    half = _OBSERVATIONS // 2
    require(type(row["review"]) is bool and _count(total)
            and (total == len(obs) or (total > len(obs) >= half and (total - len(obs)) % half == 0)))
    at = version = 0
    for o in obs:
        require(type(o) is dict and o.keys() == {"at", "version", "bytes"}
                and number(o["at"]) and at <= o["at"] <= clock
                and number(o["version"]) and version <= o["version"] <= file["version"]
                and number(o["bytes"]) and o["bytes"] <= 80
                and (o["version"] != file["version"] or o["bytes"] == len(file["text"])))
        at, version = o["at"], o["version"]
    require(stopped is None or (schedule is None and number(stopped) and at <= stopped <= clock))
    if schedule is not None:
        require(type(schedule) is dict and schedule.keys() == _SCHEDULE
                and _interval(schedule["every"]) and number(schedule["until"])
                and schedule["until"] <= clock + 604800
                and (len(obs) < _OBSERVATIONS or schedule["last"] is None)
                and total < 2**63 - 1)
        last = schedule["last"]
        require(last is None or (number(last) and last == at <= schedule["until"]))
    require(type(changes) is list and len(changes) <= _CHANGES)
    changed_at = count = 0
    for c in changes:
        require(type(c) is dict and c.keys() == {"at", "every", "count"}
                and number(c["at"]) and changed_at <= c["at"] <= clock
                and _interval(c["every"]) and _count(c["count"]) and count <= c["count"] <= total)
        changed_at, count = c["at"], c["count"]


class Memory:
    def __init__(self, domain):
        self.d = domain
        self.rows = domain.domain.get("memories", [])
        self.arms = {}

    def _sync(self):
        if self.rows:
            self.d.domain["memories"] = self.rows
        else:
            self.d.domain.pop("memories", None)

    def rotate(self, actor):
        self.rows[:] = [r for r in self.rows if r["actor"] != actor]
        self.arms = {k: v for k, v in self.arms.items() if k[0] != actor}
        self._sync()
        self.d._wake()

    def disarm(self, grant):
        self.arms = {k: v for k, v in self.arms.items() if v != grant}

    def _view(self, row):
        return dict(deepcopy(row), armed=(row["actor"], row["name"]) in self.arms)

    def _linked(self, row):
        return self.d.goals.rows[row["goal_id"]-1] if row["goal_id"] else None

    def edited(self, name):
        """Called under the domain lock, before committing a successful edit."""
        d = self.d
        pending = []
        for row in self.rows:
            if row["name"] != name or not row["enabled"]:
                continue
            row["version"] = d.state["files"][name]["version"]
            gid = self.arms.pop((row["actor"], name), None)
            prior = self._linked(row)
            if prior and prior["status"] not in ("done", "cancelled"):
                continue
            if len(d.goals.rows) >= 32:
                row["enabled"] = False
                continue
            goal = d.goals.preview(row["actor"], row["goal"], name)
            row["goal_id"] = goal["id"]
            if gid is not None:
                pending.append((goal["id"], gid))
        # Never dispatch before the file and previews have committed together.
        # 文件和预览一同落盘后才允许派发，重启不重放。
        d._save()
        for n, gid in pending:
            reply = d.goals.command(dict(op="goal.step", id=n, grant=gid))
            if d.stopped or reply.get("error") == "uncertain":
                raise RuntimeError("uncertain watch execution")

    def _arm(self, row, gid):
        goal = self._linked(row)
        if (not row["enabled"] or row["goal"] == "guard" or not number(gid)
                or gid in self.arms.values() or (row["actor"], row["name"]) in self.arms
                or goal and goal["status"] not in ("done", "cancelled")):
            return error()
        d = self.d
        before = d.identity["clock"]
        try:
            goal_policy.check(d.identity, row["actor"], row["epoch"], row["name"], row["version"],
                              ["memory.read"], [gid], watermark=d.identity)
        except ValueError:
            return error()
        finally:
            if before != d.identity["clock"]:
                d._save()
        self.arms[row["actor"], row["name"]] = gid
        return ok(self._view(row))

    def _schedule(self, row, every, until):
        if not (_interval(every) and number(until)) or row.get("count", 0) == 2**63 - 1:
            return error()
        d = self.d
        before = d.identity["clock"]
        try:
            now = ids.observe(d.identity)
            if not now < until <= now + 604800:
                return error()
        except ValueError:
            return error()
        finally:
            if before != d.identity["clock"]:
                d._save()
        if "schedule" not in row:
            row.update(schedule=None, count=0, review=False, observations=[], changes=[], stopped=None)
        prior = row["schedule"]
        if prior is not None:
            # A measured adjustment records the prior interval and count. / 实测调整记录旧间隔与计数。
            row["changes"].append(dict(at=now, every=prior["every"], count=row["count"]))
            del row["changes"][:-_CHANGES]
        if len(row["observations"]) >= _OBSERVATIONS:
            # Keep recent audit evidence and make room for the next run. / 保留近期审计证据，为下一轮腾出空间。
            del row["observations"][:-(_OBSERVATIONS // 2)]
        row.update(schedule=dict(every=every, until=until, last=None), stopped=None, review=False)
        self._sync()
        d._save()
        d._wake()
        return ok(self._view(row))

    def next_due(self):
        """Earliest due time for the resident timer, or None.
        / 常驻计时器的最早到期时刻，无时间表则为空。"""
        due = []
        for row in self.rows:
            schedule = row.get("schedule")
            if row["enabled"] and schedule is not None:
                if schedule["last"] is None:
                    return 0
                due.append(min(schedule["until"] + 1, schedule["last"] + schedule["every"]))
        return min(due, default=None)

    def tick(self):
        """Record due observations only. Never dispatch, debit or arm.
        / 仅记录到期观测，不派发、不扣次、不预置。"""
        d = self.d
        active = [r for r in self.rows if r.get("schedule") is not None and r["enabled"]]
        if not active:
            return
        before = d.identity["clock"]
        try:
            now = ids.observe(d.identity)
        except ValueError:
            return
        changed = False
        for row in active:
            schedule = row["schedule"]
            if now > schedule["until"]:
                row["schedule"] = None  # Expired. / 已过期。
                changed = True
            elif schedule["last"] is None or now >= schedule["last"] + schedule["every"]:
                file = d.state["files"].get(row["name"])
                obs = row["observations"]
                if file is None or len(obs) >= _OBSERVATIONS:
                    row["schedule"] = None  # Missing file or reached cap. / 文件缺失或已达上限。
                    changed = True
                    continue
                obs.append(dict(at=now, version=file["version"], bytes=len(file["text"].encode("ascii"))))
                row["count"] += 1
                if len(obs) >= 2 and obs[-1]["version"] != obs[-2]["version"]:
                    row["review"] = True  # Flag only. Review stays with the owner. / 仅置标记，复核仍归操作员。
                if len(obs) >= _OBSERVATIONS or row["count"] == 2**63 - 1:
                    row["schedule"] = None  # The cap pauses the schedule. / 达上限即暂停时间表。
                schedule["last"] = now
                changed = True
        if changed or before != d.identity["clock"]:
            d._save()

    def command(self, req):
        op, fields = req["op"], req.keys() - {"op"}
        if op == "memory.list" and not fields:
            return ok([self._view(r) for r in self.rows])
        actor, name = req.get("actor"), req.get("name")
        agents, files = self.d.identity["agents"], self.d.state["files"]
        if type(actor) is not str or actor not in agents or not valid_name(name) or name not in files:
            return error()
        key = actor, name
        row = next((r for r in self.rows if (r["actor"], r["name"]) == key), None)
        scope = {"actor", "name"}
        if op == "memory.set" and fields == scope | {"goal"}:
            try:
                goal_planner.compile_goal(req["goal"], name)
            except ValueError:
                return error()
            if row is None:
                if len(self.rows) >= _LIMIT:
                    return error()
                row = {}
                self.rows.append(row)
            row.update(actor=actor, name=name, epoch=agents[actor]["epoch"], goal=req["goal"],
                       version=files[name]["version"], enabled=True, goal_id=None,
                       schedule=None, count=0, review=False, observations=[], changes=[], stopped=None)
        elif row is None:
            return error()
        elif op == "memory.arm" and fields == scope | {"grant"}:
            return self._arm(row, req["grant"])
        elif op == "memory.schedule" and fields == scope | {"every", "until"}:
            return self._schedule(row, req["every"], req["until"])
        elif op == "memory.suggest" and fields == scope | {"version", "label"}:
            goal = self._linked(row)
            version, label = req["version"], req["label"]
            if (not row["enabled"] or not goal or goal["status"] not in ("preview", "paused")
                    or goal["id"] in self.d.goals.active or not number(version)
                    or not goal["version"] < version == row["version"]
                    or type(label) is not str or label not in ("recheck", "stop")):
                return error()
            reply = dict(goal_id=goal["id"], version=version, label=label, remaining=[])
            if label == "recheck":
                proposal = self.d.goals.propose_revision(goal, version)
                if not proposal["ok"]:
                    return error()
                revised = proposal["data"]
                reply["remaining"] = revised["caps"][len(revised["tasks"]):]
            return ok(reply)
        elif fields != scope:
            return error()
        elif op == "memory.show":
            return ok(self._view(row))
        elif op == "memory.stop":
            if "schedule" not in row or row["schedule"] is None:
                return error()
            try:
                row["stopped"] = ids.observe(self.d.identity)
            except ValueError:
                # Stopping needs no fresh authority. / 时钟回拨不阻止停用。
                row["stopped"] = self.d.identity["clock"]
            row["schedule"] = None
        elif op == "memory.forget":
            self.rows.remove(row)
        elif op == "memory.pause" and row["enabled"]:
            row["enabled"] = False
        elif op == "memory.resume" and not row["enabled"]:
            row.update(enabled=True, version=files[name]["version"])
        else:
            return error()
        self.arms.pop(key, None)
        self._sync()
        self.d._save()
        self.d._wake()
        return ok(True if op == "memory.forget" else self._view(row))
