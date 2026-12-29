"""Owner preferences persist. Arms never do. / 持久保存偏好，单次触发仅限当前会话。"""
from . import goal_planner, goal_policy
from .agent_service import error, number, ok, valid_name

_LIMIT = 8


def require(condition):
    if not condition:
        raise ValueError("invalid file watch")


def validate(domain):
    rows, files = domain["memories"], domain["base"]["files"]
    agents, goals = domain["identity"]["agents"], domain.get("goals", [])
    require(type(rows) is list and 1 <= len(rows) <= _LIMIT)
    seen = set()
    for row in rows:
        require(type(row) is dict and row.keys() == {
            "actor", "name", "goal", "epoch", "version", "enabled", "goal_id"})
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

    def disarm(self, grant):
        self.arms = {k: v for k, v in self.arms.items() if v != grant}

    def _view(self, row):
        return dict(row, armed=(row["actor"], row["name"]) in self.arms)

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
                       version=files[name]["version"], enabled=True, goal_id=None)
        elif row is None:
            return error()
        elif op == "memory.arm" and fields == scope | {"grant"}:
            return self._arm(row, req["grant"])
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
        return ok(True if op == "memory.forget" else self._view(row))
