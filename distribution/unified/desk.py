"""In-memory application focus and navigation. / 内存中的应用焦点与导航。"""
from . import catalog, documents, notes


_LAUNCH = {"f1": "home", "f2": "notes", "f3": "insights", "f4": "devices", "f5": "files",
           "f8": "documents", "f9": "apps"}
_SHORTCUT = {"1": "notes", "2": "insights", "3": "devices", "4": "files"}


class Desk:
    """Own local keystrokes until Home closes. / 主页关闭前独占本地按键。"""

    def __init__(self, store=None, files=None, meter=None):
        self.documents = documents.Documents(files)
        self.catalog = catalog.Catalog()
        self._meter = meter
        self._show_meter = False
        self.notes = notes.Notes(store)
        self._app = None
        self._offset = 0
        self._last = None

    @property
    def active(self):
        return self._app is not None

    def _focus(self, name):
        # A disabled shortcut still opens built-ins. / 被禁用的快捷键仍打开内置目录。
        self._show_meter = name == "apps" and self._meter is not None
        if name not in (None, "home", "apps") and not self.catalog.enabled(name):
            name = "apps"
        if name != self._app or self._show_meter:
            self.catalog.cancel()
            self.documents.cancel()
        self._app = name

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
            self.documents.handle(key)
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
        storage = self.notes.storage
        if self._app == "documents":
            state["documents"] = self.documents.snapshot()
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
