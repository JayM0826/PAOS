"""One operator, one outstanding plan. / 单操作员、单计划。"""
if __package__:
    from .live import split
    from .planner import plan
else:
    from live import split
    from planner import plan


class Controller:
    def __init__(self, vm, choose=None):
        self.vm, self.choose = vm, choose
        self.pending = []
        self.active = None
        self.closed = False

    def _query(self, *args):
        reply = self.vm.call(*args)
        if not reply["ok"]:
            raise ValueError("request denied")
        return reply["data"]

    def _check(self, abort=False):
        if self.active is None:
            return
        n, row = self.active
        try:
            state = self._query("task", str(n))
        except ValueError:
            self.pending.clear()
            self.active = None
            raise
        if (state["n"], state["id"], state["pin"], state["actor"]) != (
                n, row["id"], row["pin"], "ai"):
            self.pending.clear()
            raise ValueError("unexpected task")
        if state["status"] == "running":
            if not abort:
                return "running"
            self._query("cancel", str(n))
        self.active = None
        if not abort and state["status"] != "done":
            self.pending.clear()
            raise ValueError("previous step failed")

    def execute(self, line):
        if self.closed:
            return dict(ok=False, error="session closed")
        try:
            return self._execute(line)
        except (ValueError, KeyError, TypeError, IndexError):
            self.pending.clear()
            return dict(ok=False, error="invalid or denied request")
        except (OSError, EOFError, RuntimeError):
            self.closed = True
            self.pending.clear()
            return dict(ok=False, error="session interrupted; inspect state before retrying")

    def _execute(self, line):
        args = split(line)
        op = args[0]
        if op == "abort" and len(args) == 1:
            self.pending.clear()
            self._check(abort=True)
            return dict(ok=True, data=True)
        if op in ("plan", "next"):
            if self._check() == "running":
                return dict(ok=False, error="task running")
            if op == "plan":
                self.pending.clear()
                self.pending = plan(self._query("tools"), " ".join(args[1:]), self.choose)
                return dict(ok=True, data=[row.copy() for row in self.pending])
            if len(args) != 1 or not self.pending:
                return dict(ok=False, error="no pending step")
            row = self.pending.pop(0)
            try:
                n = self._query("dispatch", row["tool"], row["pin"])
                self.active = (n, row)
            except Exception:
                self.pending.clear()
                raise
            return dict(ok=True, data=n)
        if op in ("dispatch", "quit"):
            return dict(ok=False, error="reserved command")
        if op not in ("list", "tools", "task", "tasks", "logs", "history"):
            self.pending.clear()
        return self.vm.call(*args)
