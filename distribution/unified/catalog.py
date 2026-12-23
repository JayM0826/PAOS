"""Session registration for trusted built-ins. / 可信内置应用的会话登记。"""
from types import MappingProxyType


# This fixed order is also the panel protocol. No external descriptors.
# 固定顺序同时用于面板协议，不接受外部描述符。
CAPABILITIES = MappingProxyType({
    "notes": "Edit local notes",
    "insights": "Read report trends",
    "devices": "Read device status",
    "files": "Read recent reports",
    "documents": "Local documents",
})
APPS = tuple(CAPABILITIES)
_STATES = ("enabled", "disabled", "absent")


def validate(snapshot):
    """Validate display data only. / 仅核验显示数据。"""
    if (type(snapshot) is not dict or len(snapshot) != 3
            or any(type(k) is not str for k in snapshot)
            or snapshot.keys() != {"index", "states", "confirm"}):
        raise ValueError("invalid catalog fields")
    index, states, confirm = snapshot["index"], snapshot["states"], snapshot["confirm"]
    if (type(index) is not int or not 0 <= index < len(APPS)
            or type(states) is not list or len(states) != len(APPS)
            or any(type(s) is not str or s not in _STATES for s in states)
            or type(confirm) is not bool or (confirm and states[index] == "absent")):
        raise ValueError("invalid catalog state")


class Catalog:
    """One per desktop session. No application data or code loading.
    每次桌面会话独立创建，不接触应用数据或加载代码。
    """

    def __init__(self):
        self._index = 0
        self._states = ["enabled"] * len(APPS)
        self._confirm = False

    def enabled(self, app):
        return (type(app) is str and app in CAPABILITIES
                and self._states[APPS.index(app)] == "enabled")

    def cancel(self):
        """Discard an unfinished confirmation on blur. / 离开目录时取消未完成的确认。"""
        self._confirm = False

    def handle(self, key):
        if type(key) is not str:
            return
        index = self._index
        if self._confirm:
            if key == "y":
                self._states[index] = "absent"
                self.cancel()
            elif key == "n":
                self.cancel()
            return
        state = self._states[index]
        if key == "up":
            self._index = max(0, index - 1)
        elif key == "down":
            self._index = min(len(APPS) - 1, index + 1)
        elif key == "d" and state == "enabled":
            self._states[index] = "disabled"
        elif (key == "e" and state == "disabled") or (key == "i" and state == "absent"):
            self._states[index] = "enabled"
        elif key == "x" and state != "absent":
            self._confirm = True

    def snapshot(self):
        return dict(index=self._index, states=self._states.copy(), confirm=self._confirm)
