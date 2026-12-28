"""Session-local proposals. Only the domain writer may authorize a task.
会话提案只供核对，执行仍需域写入者校验独立授权。
"""
from copy import deepcopy

from .agent_service import error, number, ok, valid_name, valid_text
from .resource_registry import available, discover


_CAPS = {"inspect": "file.inspect", "protect": "file.protect", "memory": "memory.read"}


class Plans:
    def __init__(self, domain):
        self.domain = domain
        self.rows = []

    def _ask(self, actor, name, text):
        d = self.domain
        agents = d.identity["agents"]
        if (len(self.rows) >= 32 or type(actor) is not str or actor not in agents
                or type(name) is not str or (name and not valid_name(name))
                or not valid_text(text) or not text.strip()):
            return error()
        resources = {r["cap"]: r["version"] for r in discover(d.state) if r["name"] == name}
        tools = [label for label, cap in _CAPS.items() if cap in resources]
        if not tools:
            return error()
        row = dict(id=len(self.rows)+1, actor=actor, epoch=agents[actor]["epoch"],
                   name=name, version=resources[_CAPS[tools[0]]], text=text, tools=tools,
                   status="preview", label=None, task=None)
        self.rows.append(row)
        return ok(deepcopy(row))

    def _run(self, row, gid):
        d = self.domain
        grants = d.identity["grants"]
        if row["status"] != "selected" or not number(gid) or gid > len(grants):
            return error()
        grant = grants[gid-1]
        actor, name, version = row["actor"], row["name"], row["version"]
        cap = _CAPS[row["label"]]
        # Match every dimension before resource.call derives its action from the grant.
        # 根据授权派发前核对全部作用域，防止借用其他授权改变动作。
        if (d.identity["agents"][actor]["epoch"] != row["epoch"]
                or any(grant[k] != row[k] for k in ("actor", "epoch", "name"))
                or grant["cap"] != cap or grant["version"] != (version if name else None)
                or not available(d.state, cap, name, version)):
            return error()
        reply = d._operator(dict(op="resource.call", actor=actor, grant=gid))
        if reply["ok"]:
            row.update(status="done", task=reply["data"]["id"])
        elif reply.get("error") == "uncertain":
            row["status"] = "uncertain"
        return reply

    def command(self, req):
        """Caller holds the domain lock across selection, validation and dispatch."""
        op, fields, n = req["op"], req.keys() - {"op"}, req.get("id")
        if op == "plan.ask" and fields == {"actor", "name", "text"}:
            return self._ask(req["actor"], req["name"], req["text"])
        if not number(n) or n > len(self.rows):
            return error()
        row = self.rows[n-1]
        if op == "plan.show" and fields == {"id"}:
            return ok(deepcopy(row))
        if op == "plan.run" and fields == {"id", "grant"}:
            return self._run(row, req["grant"])
        if op == "plan.cancel" and fields == {"id"} and row["status"] in ("preview", "selected"):
            row["status"] = "cancelled"
        elif op == "plan.select" and fields == {"id", "label"} and row["status"] == "preview":
            label = req["label"]
            if type(label) is not str or label not in [*row["tools"], "unsupported"]:
                return error()
            row.update(label=label, status="unsupported" if label == "unsupported" else "selected")
        else:
            return error()
        return ok(deepcopy(row))
