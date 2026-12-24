"""Home task history and a single explicit classifier dispatch.
主界面任务历史与单次显式分类派发。
"""
from contextlib import ExitStack

from . import async_task, doc_task, task_store


class _Entry:
    """Expose one task through the existing document state machine.
    通过已有文档状态机操作一条任务，切换焦点不会改写在途任务。
    """

    _extended = _events = True

    def __init__(self, pages, folder, name, text, task_id=0):
        self.pages = pages
        self.folder, self.name, self.text, self.id = folder, name, text, task_id

    def _view(self, state):
        record = state["tasks"][self.id - 1]["record"] if self.id else None
        return dict(ai=record, identity=state["identity"], root={"demo": self.text})

    def _current(self):
        return self._view(self.pages._current())

    def _verified(self):
        return self._view(self.pages._verified())

    def _replace(self, key, record):
        doc_task._require(key == "ai")
        if self.id:
            self.pages.update(self.id, record)
        else:
            self.id = self.pages.append(self.folder, self.name, self.text, record)


class Service:
    """The current selection is independent of the in-flight request.
    当前选择与在途请求相互独立。任务只有在批准后才入队。
    """

    home = events = resident = asynchronous = True

    def __init__(self, pages, runner, process=None):
        doc_task._require(callable(runner))
        self._pages, self._runner, self._process = pages, runner, process
        self._focus = _Entry(pages, "root", "", "")
        self._active = self._denied = False
        self._pending = None
        self._lifetime = ExitStack()

    def __enter__(self):
        doc_task._require(not self._active)
        self._active = True
        tasks = self._pages._verified()["tasks"]
        if tasks:
            self._open(tasks[-1])
        return self

    def __exit__(self, *_):
        self._active = False
        self._pending = None
        try:
            self._lifetime.close()
        finally:
            if self._process is not None:
                self._process.close()

    @property
    def action(self):
        return doc_task.intent(self._focus.text, events=True)

    def history(self):
        focus = self._focus
        return dict(id=focus.id, count=len(self._pages._current()["tasks"]),
                    name=focus.name, folder=focus.folder)

    def locked(self, folder, name):
        return task_store.locked(self._pages._current(), folder, name)

    def _open(self, entry):
        self._focus = _Entry(self._pages, entry["folder"], entry["name"], entry["text"], entry["id"])
        self._denied = False
        return True

    def select(self, folder, name, *, fresh=False):
        doc_task._require(self._active)
        self._denied = True
        if type(folder) is not str or folder not in ("root", "work") or type(name) is not str:
            return False
        state = self._pages._verified()
        text = state[folder].get(name)
        if doc_task.intent(text, events=True) is None:
            return False
        if fresh:
            if task_store.locked(state, folder, name) or len(state["tasks"]) >= task_store.MAX_TASKS:
                return False
        else:
            for row in reversed(state["tasks"]):
                if (row["folder"], row["name"], row["text"]) == (folder, name, text):
                    return self._open(row)
        self._focus = _Entry(self._pages, folder, name, text)
        self._denied = False
        return True

    def snapshot(self):
        doc_task._require(self._active)
        record = self._focus._current()["ai"]
        if record is None:
            return dict(status="absent", denied=self._denied, result=None, input_tokens=0, output_tokens=0)
        pending = self.pending and self._pending[0] == self._focus.id
        return dict(status="pending" if pending else record["status"], denied=self._denied,
                    result=record["result"], input_tokens=record["input_tokens"],
                    output_tokens=record["output_tokens"])

    @property
    def pending(self):
        return self._pending is not None

    def fileno(self):
        doc_task._require(self.pending)
        return self._process.fileno()

    def collect(self):
        """Only descriptor readiness may collect a reply. Never change focus.
        仅描述符就绪事件可领取应答，不改变当前焦点。
        """
        doc_task._require(self.pending)
        task_id, service = self._pending
        accepted = service.handle("p")
        if service._pending is not None:
            return None
        status = service.snapshot()["status"]
        self._pending = None
        self._lifetime.close()
        if self._focus.id == task_id:
            self._denied = not accepted
        return status

    def handle(self, key):
        doc_task._require(self._active)
        self._denied = True
        if type(key) is not str:
            return False
        focus = self._focus
        if key == "n":
            return self.select(focus.folder, focus.name, fresh=True)
        state = self._pages._verified()
        tasks = state["tasks"]
        if key in ("left", "right", "h"):
            index = {"left": (focus.id - 2 if focus.id else len(tasks) - 1),
                     "right": focus.id, "h": len(tasks) - 1}[key]
            return 0 <= index < len(tasks) and self._open(tasks[index])
        if key not in ("g", "r", "x") or self.action is None:
            return False
        if self.pending and self._pending[0] == focus.id:
            if key != "x":
                return False
            accepted = self._pending[1].handle("x")
            self._pending = None
            self._lifetime.close()
            self._denied = not accepted
            return accepted

        record = focus._current()["ai"]
        if key in ("g", "r") and state[focus.folder].get(focus.name) != focus.text:
            return False
        if not focus.id and (len(tasks) >= task_store.MAX_TASKS
                             or task_store.locked(state, focus.folder, focus.name)):
            return False
        if self.action not in doc_task._LOCAL.values():
            if key == "g" and self._process is None:
                return False
            if (key == "r" and record and record["status"] == "approved"
                    and (self._process is None or self.pending)):
                return False

        # Retain only the in-flight adapter. Local tasks always finish independently.
        # 仅保留在途适配器，本地任务各自完成。
        with ExitStack() as lifetime:
            service = lifetime.enter_context(
                async_task.Service(focus, self._runner, self._process, events=True))
            accepted = service.handle(key)
            if service._pending is not None:
                self._pending = focus.id, service
                self._lifetime = lifetime.pop_all()
            self._denied = not accepted
            return accepted
