"""Single-session document service for the Full desktop.
Full 桌面单会话常驻文档服务。
"""
from queue import Queue
from threading import Lock, Thread, current_thread

from . import doc_task


class Service:
    """The desktop waits for each reply before touching the shared journal or Core.
    桌面等待本次答复后才可继续使用共享日志和核心。
    """

    resident = True

    def __init__(self, pages, runner, query):
        if not callable(query):
            raise ValueError("missing classifier")
        self._local = doc_task.Service(pages, runner)
        self._pages, self._query = pages, query
        self._serial = Lock()
        self._requests = Queue(maxsize=1)
        self._thread = Thread(target=self._serve, name="paos-document")
        self._running = False

    def __enter__(self):
        with self._serial:
            self._thread.start()
            self._running = True
        return self

    def __exit__(self, *_):
        with self._serial:
            if self._running:
                self._running = False
                self._requests.put(None)
            self._thread.join()

    def _serve(self):
        while True:
            request = self._requests.get()
            if request is None:
                return
            key, answer = request
            try:
                accepted = self._local.handle(key)
                # Never drain a saved queue on boot. Only this new approval transition
                # can start the guest classifier. Core execution needs another action.
                # 不在启动时重发旧队列。只有本次新入队触发分类，执行仍需另行确认。
                if accepted and key == "r" and self._local.snapshot()["status"] == "queued":
                    accepted = doc_task.dispatch(self._pages, self._query)
            except BaseException:
                # Poison this session without forwarding diagnostics across threads.
                # 当前会话失效，异常细节不得跨线程传递。
                answer.put(None)
                return
            answer.put(accepted)

    def _check(self):
        if not self._running:
            raise ValueError("document service unavailable")

    def snapshot(self):
        if current_thread() is self._thread:
            raise ValueError("recursive snapshot")
        with self._serial:
            self._check()
            return self._local.snapshot()

    def handle(self, key):
        if current_thread() is self._thread:
            raise ValueError("recursive request")
        with self._serial:
            self._check()
            answer = Queue(maxsize=1)
            self._requests.put((key, answer))
            result = answer.get()
            if result is None:
                self._running = False
                raise ValueError("document service stopped")
            return result
