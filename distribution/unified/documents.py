"""Keyboard file manager for bounded local text. / 有界本地文本文件管理器。"""
import re

from . import notes


MAX_FILES = 8
NAME_LIMIT = 12
_NAME = re.compile(r"[a-z0-9]{1,12}")
_FIELDS = {"mode", "names", "index", "name", "text", "cursor", "status"}
_STATUS = {
    "list": ("ready", "saved", "full", "renamed", "removed"),
    "new": ("ready", "exists", "invalid"),
    "rename": ("ready", "exists", "invalid"),
    "edit": ("ready", "dirty"),
    "delete": ("ready",),
    "error": ("error",),
}


def _require(ok):
    if not ok:
        raise ValueError("invalid documents state")


def _valid(name):
    return type(name) is str and len(name) <= NAME_LIMIT and _NAME.fullmatch(name) is not None


def validate(data):
    """Only an editor may show content. / 只有编辑视图可显示正文。"""
    _require(type(data) is dict and data.keys() == _FIELDS)
    mode, status = data["mode"], data["status"]
    _require(type(mode) is str and mode in _STATUS
             and type(status) is str and status in _STATUS[mode])
    names, index = data["names"], data["index"]
    _require(type(names) is list and len(names) <= MAX_FILES and all(map(_valid, names))
             and names == sorted(set(names)))
    _require(type(index) is int and 0 <= index < max(1, len(names)))
    _require(names or (mode in ("list", "new", "error") and status not in ("saved", "renamed")))
    _require(mode != "error" or not names)
    _require(mode != "new" or len(names) < MAX_FILES)
    _require(status != "full" or len(names) == MAX_FILES)
    name = data["name"]
    _require(type(name) is str and (not name or (mode in ("new", "rename") and _valid(name))))
    _require(status != "exists" or name in names)
    _require(status != "invalid" or not name)
    text, cursor = data["text"], data["cursor"]
    notes._validate_text(text)
    _require(type(cursor) is int and 0 <= cursor <= len(text))
    _require(mode == "edit" or not text)


class Documents:
    def __init__(self, store):
        self._store = store
        self._index = 0
        self._reset()
        try:
            files = {} if store is None else store.load()
            _require(type(files) is dict and len(files) <= MAX_FILES)
            for name, text in files.items():
                _require(_valid(name))
                notes._validate_text(text)
            self._files = files.copy()
        except (RuntimeError, ValueError):
            self._fail()

    def _reset(self, mode="list", status="ready"):
        self._mode = mode
        self._status = status
        self._name = self._text = ""
        self._cursor = 0

    def _fail(self):
        self._files = {}
        self._index = 0
        self._reset("error", "error")

    def snapshot(self):
        return dict(mode=self._mode, names=sorted(self._files), index=self._index,
                    name=self._name, text=self._text, cursor=self._cursor, status=self._status)

    def cancel(self):
        """Invalidate a pending delete on blur. / 失去焦点时撤销待确认的删除。"""
        if self._mode == "delete":
            self._reset()

    def handle(self, key):
        if type(key) is not str or self._mode == "error":
            return
        names = sorted(self._files)
        selected = names[self._index] if names else None
        try:
            if key == "f7":
                self._reset()
            elif self._mode == "list":
                self._browse(key, selected)
            elif self._mode in ("new", "rename"):
                self._naming(key, selected)
            elif self._mode == "edit":
                self._edit(key, selected)
            elif self._mode == "delete":
                if key == "n":
                    self._reset()
                elif key == "y":
                    if self._store is not None:
                        self._store.remove(selected)
                    del self._files[selected]
                    self._index = min(self._index, max(0, len(self._files) - 1))
                    self._reset(status="removed")
        except (RuntimeError, ValueError):
            # An uncertain write must not be repeated. / 写入结果未决时不得重试。
            self._fail()

    def _browse(self, key, selected):
        if key == "n":
            if len(self._files) == MAX_FILES:
                self._status = "full"
            else:
                self._reset("new")
        elif selected is not None:
            if key in ("up", "down"):
                step = 1 if key == "down" else -1
                self._index = max(0, min(self._index + step, len(self._files) - 1))
                self._reset()
            elif key == "o":
                self._open(selected)
            elif key in ("r", "d"):
                self._reset("rename" if key == "r" else "delete")

    def _open(self, selected):
        self._reset("edit")
        self._text = self._files[selected]
        self._cursor = len(self._text)

    def _naming(self, key, selected):
        name = self._name
        if key == "backspace":
            self._name = name[:-1]
            self._status = "ready"
        elif len(key) == 1 and _valid(name + key):
            self._name += key
            self._status = "ready"
        elif key == "f6":
            if not name:
                self._status = "invalid"
            elif name in self._files:
                self._status = "exists"
            elif self._mode == "new":
                if self._store is not None:
                    self._store.save(name, "")
                self._files[name] = ""
                self._index = sorted(self._files).index(name)
                self._open(name)
            else:
                if self._store is not None:
                    self._store.rename(selected, name)
                self._files[name] = self._files.pop(selected)
                self._index = sorted(self._files).index(name)
                self._reset(status="renamed")

    def _edit(self, key, selected):
        text, pos = self._text, self._cursor
        if key == "f6":
            if self._store is not None:
                self._store.save(selected, text)
            self._files[selected] = text
            self._reset(status="saved")
            return
        if key == "left":
            self._cursor = max(0, pos - 1)
        elif key == "right":
            self._cursor = min(len(text), pos + 1)
        elif key == "backspace" and pos:
            self._text = text[:pos - 1] + text[pos:]
            self._cursor -= 1
        else:
            if key in ("spc", "space"):
                key = " "
            if len(key) == 1 and key in notes._CHARACTERS and len(text) < notes.LIMIT:
                self._text = text[:pos] + key + text[pos:]
                self._cursor += 1
        self._status = "ready" if self._text == self._files[selected] else "dirty"
