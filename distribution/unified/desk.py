"""In-memory application focus and navigation. / 内存中的应用焦点与导航。"""
from . import catalog, documents, notes


_LAUNCH = {"f1": "home", "f2": "notes", "f3": "insights", "f4": "devices", "f5": "files",
           "f8": "documents", "f9": "apps"}
_SHORTCUT = {"1": "notes", "2": "insights", "3": "devices", "4": "files"}


class Desk:
    """Own local keystrokes until Home closes. / 主页关闭前独占本地按键。"""

    def __init__(self, store=None, files=None, meter=None, intelligence=None):
        self.documents = documents.Documents(files)
        self.catalog = catalog.Catalog()
        self._intelligence = intelligence
        self._async = (getattr(intelligence, "resident", False) is True
                       and getattr(intelligence, "asynchronous", False) is True)
        self._events = self._async and getattr(intelligence, "events", False) is True
        self._home_tasks = self._events and getattr(intelligence, "home", False) is True
        self.notice = None
        self._show_ai = False
        self._meter = meter
        self._show_meter = False
        self.notes = notes.Notes(store)
        self._app = None
        self._offset = 0
        self._last = None

    @property
    def active(self):
        return self._app is not None

    def notify(self, status):
        """Announce without navigating, consuming input or authorizing any action.
        通知不切换焦点、不消费按键、不授予执行权限。
        """
        if not self._events or type(status) is not str or status not in ("classified", "uncertain"):
            raise ValueError("invalid task notice")
        self.notice = status

    def _focus(self, name):
        # A disabled shortcut still opens built-ins. / 被禁用的快捷键仍打开内置目录。
        self._show_ai = False
        self._show_meter = name == "apps" and self._meter is not None
        if name not in (None, "home", "apps") and not self.catalog.enabled(name):
            name = "apps"
        if name != self._app or self._show_meter:
            self.catalog.cancel()
            self.documents.cancel()
        self._app = name

    def _intent(self):
        # Only the extended profile admits alternative local phrases.
        # 只有扩展规格可以使用本地同义指令。
        from . import doc_task

        return doc_task.intent(self.documents._files["demo"], events=self._events)

    def _sample_selected(self, doc):
        # UI hint only. The service revalidates durable bytes before authorization.
        # 这里只判断入口是否可见，授权前服务仍须复核持久化内容。
        return (self._intelligence is not None and doc["mode"] == "list"
                and "folder" not in doc and bool(doc["names"])
                and doc["names"][doc["index"]] == "demo"
                and (self._intent() is not None if self._async
                     else self.documents._files["demo"] == "show memory"))

    def _task_source(self, doc):
        """A document is only an affordance. The queue rechecks saved bytes on selection.
        文档只提供入口，队列在选择时复核已保存的正文。
        """
        if doc["mode"] != "list" or not doc["names"]:
            return None
        from . import doc_task

        name = doc["names"][doc["index"]]
        if doc_task.intent(self.documents._files[name], events=True) is not None:
            return doc.get("folder", "root"), name
        return None

    def _document_key(self, key):
        if self._show_ai:
            if key == "f7":
                self._show_ai = False
            elif self._home_tasks and key in ("n", "left", "right"):
                self._intelligence.handle(key)
            elif key in ("g", "b", "r", "x") or (self._async and not self._events and key == "p"):
                self.notice = None
                self._intelligence.handle(key)
            return
        if self._home_tasks:
            doc = self.documents.snapshot()
            # History belongs to the queue, even after rename or deletion.
            # 历史由队列维护，源文件改名或删除后仍能查看。
            if doc["mode"] == "list" and key in ("a", "h"):
                if key == "h":
                    opened = self._intelligence.handle("h")
                else:
                    source = self._task_source(doc)
                    opened = source is not None and self._intelligence.select(*source)
                if opened:
                    self.notice = None
                    self._show_ai = True
                return
            if key in ("o", "r", "d"):
                source = self._task_source(doc)
                if source is not None and self._intelligence.locked(*source):
                    return
            self.documents.handle(key)
            return
        if self._intelligence is not None and self._sample_selected(self.documents.snapshot()):
            if key == "a":
                self.notice = None
                self._show_ai = True
                return
            if key in ("o", "r", "d") and self._intelligence.snapshot()["status"] != "absent":
                return
        self.documents.handle(key)

    def handle(self, key):
        """True consumes the event, including the closing Esc. / True 表示已消费，包括退出键。"""
        if type(key) is not str:
            return self.active
        if key in _LAUNCH:
            self._focus(_LAUNCH[key])
        elif not self.active:
            return False
        elif key == "esc":
            self._focus(None if self._app == "home" else "home")
        elif self._app == "home":
            self._focus(_SHORTCUT.get(key, "home"))
        elif self._app == "apps":
            if key == "m" and self._meter is not None:
                self.catalog.cancel()
                self._show_meter = not self._show_meter
            elif self._show_meter:
                if key in ("i", "g", "r", "v", "x"):
                    self._meter.handle(key)
            else:
                self.catalog.handle(key)
        elif self._app == "documents":
            self._document_key(key)
        elif self._app == "notes":
            self.notes.handle(key)
        elif self._app == "files":
            if key == "left" and (self._last is None or self._offset < self._last):
                self._offset += 1
            elif key == "right" and self._offset:
                self._offset -= 1
        return True

    def snapshot(self, rows):
        """Keep only bounds, with zero at the newest report. / 只保留范围，最新报告偏移为零。"""
        self._last = max(0, len(rows) - 1)
        self._offset = min(self._offset, self._last)
        state = dict(app=self._app or "home", offset=self._offset)
        if self._events:
            state["events"] = True
            if self._home_tasks and getattr(self, "home_ram", False) is True:
                state["home_ram"] = True
            if self.notice:
                state["notice"] = self.notice
        storage = self.notes.storage
        if self._app == "documents":
            state["documents"] = self.documents.snapshot()
            if getattr(self._intelligence, "resident", False) is True:
                state["resident"] = True
            if self._async and not self._show_ai:
                state["asynchronous"] = True
            if self._home_tasks:
                state["home"] = True
                if self._show_ai:
                    state["history"] = self._intelligence.history()
                    state["action"] = self._intelligence.action
                    state["ai"] = self._intelligence.snapshot()
                else:
                    state["task_count"] = self._intelligence.history()["count"]
                    source = self._task_source(state["documents"])
                    if source is not None:
                        state["ai_ready"] = True
                        if self._intelligence.locked(*source):
                            state["ai_locked"] = True
            elif self._show_ai:
                state["ai"] = self._intelligence.snapshot()
                if self._async:
                    state["action"] = self._intent()
            elif self._sample_selected(state["documents"]):
                state["ai_ready"] = True
                if self._intelligence.snapshot()["status"] != "absent":
                    state["ai_locked"] = True
        elif self._app == "apps":
            state["apps"] = self.catalog.snapshot()
            if self._show_meter:
                state["meter"] = self._meter.snapshot()
        if self._app in ("apps", "documents") or (storage is not None and self._app != "notes"):
            state["notes"] = notes.Notes().snapshot()
        else:
            state["notes"] = self.notes.snapshot()
            if storage is not None:
                state["storage"] = storage
        return state
