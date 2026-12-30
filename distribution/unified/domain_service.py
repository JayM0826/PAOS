"""One serialized domain writer. / 本地统一卷的唯一串行写入者。"""
from threading import Condition, RLock, Thread

from . import agent_service, domain_identity as ids, domain_peer, domain_migrate
from .agent_service import error, number, ok
from .domain_jobs import Jobs
from . import package_service, goal_service, resource_registry, plan_service, resource_status, event_memory


def new_state():
    return dict(schema="domain.1", identity=ids.new(), bindings=[], legacy=None,
                base=dict(schema="agent.2", tasks=[], versions=[], protected=[], files={}))


def require(value):
    if not value:
        raise ValueError("invalid local domain")


def validate(state):
    require(type(state) is dict and state.keys() - {"packages", "goals", "memories"} == {"schema", "identity", "bindings", "legacy", "base"}
            and state["schema"] == "domain.1")
    identity, base, links, old = (state[k] for k in ("identity", "base", "bindings", "legacy"))
    ids.validate(identity)
    agent_service.validate(base)
    if "packages" in state:
        package_service.validate(state["packages"], base["files"])
    domain_migrate.validate_legacy(old)
    archive = old["snapshot"] if old and old["source"] == "agent.2" else {"tasks": []}
    require(type(links) is list and len(links) == len(base["tasks"]) >= len(archive["tasks"]))
    grants = identity["grants"]
    counts = [0] * len(grants)
    for g in grants:
        if g["name"]:
            require(g["name"] in base["files"] and g["version"] <= base["files"][g["name"]]["version"])
    for i, (task, version, link) in enumerate(zip(base["tasks"], base["versions"], links)):
        if i < len(archive["tasks"]):
            prior = dict(archive["tasks"][i])
            if prior["status"] in ("draft", "approved"):
                prior["status"] = "revoked"
            require(link is None and prior == task and version == archive["versions"][i])
            continue
        require(type(link) is dict and link.keys() - {"goal"} == {"actor", "epoch", "grant"})
        if "goal" in link:
            require("goals" in state and number(link["goal"]))
        actor, epoch, gid = link["actor"], link["epoch"], link["grant"]
        require(type(actor) is str and actor in identity["agents"] and number(epoch))
        current = identity["agents"][actor]["epoch"]
        require(epoch <= current and (epoch == current or task["status"] not in ("approved", "draft")))
        if gid is not None:
            require(number(gid) and gid <= len(grants) and task["status"] in ("uncertain", "done"))
            g = grants[gid-1]
            require((actor, epoch, task["cap"], task["name"], version) ==
                    (g["actor"], g["epoch"], g["cap"], g["name"], g["version"]))
            counts[gid-1] += 1
    if "goals" in state:
        goal_service.validate(state)
    if "memories" in state:
        event_memory.validate(state)
    require(counts == [g["uses"] - g["remaining"] for g in grants])


class Domain(agent_service.Service):
    def __init__(self, store, runtime):
        self.store, self.core, self.lock = store, runtime, RLock()
        self.stopped = False
        saved = store.load()
        self.domain = saved or new_state()
        validate(self.domain)
        self.state = self.domain["base"]
        self.identity = self.domain["identity"]
        self.links = self.domain["bindings"]
        if not saved:
            self._save()
        for actor in self.identity["agents"]:
            self._bind(actor)
        for task, link in zip(self.state["tasks"], self.links):
            if task["status"] in ("approved", "draft"):
                runtime.bind_task(task["id"], link["actor"])
                if task["status"] == "approved":
                    require(runtime.approve(task["id"], task["cap"]))
        self.packages = package_service.Packages(self)
        self.jobs = Jobs(self.as_agent)
        try:
            self.plans = plan_service.Plans(self)
            self.goals = goal_service.Goals(self)
            self.memory = event_memory.Memory(self)
            # Resident timed observation under the same writer lock. / 同一写锁下的常驻定时观测。
            self._cond = Condition(self.lock)
            self._timer = Thread(target=self._observe, name="paos-observe", daemon=True)
            self._timer.start()
        except BaseException:
            self.stopped = True
            if hasattr(self, "goals"):
                self.goals.close()
            self.jobs.close()
            raise

    def _wake(self):
        """Re-evaluate due times after a schedule change. Caller holds the lock.
        / 时间表变化后重算到期时刻，调用方持有锁。"""
        self._cond.notify_all()

    def _observe(self):
        """Wait for due times instead of polling. One observation per due row;
        a missed period collapses into one sample and a clock rollback waits.
        / 等待到期而非轮询。每条到期规则只观测一次；错过周期合并为一次采样，时钟回拨先等待。"""
        while True:
            with self._cond:
                if self.stopped:
                    return
                try:
                    due = self.memory.next_due()
                    if due is None:
                        self._cond.wait()
                        continue
                    try:
                        now = ids._now()
                    except (ValueError, OverflowError, OSError):
                        self._cond.wait(1)
                        continue
                    if now < self.identity["clock"]:
                        # A positive deadline can also be overdue after rollback.
                        # 时钟回拨后，已过期的非零截止时间同样需要退避。
                        self._cond.wait(1)
                        continue
                    if due > now:
                        self._cond.wait(due - now)
                        continue
                    self.memory.tick()
                    # The clock may have changed again inside tick().
                    # tick 内时钟仍可能变化，未推进则等待。
                    if not self.stopped and self.memory.next_due() == due:
                        self._cond.wait(1)
                except Exception:
                    # Fail closed like the operator path. / 与操作员路径一致，失败即停。
                    self.stopped = True
                    return

    def _commit_file(self, name):
        self.memory.edited(name)

    def close(self):
        with self._cond:
            self.stopped = True
            self._cond.notify_all()
        self._timer.join()
        self.goals.close()
        self.jobs.close()

    def _bind(self, actor):
        item = self.identity["agents"][actor]
        self.core.bind_actor(actor, item["id"], item["epoch"])

    def _save(self):
        self.stopped = True
        if len(self.links) < len(self.state["tasks"]):
            actor = self._creating
            self.links.append(dict(actor=actor, epoch=self.identity["agents"][actor]["epoch"], grant=None))
            self.core.bind_task(len(self.links), actor)
        validate(self.domain)
        self.store.save(self.domain)
        self.stopped = False

    def agent(self, request):
        return self.as_agent("alpha", request)

    def as_agent(self, actor, request):
        with self.lock:
            if type(actor) is not str or actor not in self.identity["agents"]:
                return error()
            epoch = self.identity["agents"][actor]["epoch"]

        def receive(peer, operation):
            with self.lock:
                if peer != actor or epoch != self.identity["agents"][actor]["epoch"]:
                    return error()
                return self._dispatch(operation, actor=actor)

        return domain_peer.invoke(actor, request, receive)

    def _belongs(self, n, actor):
        if not number(n) or n > len(self.links):
            return False
        link = self.links[n-1]
        return (link is not None and link["actor"] == actor
                and link["epoch"] == self.identity["agents"][actor]["epoch"])

    def _run(self, actor, req):
        op, n = req["op"], req.get("id")
        if op == "task.create":
            self._creating = actor
        elif op != "service.list" and not self._belongs(n, actor):
            return error()
        if op == "task.run" and "grant" in req:
            task = self.state["tasks"][n-1]
            if task["status"] != "draft":
                return error()
            before = self.identity["clock"]
            try:
                ids.consume(self.identity, req["grant"], actor, task["cap"], task["name"],
                            self.state["versions"][n-1])
            except ValueError:
                if before != self.identity["clock"]:
                    self._save()
                return error()
            # No persisted intermediate approval. Debit and intent share one commit.
            # 不落盘中间批准状态。扣次和未决意图同时提交。
            require(self.core.approve(n, task["cap"]))
            task["status"] = "approved"
            self.links[n-1]["grant"] = req["grant"]
        return super()._apply(req, False)

    def user(self, request):
        if type(request) is not dict or type(request.get("op")) is not str:
            return error("invalid")
        op = request["op"]
        if op == "agent.request" and request.keys() == {"op", "actor", "request"}:
            return self.as_agent(request["actor"], request["request"])
        if op.startswith(("memory.", "plan.", "resource.", "goal.", "pkg.", "grant.", "job.", "legacy.", "identity.")) or op == "task.access":
            return self._dispatch(request, owner=True)
        if op == "desktop":
            with self.lock:
                if self.stopped or any(link and link["actor"] != "alpha" for link in self.links):
                    return error()
        return super().user(request)

    def _dispatch(self, request, *, owner=False, actor=None):
        with self.lock:
            if self.stopped or not self.core.healthy:
                return error("unavailable")
            try:
                if owner:
                    return self._operator(request)
                return self._run(actor, request) if actor in ("alpha", "beta") else error()
            except Exception:
                self.stopped = True
                return error("uncertain")

    def _operator(self, req):
        op, actor, n = req["op"], req.get("actor"), req.get("id")
        # A cancellation holding the writer lock wins over an unrecorded due tick.
        # 停止指令先取得写锁时，不再补记到期观测。
        if op not in ("memory.stop", "memory.pause", "memory.forget", "identity.rotate"):
            self.memory.tick()
        fields = req.keys() - {"op"}
        if op.startswith("memory."):
            return self.memory.command(req)
        if op.startswith("plan."):
            return self.plans.command(req)
        if op == "resource.status" and fields == {"kind"}:
            try:
                return ok(resource_status.snapshot(req["kind"]))
            except ValueError:
                return error()
        if op == "resource.list" and not fields:
            return ok(resource_registry.discover(self.state))
        if op == "resource.grant" and fields == {"actor", "cap", "name", "version", "uses", "seconds"}:
            if not resource_registry.available(self.state, req["cap"], req["name"], req["version"]):
                return error()
            issue = dict(req, op="grant.issue")
            del issue["version"]
            return self._operator(issue)
        if op == "resource.call" and fields == {"actor", "grant"}:
            gid = req["grant"]
            grants = self.identity["grants"]
            if not number(gid) or gid > len(grants) or len(self.links) >= 128:
                return error()
            g = grants[gid-1]
            if (type(actor) is not str or actor != g["actor"] or not resource_registry.available(
                    self.state, g["cap"], g["name"], g["version"] or 0)):
                return error()
            return goal_service.execute_granted(self, actor, gid, g["cap"], g["name"], g["version"])
        if op.startswith("resource."):
            return error()
        if op.startswith("goal."):
            return self.goals.command(req)
        if op.startswith("pkg."):
            return self.packages.command(req)
        if op == "identity.list" and not fields:
            snapshot = ids.info(self.identity)
            return ok(dict(owner=snapshot["owner"], agents=snapshot["agents"]))
        if op == "grant.list" and not fields:
            return ok(ids.info(self.identity)["grants"])
        if op == "legacy.status" and not fields:
            return ok(domain_migrate.summary(self.domain["legacy"]))
        if op == "task.access" and fields == {"id"} and number(n) and n <= len(self.links):
            link = self.links[n-1]
            return ok(dict(actor=link["actor"], epoch=link["epoch"], grant=link["grant"],
                               version=self.state["versions"][n-1])) if link else error()
        if op == "job.list" and not fields:
            return ok(self.jobs.list())
        if not op.startswith(("grant.", "job.", "legacy.", "identity.")):
            return super()._apply(req, True)
        before = self.identity["clock"]
        try:
            if op == "job.submit" and fields in ({"actor", "id"}, {"actor", "id", "grant"}):
                if not self._belongs(n, actor):
                    return error()
                return ok(dict(id=self.jobs.submit(actor, n, req.get("grant"))))
            if op == "job.cancel" and fields == {"id"}:
                return ok(True) if self.jobs.cancel(n) else error()
            if op == "grant.issue" and fields - {"name"} == {"actor", "cap", "uses", "seconds"}:
                name = req.get("name", "")
                if type(name) is not str:
                    return error()
                version = self.state["files"].get(name, {}).get("version")
                gid = ids.grant(self.identity, actor, req["cap"], name, version, req["uses"], req["seconds"])
                result = dict(id=gid)
            elif op == "grant.revoke" and fields == {"id"}:
                ids.revoke(self.identity, n)
                self.memory.disarm(n)
                result = True
            elif op == "identity.rotate" and fields == {"actor"}:
                ids.rotate(self.identity, actor)
                self.memory.rotate(actor)
                result = True
            else:
                return error()
        except (ValueError, OverflowError):
            if before != self.identity["clock"]:
                self._save()
            return error()
        if op == "identity.rotate":
            for task, link in zip(self.state["tasks"], self.links):
                if link and link["actor"] == actor and task["status"] in ("draft", "approved"):
                    self._revoke(task)
            self._bind(actor)
        self._save()
        return ok(result)
