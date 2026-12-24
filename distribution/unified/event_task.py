"""Collect classification only on descriptor readiness. / 仅在描述符就绪后领取分类。"""
from . import async_task, doc_task


class Service(async_task.Service):
    events = True

    def __init__(self, pages, runner, process):
        super().__init__(pages, runner, process, events=True)

    def __exit__(self, *exc):
        try:
            super().__exit__(*exc)
        finally:
            self._process.close()

    @property
    def pending(self):
        return self._active and self._pending is not None

    def fileno(self):
        doc_task._require(self.pending)
        return self._process.fileno()

    def handle(self, key):
        if key == "p":
            return False
        return super().handle(key)

    def collect(self):
        """A result changes the view, never grants execution. / 结果只改变视图，不授予执行权。"""
        doc_task._require(self.pending)
        accepted = self._refresh()
        if self.pending:
            return None
        self._denied = not accepted
        return self._pages._current()["ai"]["status"]
