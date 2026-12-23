"""Three session-only notes. / 三个便签槽，仅保留在本次会话内。"""
from string import ascii_letters, digits


SLOTS = 3
LIMIT = 90
_CHARACTERS = frozenset(ascii_letters + digits + " ")


def validate(data):
    """Check the visible note and all three lengths. / 校验当前便签及三个槽的长度。"""
    if type(data) is not dict or data.keys() != {"slot", "text", "cursor", "counts"}:
        raise ValueError("invalid note fields")
    slot, text, cursor, counts = data["slot"], data["text"], data["cursor"], data["counts"]
    if type(slot) is not int or not 1 <= slot <= SLOTS:
        raise ValueError("invalid note slot")
    if type(text) is not str or len(text) > LIMIT or not _CHARACTERS.issuperset(text):
        raise ValueError("invalid note text")
    if type(cursor) is not int or not 0 <= cursor <= len(text):
        raise ValueError("invalid note cursor")
    if (type(counts) is not list or len(counts) != SLOTS
            or any(type(n) is not int or not 0 <= n <= LIMIT for n in counts)
            or counts[slot - 1] != len(text)):
        raise ValueError("invalid note lengths")


class Notes:
    def __init__(self):
        self._index = 0
        self._texts = [""] * SLOTS
        self._cursors = [0] * SLOTS

    def handle(self, key):
        """Keep a separate cursor in each slot. / 每个槽独立保留光标位置。"""
        if type(key) is not str:
            return
        i = self._index
        text, pos = self._texts[i], self._cursors[i]
        if key == "up":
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
        i = self._index
        return dict(slot=i + 1, text=self._texts[i], cursor=self._cursors[i],
                    counts=[len(text) for text in self._texts])
