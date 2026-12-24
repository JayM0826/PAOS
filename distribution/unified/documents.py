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
    "stats": ("ready",),
    "stats_error": ("stats_error",),
    "error": ("error",),
}


def _require(ok):
    if not ok:
        raise ValueError("invalid documents state")


def _valid(name):
    return type(name) is str and len(name) <= NAME_LIMIT and _NAME.fullmatch(name) is not None


def _validate_stats(stats):
    _require(type(stats) is dict and stats.keys() == {"characters", "words", "lines", "digits"}
             and all(type(n) is int and 0 <= n <= notes.LIMIT for n in stats.values()))
    length, words, digits = stats["characters"], stats["words"], stats["digits"]
    _require(stats["lines"] == int(length > 0) and words <= (length + 1) // 2
             and (digits == 0 or (words > 0 and digits + words - 1 <= length)))


def _load(store):
    files = {} if store is None else store.load()
    _require(type(files) is dict and len(files) <= MAX_FILES)
    for name, text in files.items():
        _require(_valid(name))
        if getattr(store, "home", False) is True:
            from .home_text import validate_text
            validate_text(text)
        else:
            notes._validate_text(text)
    return files.copy()


def validate(data):
    """Only an editor may show content. / 只有编辑视图可显示正文。"""
    _require(type(data) is dict and _FIELDS <= data.keys())
    fields = _FIELDS.copy()
    if "folder" in data:
        _require(type(data["folder"]) is str and data["folder"] == "work")
        fields.add("folder")
    if data["mode"] == "stats":
        _validate_stats(data.get("stats"))
        fields.add("stats")
    _require(data.keys() == fields)
    mode, status = data["mode"], data["status"]
    _require(type(mode) is str and mode in _STATUS
             and type(status) is str and status in _STATUS[mode])
    names, index = data["names"], data["index"]
    _require(type(names) is list and len(names) <= MAX_FILES and all(map(_valid, names))
             and names == sorted(set(names)))
    _require(type(index) is int and 0 <= index < max(1, len(names)))
    if mode in ("error", "stats_error"):
        _require(not names)
    else:
        _require(names or (mode in ("list", "new") and status not in ("saved", "renamed")))
    _require(mode != "new" or len(names) < MAX_FILES)
    _require(status != "full" or len(names) == MAX_FILES)
    name = data["name"]
    _require(type(name) is str and (not name or (mode in ("new", "rename") and _valid(name))))
    _require(status != "exists" or name in names)
    _require(status != "invalid" or not name)
    text, cursor = data["text"], data["cursor"]
    if type(text) is str and not text.isascii():
        from .home_text import validate_text
        validate_text(text)
    else:
        notes._validate_text(text)
    _require(type(cursor) is int and 0 <= cursor <= len(text))
    _require(mode == "edit" or not text)


class Documents:
    def __init__(self, store):
        self._root = self._store = store
        self._work = False
        self._index = 0
        self._reset()
        try:
            self._files = _load(store)
        except (RuntimeError, ValueError, OSError):
            self._fail()

    def _reset(self, mode="list", status="ready"):
        self._stats = None
        self._mode = mode
        self._status = status
        self._name = self._text = ""
        self._cursor = 0

    def _fail(self):
        self._files = {}
        self._index = 0
        self._reset("error", "error")

    def snapshot(self):
        hidden = self._mode == "stats_error"
        data = dict(mode=self._mode, names=[] if hidden else sorted(self._files),
                    index=0 if hidden else self._index,
                    name=self._name, text=self._text, cursor=self._cursor, status=self._status)
        if self._work:
            data["folder"] = "work"
        if self._stats is not None:
            data["stats"] = self._stats.copy()
        return data

    def cancel(self):
        """Drop pending deletion and statistics on blur. / 离开时取消待确认删除并清除统计。"""
        if self._mode in ("delete", "stats", "stats_error"):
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
        except (RuntimeError, ValueError, OSError):
            # An uncertain write must not be repeated. / 写入结果未决时不得重试。
            self._fail()

    def _browse(self, key, selected):
        if key in ("w", "s") and callable(getattr(self._root, "folder", None)):
            if key == "w":
                target = self._root if self._work else self._root.folder("work")
                _require(target is not None and (self._work or target is not self._root))
                self._files = _load(target)
                self._store = target
                self._work = not self._work
                self._index = 0
                self._reset()
            elif selected is not None:
                # Revalidate the selected saved revision. Never pass the editor buffer.
                # 复核选中的已保存版本，禁止传入编辑缓冲区。
                files = _load(self._store)
                _require(files == self._files)
                self._analyze(files[selected])
        elif key == "n":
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

    def _analyze(self, text):
        # Process errors leave the verified selection intact. No retry or fallback.
        # 进程失败保留已核验的选择，不重试也不回退。
        try:
            from . import app_process

            stats = app_process.analyze(text)
            _validate_stats(stats)
            _require(stats["characters"] == len(text))
        except (ImportError, RuntimeError, ValueError, OSError):
            self._reset("stats_error", "stats_error")
            return
        self._reset("stats")
        self._stats = stats.copy()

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
        if key == "tab" and getattr(self._store, "home", False) is True:
            from .home_text import compose
            self._text = compose(text)
            self._cursor = len(self._text)
        elif key == "left":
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
