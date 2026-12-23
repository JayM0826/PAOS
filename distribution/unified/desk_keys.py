"""Frame-scoped desktop input. / 仅当前画面可用的桌面输入。"""
from ..resident import panel


_CONSOLE = {**panel.KEYS, 10: "9", 24: "o", 59: "f1", 60: "f2", 61: "f3", 62: "f4", 63: "f5",
            66: "f8", 67: "f9"}
# A typed y must never match the resident confirmation token.
# 文本输入的 y 不得匹配常驻控制器的确认令牌。
_TEXT_Y = object()
_LOCAL = {
    **_CONSOLE, **panel.kb._KEYS,
    1: "esc", 11: "0", 14: "backspace", 21: _TEXT_Y, 57: "space",
    64: "f6", 65: "f7",
    103: "up", 105: "left", 106: "right", 108: "down",
}


class Keyboard(panel.Keyboard):
    """Set local before rendering and arm after display. / 绘制前设置焦点，显示后重新布防。"""
    keys = _CONSOLE
    local_inputs = frozenset(_LOCAL.values()) | {"y", "invalid"}
    _local = False

    @property
    def local(self):
        return self._local

    @local.setter
    def local(self, active):
        if type(active) is not bool:
            self.armed = None
            raise PermissionError("invalid focus")
        if active != self._local:
            self.armed = None
            self._local = active
            self.keys = _LOCAL if active else type(self).keys

    def read(self, approval=False, timeout=None):
        if self.local and approval is not False:
            self.armed = None
            raise PermissionError("local approval refused")
        key = super().read(approval, timeout)
        return "y" if key is _TEXT_Y else key
