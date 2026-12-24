"""The desktop owns the journal. Only classification runs in a disposable process.
桌面独占日志，仅分类交由一次性进程执行。
"""
from ..inference.provider import Reply
from . import doc_task


class Service(doc_task.Service):
    """Single desktop event loop, explicit refresh and separate Core confirmation.
    单个桌面事件循环，显式刷新，单独确认核心操作。
    """

    resident = True
    asynchronous = True

    def __init__(self, pages, runner, process, *, events=False):
        doc_task._require(callable(runner))
        super().__init__(pages, lambda: runner(pages._current()["ai"]["action"]), extended=True, events=events)
        self._process = process
        self._pending = None
        self._active = False

    def __enter__(self):
        doc_task._require(not self._active)
        self._active = True
        return self

    def __exit__(self, *_):
        self._active = False
        if self._pending is not None:
            self._cancel()

    def _cancel(self):
        # The request may have left the device. Never restore its allowance.
        # 请求可能已经发出，不退还次数。
        self._pending = None
        self._process.cancel()

    def snapshot(self):
        doc_task._require(self._active)
        state = super().snapshot()
        if self._pending is not None:
            state["status"] = "pending"
        return state

    def _refresh(self):
        intent = self._pending
        doc_task._require(self._pages._verified()["ai"] == intent)
        try:
            reply = self._process.poll()
        except (OSError, ValueError):
            self._cancel()
            return False
        if reply is None:
            return True
        if (type(reply) is not Reply or reply.label != "system"
                or type(reply.prompt_tokens) is not int or not 1 <= reply.prompt_tokens <= 4096
                or type(reply.completion_tokens) is not int
                or not 1 <= reply.completion_tokens <= intent["max_output"]):
            self._cancel()
            return False
        self._pending = None
        doc_task._advance(self._pages, intent, "classified", label="system",
                          input_tokens=reply.prompt_tokens, output_tokens=reply.completion_tokens)
        return True

    def handle(self, key):
        doc_task._require(self._active)
        if self._pending is not None:
            self._denied = True
            if type(key) is str and key == "x":
                self._cancel()
            elif type(key) is str and key == "p":
                if not self._refresh():
                    return False
            else:
                return False
            self._denied = False
            return True

        accepted = super().handle(key)
        if accepted and key == "r" and self._pages._current()["ai"]["status"] == "queued":
            # Only a new approval transition can spend the attempt. A recovered
            # queue or unknown outcome never starts an automatic request.
            # 仅本次新入队可消耗次数，恢复的队列和未决状态不会自动发起请求。
            self._pending = doc_task._advance(self._pages, self._pages._current()["ai"], "uncertain")
            try:
                self._process.start()
            except (OSError, ValueError):
                self._cancel()
                self._denied = True
                return False
        return accepted
