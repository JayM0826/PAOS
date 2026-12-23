"""Three notes with optional explicit saving. / 三个便签槽，可选显式保存。"""
from string import ascii_letters, digits


SLOTS = 3
LIMIT = 90
_CHARACTERS = frozenset(ascii_letters + digits + " ")


def _validate_text(text):
    if type(text) is not str or len(text) > LIMIT or not _CHARACTERS.issuperset(text):
        raise ValueError("invalid note text")


def validate(data):
    """Check the visible note and all three lengths. / 校验当前便签及三个槽的长度。"""
    if type(data) is not dict or data.keys() != {"slot", "text", "cursor", "counts"}:
        raise ValueError("invalid note fields")
    slot, text, cursor, counts = data["slot"], data["text"], data["cursor"], data["counts"]
    if type(slot) is not int or not 1 <= slot <= SLOTS:
        raise ValueError("invalid note slot")
    _validate_text(text)
    if type(cursor) is not int or not 0 <= cursor <= len(text):
        raise ValueError("invalid note cursor")
    if (type(counts) is not list or len(counts) != SLOTS
            or any(type(n) is not int or not 0 <= n <= LIMIT for n in counts)
            or counts[slot - 1] != len(text)):
        raise ValueError("invalid note lengths")


class Notes:
    def __init__(self, store=None):
        self._index = 0
        self._store = store
        self._error = False
        self._disabled = False
        self._texts = [""] * SLOTS
        if store is not None:
            try:
                loaded = store.load()
                if type(loaded) is not tuple or len(loaded) != SLOTS:
                    raise ValueError("invalid note slots")
                for text in loaded:
                    _validate_text(text)
                self._texts = list(loaded)
            except (RuntimeError, ValueError):
                self._error = True
        self._cursors = list(map(len, self._texts))
        self._baseline = self._texts.copy()
        self._saved = [False] * SLOTS

    @property
    def storage(self):
        """Status for the focused slot. / 当前槽的存储状态。"""
        if self._store is None:
            return None
        if self._error:
            return "error"
        if self._disabled:
            return "disabled"
        i = self._index
        if self._texts[i] != self._baseline[i]:
            return "dirty"
        return "saved" if self._saved[i] else "ready"

    def handle(self, key):
        """Keep a separate cursor in each slot. / 每个槽独立保留光标位置。"""
        if type(key) is not str or self._error:
            return
        if key == "f7" and self._store is not None:
            self._disabled = not self._disabled
            return
        if self._disabled:
            return
        i = self._index
        text, pos = self._texts[i], self._cursors[i]
        if key == "f6" and self._store is not None:
            try:
                self._store.save(i + 1, text)
            except (RuntimeError, ValueError):
                self._error = True
                return
            self._baseline[i] = text
            self._saved[i] = True
        elif key == "up":
            self._index = max(0, i - 1)
        elif key == "down":
            self._index = min(SLOTS - 1, i + 1)
        elif key == "left":
            self._cursors[i] = max(0, pos - 1)
        elif key == "right":
            self._cursors[i] = min(len(text), pos + 1)
        elif key == "backspace":
            if pos:
                self._texts[i] = text[:pos - 1] + text[pos:]
                self._cursors[i] = pos - 1
        else:
            if key == "space":
                key = " "
            if len(key) == 1 and key in _CHARACTERS and len(text) < LIMIT:
                self._texts[i] = text[:pos] + key + text[pos:]
                self._cursors[i] = pos + 1

    def snapshot(self):
        if self._error or self._disabled:
            return Notes().snapshot()
        i = self._index
        return dict(slot=i + 1, text=self._texts[i], cursor=self._cursors[i],
                    counts=[len(text) for text in self._texts])
