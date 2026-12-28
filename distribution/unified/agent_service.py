"""Full offline delegation supervisor. / Full 离线委托服务。
Single trusted local owner, one fixed Agent. No external RPC or custom code.
单一本机可信所有者和一个固定代理，不接入外部请求或自定义代码。
"""
import re
import sys
from threading import RLock

from . import agent_channel, agent_cli, agent_core, agent_store
from ..standalone.guest import memory


def ok(data):
    return dict(ok=True, data=data)


def error(code="denied"):
    return dict(ok=False, error=code)


def valid_name(s):
    return type(s) is str and bool(re.fullmatch("[a-z][a-z0-9]{0,11}", s))


def valid_text(s):
    return type(s) is str and bool(re.fullmatch("[ -~]{1,80}", s))


def number(n):
    return type(n) is int and 1 <= n < 2**63


def reading(cap, result):
    if cap == "file.protect":
        return type(result) is int and result == 1
    return type(result) is int and (0 <= result < 2**63 if cap == "memory.read" else 1 <= result <= 80)


def validate(state):
    if state.keys() != {"schema", "files", "tasks", "versions", "protected"} or state["schema"] != "agent.2":
        raise ValueError("bad agent schema")
    files, tasks, versions = state["files"], state["tasks"], state["versions"]
    if (type(files) is not dict or len(files) > 32 or type(tasks) is not list
            or type(versions) is not list or len(tasks) != len(versions) or len(tasks) > 128):
        raise ValueError("bad collection")
    for name, item in files.items():
        if (not valid_name(name) or type(item) is not dict or item.keys() != {"version", "text"}
                or not number(item["version"]) or not valid_text(item["text"])):
            raise ValueError("bad file")
    protected = state["protected"]
    if (type(protected) is not list or len(protected) > len(files)
            or any(not valid_name(k) or k not in files for k in protected)
            or len(set(protected)) != len(protected)):
        raise ValueError("bad protected files")
    locked = set(protected)
    pending = set()
    for n, (task, version) in enumerate(zip(tasks, versions), 1):
        if (type(task) is not dict or task.keys() != {"id", "cap", "name", "status", "result"}
                or not number(task["id"]) or task["id"] != n):
            raise ValueError("bad task")
        status, result = task["status"], task["result"]
        if (status not in ("draft", "approved", "revoked", "uncertain", "done")
                or not (reading(task["cap"], result) if status == "done" else result is None)):
            raise ValueError("bad settlement")
        name = task["name"]
        if task["cap"] in ("file.inspect", "file.protect"):
            if (not valid_name(name) or name not in files or not number(version)
                    or version > files[name]["version"]
                    or status in ("draft", "approved") and version != files[name]["version"]
                    or task["cap"] == "file.inspect" and status == "done" and version == files[name]["version"]
                    and result != len(files[name]["text"])):
                raise ValueError("bad version")
            if task["cap"] == "file.protect":
                if status == "done" and version == files[name]["version"]:
                    locked.discard(name)
                if status in ("approved", "draft"):
                    if name in protected or name in pending:
                        raise ValueError("duplicate lock request")
                    pending.add(name)
        elif task["cap"] != "memory.read" or name != "" or version is not None:
            raise ValueError("bad capability")
    if locked:
        raise ValueError("missing lock receipt")


class Service:
    def __init__(self, store, runtime):
        self.store, self.core = store, runtime
        self.lock = RLock()
        self.stopped = False
        self.state = store.load() or dict(schema="agent.2", tasks=[], files={}, versions=[], protected=[])
        validate(self.state)
        # Rebind outstanding permissions only after validating the complete volume.
        # 先核验整卷，再向本次常驻核心投影未消费的授权。
        for task in self.state["tasks"]:
            if task["status"] == "approved" and not runtime.approve(task["id"], task["cap"]):
                raise ValueError("cannot restore grant")

    def _save(self):
        self.stopped = True
        validate(self.state)
        self.store.save(self.state)
        self.stopped = False

    def user(self, request):
        if type(request) is not dict or type(request.get("op")) is not str:
            return error("invalid")
        if request == {"op": "desktop"}:
            from .agent_desktop import desktop
            return ok(True) if desktop(self.user) else error("unavailable")
        if request.get("op") in ("task.create", "task.run"):
            return self.agent(request)
        fields = {"op"}
        if request["op"] == "file.put":
            fields.update(("name", "text"))
        if request["op"] == "file.unprotect":
            fields.add("name")
        if request["op"] in ("task.show", "task.approve", "task.revoke", "task.receipt"):
            fields.add("id")
        if request.keys() != fields:
            return error("invalid")
        return self._dispatch(request, owner=True)

    def agent(self, request):
        return agent_channel.run_agent(self._dispatch, request)

    def _dispatch(self, request, *, owner=False):
        with self.lock:
            if self.stopped or not self.core.healthy:
                return error("unavailable")
            try:
                return self._apply(request, owner)
            except Exception:
                self.stopped = True
                return error("uncertain")

    def _apply(self, req, owner, *, settle=None):
        tasks, files = self.state["tasks"], self.state["files"]
        protected = self.state["protected"]
        op = req["op"]
        if op == "system.status":
            return ok(dict(core="ready", tasks=len(tasks)))
        if op == "service.list":
            return ok([dict(cap=cap, version=1, scope=scope, unit=unit,
                            effect="protect" if cap == "file.protect" else "read",
                            approval="once", outbound=False, input=argument)
                       for cap, scope, unit, argument in (
                           ("file.inspect", "file-version", "bytes", "name"),
                           ("file.protect", "file-version", "locked", "name"),
                           ("memory.read", "available", "MiB", None))])
        if op == "file.list":
            return ok(sorted(files)) if owner else error()
        if op == "file.protected" and owner:
            return ok(sorted(protected))
        if op == "file.unprotect" and owner and req["name"] in protected:
            protected.remove(req["name"])
            self._save()
            return ok(True)
        if op == "file.put" and owner:
            name, text = req["name"], req["text"]
            if name in protected:
                return error()
            if not valid_name(name) or not valid_text(text):
                return error("invalid")
            if name not in files and len(files) >= 32:
                return error("full")
            version = files.get(name, {}).get("version", 0) + 1
            for task in tasks:
                if task["name"] == name and task["status"] in ("draft", "approved"):
                    self._revoke(task)
            files[name] = dict(text=text, version=version)
            self._save()
            return ok(dict(name=name, version=version))
        if op == "task.list":
            return ok([dict(t) for t in tasks])
        if op == "task.create":
            cap, name = req["cap"], req.get("name", "")
            if len(tasks) >= 128:
                return error("full")
            if cap in ("file.inspect", "file.protect") and name not in files:
                return error()
            if cap == "file.protect" and (name in protected or any(
                    t["cap"] == cap and t["name"] == name and t["status"] in ("approved", "draft")
                    for t in tasks)):
                return error()
            task = dict(id=len(tasks)+1, cap=cap, name=name, status="draft", result=None)
            tasks.append(task)
            self.state["versions"].append(files[name]["version"] if name else None)
            self._save()
            return ok(dict(task))
        n = req.get("id")
        if not number(n) or n > len(tasks):
            return error()
        task = tasks[n-1]
        cap, status, name = task["cap"], task["status"], task["name"]
        if op == "task.show" or (op == "task.receipt" and status == "done"):
            return ok(dict(task))
        if owner and op == "task.revoke" and status in ("draft", "approved"):
            self._revoke(task)
        elif owner and op == "task.approve" and status == "draft":
            if not self.core.approve(n, cap):
                self.stopped = True
                return error("unavailable")
            task["status"] = "approved"
        elif not owner and op == "task.run" and status == "approved":
            # Persist intent before Core admission. Only publish a lock with its receipt.
            # Core 准入前先记录未决，写保护与回执同时发布。
            task["status"] = "uncertain"
            self._save()

            def read():
                if cap == "memory.read":
                    return memory()[1]
                if files[name]["version"] != self.state["versions"][n-1]:
                    raise ValueError("version changed")
                if cap == "file.protect":
                    return 1
                return len(files[name]["text"].encode("ascii"))

            result = self.core.execute(n, cap, read)
            if not reading(cap, result):
                self.stopped = True
                return error("uncertain")
            if settle is not None:
                settle(result)
            task.update(status="done", result=result)
            if cap == "file.protect":
                protected.append(name)
        else:
            return error()
        self._save()
        return ok(dict(task))

    def _revoke(self, task):
        if task["status"] == "approved" and not self.core.revoke(task["id"], task["cap"]):
            raise ValueError("revocation failed")
        task["status"] = "revoked"


def main():
    with agent_store.Store("/dev/vda") as store, agent_core.Runtime("/state/session") as runtime:
        from .domain_service import Domain
        legacy = (store.load() or {}).get("schema") == "agent.2"
        service = Service(store, runtime) if legacy else Domain(store, runtime)
        try:
            print("PAOS CONSOLE READY", flush=True)
            agent_cli.console(service.user, sys.stdin, sys.stdout, domain=not legacy)
        finally:
            if not legacy:
                service.close()


if __name__ == "__main__":
    main()
