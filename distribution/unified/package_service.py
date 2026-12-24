"""Full operator package transactions. / Full 操作员软件包事务。

Only the caller holding the domain writer lock invokes this service. The app
gets one integer, never the authority object or a host callback.
仅在域写锁内调用。应用只接收一个整数，无法接触授权对象或宿主回调。
"""
from hashlib import sha256
import json
import re

from . import package_store as store, wasm_app
from .agent_service import error, number, ok, reading, valid_name
from ..standalone.guest import memory

MAX_RUNS = 128
PIN = re.compile("[0-9a-f]{64}")


def require(condition):
    if not condition:
        raise ValueError("invalid app state")


def digest(value):
    return type(value) is str and PIN.fullmatch(value) is not None


def receipt_digest(row):
    # Cover even retired pins and outputs without rerunning the module on boot.
    # 卸载后仍能校验记录，重启时不再次运行模块。仅检测不一致，不认证来源。
    return sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate(packages, files):
    require(type(packages) is dict and packages.keys() == {"registry", "history", "checksums"})
    registry, history = packages["registry"], packages["history"]
    store.validate(registry)
    require(type(history) is list and len(history) <= MAX_RUNS)
    checksums = packages["checksums"]
    require(type(checksums) is list and len(checksums) == len(history))
    seen = {}
    for n, row in enumerate(history, 1):
        require(type(row) is dict and row.keys() == {
            "n", "id", "version", "pin", "cap", "name", "revision", "status", "reading", "result"})
        require(checksums[n-1] == receipt_digest(row))
        app, version, pin = row["id"], row["version"], row["pin"]
        require(number(row["n"]) and n == row["n"] and type(app) is str and app in registry
                and digest(pin) and number(version))
        entry = registry[app]
        last, prior = seen.get(app, (0, None))
        require(last <= version <= entry["version"] and (last != version or prior == pin))
        seen[app] = version, pin
        if version == entry["version"] and entry["pin"] is not None:
            require(pin == entry["pin"])
        cap, name, rev = row["cap"], row["name"], row["revision"]
        require(cap == entry["cap"] and cap in ("memory.read", "file.inspect"))
        if cap == "file.inspect":
            require(valid_name(name) and name in files and number(rev) and rev <= files[name]["version"])
        else:
            require(name == "" and rev is None)
        raw, result = row["reading"], row["result"]
        if row["status"] == "uncertain":
            require(raw is None and result is None)
        else:
            require(row["status"] == "done" and reading(cap, raw) and raw < 2**31
                    and type(result) is int and 0 <= result < 2**32)
            if name and rev == files[name]["version"]:
                require(raw == len(files[name]["text"]))


class Packages:
    def __init__(self, service):
        self.service = service
        self.data = service.domain.get("packages", dict(registry=store.new(), history=[], checksums=[]))
        self.pending = None

    def _save(self):
        self.service.domain["packages"] = self.data
        self.service._save()

    def command(self, req):
        op = req["op"]
        keys = req.keys() - {"op"}
        registry, history = self.data["registry"], self.data["history"]
        pin, app = req.get("pin"), req.get("id")
        if op == "pkg.list" and not keys:
            return ok(store.list_apps(registry))
        if op == "pkg.history" and not keys:
            return ok([dict(row) for row in history[-16:]])
        if op == "pkg.history" and keys == {"n"}:
            n = req["n"]
            return ok(dict(history[n-1])) if number(n) and n <= len(history) else error()
        if op == "pkg.abort" and not keys:
            self.pending = None
            return ok(True)
        if op == "pkg.begin" and keys == {"pin"} and digest(pin) and self.pending is None:
            self.pending = pin, b""
            return ok(True)
        if self.pending is not None:
            expected, content = self.pending
            self.pending = None
            if op == "pkg.chunk" and keys == {"hex"}:
                part = req["hex"]
                if type(part) is str and re.fullmatch("(?:[0-9a-f]{2}){1,48}", part):
                    content += bytes.fromhex(part)
                    if len(content) <= store.MAX_BYTES:
                        self.pending = expected, content
                        return ok(True)
                return error()
            if op != "pkg.commit" or keys:
                return error()
            try:
                info = store.install(registry, content, expected)
            except ValueError:
                return error()
            self._save()
            return ok(info)
        if type(app) is not str or not digest(pin):
            return error()
        if op == "pkg.remove" and keys == {"id", "pin"}:
            try:
                store.remove(registry, app, pin)
            except ValueError:
                return error()
            self._save()
            return ok(True)
        if op != "pkg.run" or len(history) >= MAX_RUNS:
            return error()
        try:
            manifest = store.resolve(registry, app, pin)
        except ValueError:
            return error()
        cap = manifest["cap"]
        name, revision = "", None
        if cap == "file.inspect":
            name = req.get("name")
            files = self.service.state["files"]
            if keys != {"id", "pin", "name"} or not valid_name(name) or name not in files:
                return error()
            revision = files[name]["version"]
        elif cap != "memory.read" or keys != {"id", "pin"}:
            return error()
        n = len(history) + 1
        row = dict(n=n, id=app, version=manifest["version"], pin=pin, cap=cap, name=name,
                   revision=revision, status="uncertain", reading=None, result=None)
        history.append(row)
        self.data["checksums"].append(receipt_digest(row))
        self._save()

        def read():
            if cap == "memory.read":
                return memory()[1]
            require(files[name]["version"] == revision)
            return len(files[name]["text"].encode("ascii"))

        # The single owner command approves only this pin, source and invocation.
        # 本次操作员指令仅批准该摘要、资源及调用。Core 回执和应用输出分列。
        value = self.service.core.app_read(n, pin, cap, read)
        require(reading(cap, value) and value < 2**31)
        code = bytes.fromhex(manifest["wasm"])
        result = wasm_app.execute(code, value) if code else value
        row.update(status="done", reading=value, result=result)
        self.data["checksums"][-1] = receipt_digest(row)
        self._save()
        return ok(dict(row))
