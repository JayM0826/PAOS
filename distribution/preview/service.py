"""Full preview: one trusted local operator, no network, one writer.
Full 开发预览：单个可信本地操作员，离线，单写入者。
"""
from collections import deque
import json
import os
from pathlib import Path
import subprocess
import sys
import stat
from threading import Lock, Thread

from ..unified.agent_core import Runtime
from .broker import Broker
from .documents import put
from .packages import Store, QUOTA


def require(value):
    if not value:
        raise ValueError("denied")


def checked(runner, module):
    subprocess.run([runner, "--check", module], check=True, timeout=30,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, env={})


class Supervisor:
    def __init__(self, root, core, runner="/bin/paos-runner"):
        self.root, self.core, self.runner = root, core, runner
        self.lock = Lock()
        # Recover exactly our one interrupted staging file, never scan user data.
        # 只清理单一中断上传文件，不扫描用户数据。
        self.upload = root / ".upload"
        if os.path.lexists(self.upload):
            info = self.upload.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and info.st_uid == os.geteuid())
            self.upload.unlink()
        self.broker = Broker(root / "data")
        self.store = Store(root / "packages", validate=lambda p: checked(runner, p))
        self.active = {}
        self.recent = deque(maxlen=64)
        self.watches = {}
        self.serial = 0
        self.closed = False

    def _finish(self, job, proc, app, actor, token, data):
        try:
            try:
                raw, _ = proc.communicate(data, timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                raise
            require(proc.returncode == 0 and len(raw) <= 262144)
            result = raw.decode()
            with self.lock:
                require(not self.closed and job["status"] == "running")
                require(self.store.get(app["id"]) == app)
                self.broker.commit(app, actor, token, result)
                job.update(status="done", output=result)
        except Exception:
            with self.lock:
                if job["status"] == "running":
                    job["status"] = "failed"
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            with self.lock:
                self.active.pop(job["n"])
                self.recent.append({k: v for k, v in job.items() if k != "output"})
                if job["status"] != "done":
                    self.watches.pop(app["id"], None)

    def _launch(self, app, actor):
        require(not self.closed and len(self.active) < 4)
        name = app["id"]
        require(all(j["id"] != name for j, _, _ in self.active.values()))
        self.broker.authorize(app, actor)
        module = self.store.module(name)
        self.serial += 1
        n = self.serial
        snapshot = []

        def capture():
            snapshot.append(self.broker.snapshot(app, actor))
            return len(snapshot[0][1])

        size = self.core.app_snapshot(n, app["pin"], app["cap"], capture)
        require(snapshot and size == len(snapshot[0][1]))
        token, data = snapshot[0]
        job = dict(id=name, actor=actor, n=n, status="running", pin=app["pin"], bytes=size)
        proc = subprocess.Popen([self.runner, module], stdin=subprocess.PIPE, env={},
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            worker = Thread(target=self._finish, args=(job, proc, app, actor, token, data))
            self.active[n] = job, proc, worker
            worker.start()
        except BaseException:
            self.active.pop(n, None)
            proc.kill()
            proc.communicate()
            raise
        return job, worker

    def _stop(self, n):
        require(n in self.active)
        job, proc, _ = self.active[n]
        require(job["status"] == "running")
        job["status"] = "canceled"
        proc.kill()

    def close(self):
        with self.lock:
            self.closed = True
            workers = []
            for n, (job, _, worker) in self.active.items():
                workers.append(worker)
                if job["status"] == "running":
                    self._stop(n)
        for worker in workers:
            worker.join()

    def _tasks(self):
        return list(self.recent) + [{k: v for k, v in j.items() if k != "output"}
                                    for j, _, _ in self.active.values()]

    def _catalog(self):
        # Rebuild under the launch lock so upgrades cannot leave stale bindings.
        # 在启动锁内按当前安装清单重新索引，避免升级后沿用旧绑定。
        apps = self.store.list()
        catalog = {app["tool"]: app for app in apps}
        require(len(catalog) == len(apps))
        return catalog

    def handle(self, args, payload=None):
        with self.lock:
            require(not self.closed)
            match args:
                case ["list"]:
                    return self.store.list()
                case ["tools"]:
                    catalog = self._catalog()
                    return [{k: catalog[tool][k] for k in ("id", "tool", "cap", "pin")}
                            for tool in sorted(catalog)]
                case ["tasks"]:
                    return self._tasks()
                case ["task", number]:
                    return next(row for row in self._tasks() if row["n"] == int(number))
                case ["cancel", number]:
                    self._stop(int(number))
                    return True
                case ["install" | "update", pin, _]:
                    require(not self.active)
                    # An indeterminate publish must not resurrect grants.
                    # 即使发布结果不确定，旧授权也不可复用。
                    for old in self.store.list():
                        self.broker.invalidate(old["id"])
                    self.watches.clear()
                    return self.store.install(payload, pin)
                case ["rollback" | "uninstall", name]:
                    require(not self.active)
                    self.broker.invalidate(name)
                    self.watches.pop(name, None)
                    return getattr(self.store, args[0])(name)
                case ["put", scope, name, _]:
                    if put(self.broker.root, scope, name, payload):
                        self.broker.record_event("put")
                    events = []
                    for key in tuple(self.watches):
                        if self.watches[key] != scope:
                            continue
                        try:
                            app = self.store.get(key)
                            if self.broker.changed(app, "owner"):
                                events.append(self._launch(app, "owner")[0]["n"])
                        except (ValueError, OSError, subprocess.SubprocessError):
                            self.watches.pop(key, None)
                            events.append("stopped")
                    return events
                case ["grant", name, actor, scope, ttl]:
                    app = self.store.get(name)
                    try:
                        self.broker.grant(app, actor, scope, int(ttl))
                    except FileNotFoundError as exc:
                        raise ValueError("missing scope") from exc
                    if actor == "owner":
                        self.watches.pop(name, None)
                    return True
                case ["revoke", name, actor]:
                    self.broker.revoke(self.store.get(name), actor)
                    if actor == "owner":
                        self.watches.pop(name, None)
                    return True
                case ["logs" | "history", name]:
                    return self.broker.history(self.store.get(name))
                case ["forget", name]:
                    self.watches.pop(name, None)
                    self.broker.forget(self.store.get(name))
                    return True
                case ["watch", name]:
                    app = self.store.get(name)
                    require(app["cap"] == "documents.read")
                    self.watches[name] = self.broker.watch_scope(app)
                    return True
                case ["unwatch", name]:
                    self.watches.pop(name, None)
                    return True
                case ["run" | "start", name]:
                    job, thread = self._launch(self.store.get(name), "owner")
                    if args[0] == "start":
                        return job["n"]
                case ["dispatch", tool, pin]:
                    # Check the selected package under the launch lock. / 在启动锁内核对所选包。
                    catalog = self._catalog()
                    require(tool in catalog and catalog[tool]["pin"] == pin)
                    return self._launch(catalog[tool], "ai")[0]["n"]
                case ["invoke" | "call", tool] | ["call", tool, _]:
                    catalog = self._catalog()
                    require(tool in catalog and (len(args) == 2 or catalog[tool]["pin"] == args[2]))
                    job, thread = self._launch(catalog[tool], "ai")
                case _:
                    raise ValueError
        thread.join()
        require(job["status"] == "done")
        return job["output"]


def transfer(service, stream, args):
    if args[0] not in ("put", "install", "update"):
        return service.handle(args)
    size = int(args[-1])
    if size < 0 or size > (524288 if args[0] == "put" else QUOTA):
        raise EOFError
    path = service.upload
    with path.open("xb") as f:
        try:
            while size:
                block = stream.read(min(size, 65536))
                if not block:
                    raise EOFError
                f.write(block)
                size -= len(block)
            f.flush()
            return service.handle(args, path.read_bytes() if args[0] == "put" else path)
        finally:
            path.unlink(missing_ok=True)


def send(stream, raw):
    block = memoryview(raw)
    while block:
        n = stream.write(block)
        if not n:
            raise EOFError
        block = block[n:]


def serve(service, stream):
    send(stream, b"READY\n")
    while True:
        line = stream.readline(4098)
        if not line:
            return
        if not line.endswith(b"\n") or len(line) > 4097:
            raise EOFError
        args = json.loads(line)
        require(type(args) is list and args and all(type(x) is str for x in args))
        try:
            data = "bye" if args == ["quit"] else transfer(service, stream, args)
            reply = dict(ok=True, data=data)
        except (ValueError, StopIteration, subprocess.SubprocessError):
            reply = dict(ok=False, error="denied")
        raw = json.dumps(reply, ensure_ascii=False, separators=(",", ":")).encode()
        if len(raw) > 2**21 - 1:
            raw = b'{"ok":false,"error":"response limit"}'
        send(stream, raw + b"\n")
        if args == ["quit"]:
            return


if __name__ == "__main__":
    os.umask(0o077)
    root = Path("/persist/apps")
    with Runtime("/state") as engine, open(sys.argv[1], "r+b", buffering=0) as port:
        supervisor = Supervisor(root, engine)
        try:
            serve(supervisor, port)
        finally:
            supervisor.close()
