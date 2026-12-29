"""Owner goals on the existing domain writer. / 复用本地域的单写入者。"""
from copy import deepcopy
from queue import Queue
from threading import Thread

from . import domain_identity, domain_peer, goal_planner, goal_policy, resource_registry
from .agent_service import error, number, ok


def require(condition):
    if not condition:
        raise ValueError("invalid goal")


def validate(domain):
    rows, base = domain["goals"], domain["base"]
    require(type(rows) is list and 1 <= len(rows) <= 32)
    seen = set()
    for i, row in enumerate(rows, 1):
        require(type(row) is dict and row.keys() - {"superseded"} == {
            "id", "goal", "actor", "epoch", "name", "version", "caps", "tasks", "status"})
        name, actor, version = row["name"], row["actor"], row["version"]
        caps = goal_planner.compile_goal(row["goal"], name)
        require(number(row["id"]) and i == row["id"] and caps == row["caps"])
        require(type(actor) is str and actor in domain["identity"]["agents"]
                and number(row["epoch"]) and row["epoch"] <= domain["identity"]["agents"][actor]["epoch"])
        require(name in base["files"] and number(version) and version <= base["files"][name]["version"])
        tasks = row["tasks"]
        require(type(tasks) is list and len(tasks) <= len(caps))
        # Superseded inspections remain billed, ordered and owned by this goal.
        # 已替代的检查仍计入扣次，保留其顺序和目标归属。
        prior = row.get("superseded", [])
        if "superseded" in row:
            require(type(prior) is list and 0 < len(prior) <= len(base["tasks"])
                    and row["goal"] in ("guard", "survey"))
            if row["goal"] == "survey":
                require(tasks and number(tasks[0]) and tasks[0] <= len(base["tasks"])
                        and base["tasks"][tasks[0]-1]["status"] == "done")
        previous = tasks[0] if prior and row["goal"] == "survey" else 0
        revision = 0
        for n in prior:
            require(number(n) and previous < n <= len(base["tasks"]) and n not in seen)
            link, task = domain["bindings"][n-1], base["tasks"][n-1]
            require(link and link.get("goal") == i and link["actor"] == actor and link["epoch"] == row["epoch"]
                    and link["grant"] is not None and task["cap"] == "file.inspect"
                    and task["name"] == name and task["status"] == "done")
            previous = n
            require(revision < base["versions"][n-1] < version)
            revision = base["versions"][n-1]
            seen.add(n)
        status = "preview"
        last = 0
        for n, cap in zip(tasks, caps):
            require(number(n) and last < n <= len(base["tasks"]) and n not in seen and status != "uncertain")
            seen.add(n)
            last = n
            link = domain["bindings"][n-1]
            task = base["tasks"][n-1]
            require(link and link.get("goal") == i and link["actor"] == actor and link["epoch"] == row["epoch"]
                    and link["grant"] is not None and task["cap"] == cap)
            if cap != "memory.read":
                require(n > previous and task["name"] == name and base["versions"][n-1] == version)
            status = "uncertain" if task["status"] == "uncertain" else "paused"
        if len(tasks) == len(caps) and status == "paused":
            status = "done"
        require(row["status"] == status or
                status in ("preview", "paused") and row["status"] == "cancelled")
    require(seen == {n for n, link in enumerate(domain["bindings"], 1) if link and "goal" in link})


class Goals:
    def __init__(self, domain):
        self.d = domain
        self.rows = domain.domain.get("goals", [])
        self.active = set()
        self.queue = Queue()
        self.closed = False
        self.worker = Thread(target=self._work, daemon=True)
        self.worker.start()

    def close(self):
        with self.d.lock:
            self.closed = True
            self.queue.put(None)
        self.worker.join()

    def view(self, row):
        return dict(deepcopy(row), status="queued") if row["id"] in self.active else deepcopy(row)

    def _check(self, row, grants, *, single=False):
        d = self.d
        before = d.identity["clock"]
        try:
            domain_identity.observe(d.identity)
            name = row["name"]
            require(d.state["files"][name]["version"] == row["version"])
            remaining = row["caps"][len(row["tasks"]):]
            require(len(d.links) + len(remaining) <= 128)
            if "file.protect" in remaining:
                require(resource_registry.can_protect(d.state, name))
            goal_policy.check(d.identity, row["actor"], row["epoch"], name, row["version"],
                              remaining[:1] if single else remaining, grants,
                              watermark=d.identity)
        finally:
            if before != d.identity["clock"]:
                d._save()

    def propose_revision(self, row, version):
        row = deepcopy(row)
        d = self.d
        name = row["name"]
        if (not number(version) or version <= row["version"]
                or d.state["files"][name]["version"] != version
                or d.identity["agents"][row["actor"]]["epoch"] != row["epoch"]):
            return error()
        caps = goal_planner.compile_goal(row["goal"], name)
        if "file.protect" in caps and not resource_registry.can_protect(d.state, name):
            return error()
        # Only a goal-wide memory sample is independent of the document revision.
        # 仅目标级内存采样不依赖文档版本。
        keep = 1 if row["tasks"] and caps[0] == "memory.read" else 0
        if len(d.links) + len(caps) - keep > 128:
            return error()
        obsolete = row["tasks"][keep:]
        if obsolete:
            row.setdefault("superseded", []).extend(obsolete)
        row.update(version=version, caps=caps, tasks=row["tasks"][:keep],
                   status="paused" if keep else "preview")
        return ok(row)

    def _replan(self, row, version):
        proposal = self.propose_revision(row, version)
        if not proposal["ok"]:
            return proposal
        row.update(proposal["data"])
        self.d._save()
        return ok(self.view(row))

    def preview(self, actor, goal, name):
        """Stage a goal in the caller's transaction. / 在调用方事务内暂存目标。"""
        caps = goal_planner.compile_goal(goal, name)
        agents = self.d.identity["agents"]
        if type(actor) is not str or actor not in agents or name not in self.d.state["files"] or len(self.rows) >= 32:
            raise ValueError("invalid preview")
        row = dict(id=len(self.rows)+1, goal=goal, actor=actor, epoch=agents[actor]["epoch"],
                   name=name, version=self.d.state["files"][name]["version"], caps=caps, tasks=[], status="preview")
        self.rows.append(row)
        self.d.domain["goals"] = self.rows
        return row

    def command(self, req):
        op, n = req["op"], req.get("id")
        fields = req.keys() - {"op"}
        if self.closed:
            return error()
        if op == "goal.list" and not fields:
            return ok([self.view(row) for row in self.rows])
        if op == "goal.submit" and fields == {"actor", "goal", "name"}:
            try:
                row = self.preview(req["actor"], req["goal"], req["name"])
            except ValueError:
                return error()
            self.d._save()
            return ok(self.view(row))
        if not number(n) or n > len(self.rows):
            return error()
        row = self.rows[n-1]
        if op == "goal.show" and fields == {"id"}:
            return ok(self.view(row))
        if row["status"] not in ("preview", "paused"):
            return error()
        if op == "goal.cancel" and fields == {"id"}:
            row["status"] = "cancelled"
            self.active.discard(n)
            self.d._save()
            return ok(True)
        if n not in self.active:
            if op == "goal.replan" and fields == {"id", "version"}:
                return self._replan(row, req["version"])
            if op == "goal.step" and fields == {"id", "grant"}:
                if self._step(row, [req["grant"]], single=True):
                    return ok(self.view(row))
                return error()
        if op == "goal.start" and fields == {"id", "grants"} and n not in self.active:
            grants = deepcopy(req["grants"])
            try:
                self._check(row, grants)
            except ValueError:
                return error()
            self.active.add(n)
            self.queue.put((row, grants))
            return ok(self.view(row))
        return error()

    def _step(self, row, grants, *, single=False):
        d = self.d
        try:
            self._check(row, grants, single=single)
        except ValueError:
            return False
        done = [d.state["tasks"][n-1]["cap"] for n in row["tasks"]]
        cap = goal_planner.next_step(row["goal"], row["name"], done)
        name = "" if cap == "memory.read" else row["name"]
        reply = execute_granted(d, row["actor"], grants[0], cap, name, row["version"] if name else None, row)
        if reply == error():
            return False
        require(reply.get("ok") and reply["data"]["status"] == "done")
        return True

    def _work(self):
        while True:
            item = self.queue.get()
            if item is None:
                return
            row, grants = item
            for i in range(len(grants)):
                with self.d.lock:
                    if self.closed:
                        return
                    if self.d.stopped or row["id"] not in self.active or not self.d.core.healthy:
                        break
                    try:
                        if not self._step(row, grants[i:]):
                            break
                    except Exception:
                        self.d.stopped = True
                        break
            with self.d.lock:
                self.active.discard(row["id"])


def execute_granted(d, actor, gid, cap, name, version, row=None):
    """Caller holds the domain lock and validated the resource and task capacity."""
    n = len(d.links) + 1
    req = dict(op="task.run", id=n, grant=gid)

    def dispatch(peer, request):
        require(peer == actor and request == req)
        before = d.identity["clock"]
        try:
            domain_identity.consume(d.identity, gid, peer, cap, name, version)
        except ValueError:
            if before != d.identity["clock"]:
                d._save()
            return error()
        # No visible draft. The first commit binds intent, debit and goal.
        # 首次提交同时记录意图、扣次和目标，不暴露草稿。
        d.core.bind_task(n, peer)
        require(d.core.approve(n, cap))
        link = dict(actor=peer, epoch=d.identity["agents"][peer]["epoch"], grant=gid)
        if row is not None:
            link["goal"] = row["id"]
        d.links.append(link)
        d.state["versions"].append(version)
        d.state["tasks"].append(dict(id=n, cap=cap, name=name, status="approved", result=None))
        if row is not None:
            row["tasks"].append(n)
            row["status"] = "uncertain"

        def settle(value):
            goal_policy.verify_result(cap, value, len(d.state["files"][name]["text"]) if name else 0)
            if row is not None:
                row["status"] = "done" if len(row["tasks"]) == len(row["caps"]) else "paused"

        return d._apply(dict(op="task.run", id=n), False, settle=settle)

    reply = domain_peer.invoke(actor, req, dispatch)
    if reply.get("error") == "uncertain":
        d.stopped = True
    return reply
