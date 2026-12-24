"""One exclusive journal for documents and Meter. / 文件与内存应用共用一份独占日志。"""
import os

from . import app_manifest, journal, meter_store, recovery_guest, shared_codec


def _require(ok):
    if not ok:
        raise ValueError("shared journal rejected")


def _folder(folder):
    _require(type(folder) is str and folder in ("root", "work"))
    return folder


class _Meter(meter_store.Store):
    """Reuse the reviewed transitions and dispatch. / 复用已审核的状态转换和调用流程。"""

    def __init__(self, pages, raw, pin, runner):
        self._pages = pages
        self._raw, self._pin, self._runner = raw, pin, runner
        self._denied = False

    @property
    def _state(self):
        return self._pages._current()["meter"]

    def _publish(self, previous, status, **updates):
        snapshot = self._pages._current()
        _require(snapshot["meter"] is previous)
        if status == "installed":
            updates["identity"] = snapshot["identity"]
        meter = dict(previous, generation=previous["generation"] + 1, status=status, **updates)
        self._pages._replace("meter", meter)


class Pages:
    """Serial desktop operations. Reopen both views after any publication failure.
    桌面操作串行执行，发布失败后两个视图均须重新打开。
    """

    def __init__(self, fd, raw, pin, runner, hook=lambda stage: None, *, intelligence=False, extended=False, events=False):
        app_manifest.parse(raw, pin)
        _require(raw == recovery_guest._METER and pin == recovery_guest._PIN
                 and callable(runner) and callable(hook) and type(intelligence) is bool)
        _require(type(extended) is bool and (not extended or intelligence))
        _require(type(events) is bool and (not events or extended))
        self._events = events
        self._extended = extended
        self._intelligence = intelligence
        self._fd, self._hook = fd, hook
        generation, self._data = journal.read(fd)
        if generation:
            self._snapshot = shared_codec.decode(self._data, generation, intelligence=intelligence, extended=extended, events=events)
        else:
            self._snapshot = dict(generation=0, identity=os.urandom(32).hex(), root={}, work={},
                                  meter=dict(generation=0, status="absent", result=None))
            if intelligence:
                self._snapshot["ai"] = None
            if extended:
                self._snapshot["profile"] = "events-290" if events else "async-280"
        self.meter = _Meter(self, raw, pin, runner)

    def _current(self):
        _require(self._snapshot is not None)
        return self._snapshot

    def _verified(self):
        previous = self._current()
        self._snapshot = None
        _require(journal.read(self._fd) == (previous["generation"], self._data))
        self._snapshot = previous
        return previous

    def load(self, folder):
        return self._verified()[_folder(folder)].copy()

    def commit(self, folder, files):
        self._replace(_folder(folder), files)

    def _replace(self, field, value):
        previous = self._verified()
        # One task per trial volume. Keep its source stable even after revocation.
        # 每个联验卷只承载一个任务，撤权后也保留原文。
        if field == "root" and previous.get("ai") is not None:
            _require(type(value) is dict and value.get("demo") == previous["root"]["demo"])
        self._snapshot = None
        expected = previous["generation"]
        candidate = dict(previous, generation=expected + 1)
        candidate[field] = value
        if type(value) is dict and value == previous[field]:
            self._snapshot = previous
            return
        data = shared_codec.encode(candidate, intelligence=self._intelligence, extended=self._extended, events=self._events)
        committed = journal.commit(self._fd, expected, data, hook=self._hook)
        _require(type(committed) is int and committed == expected + 1)
        # Verify the complete record before allowing dispatch or updating either view.
        # 核对整条记录后才可调用应用或更新任一视图。
        _require(journal.read(self._fd) == (committed, data))
        self._data = data
        self._snapshot = shared_codec.decode(data, committed, intelligence=self._intelligence, extended=self._extended, events=self._events)
