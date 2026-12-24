"""Single reviewed meter on an exclusively owned preview journal.
预览专用独占日志，仅支持一个已审核的内存应用。
"""
import json
import os
import re

from . import app_manifest, journal, recovery_guest


_NEXT = {
    "absent": {"i": "installed"},
    "installed": {"g": "granted", "x": "removed"},
    "granted": {"r": "uncertain", "v": "revoked", "x": "removed"},
    "done": {"v": "revoked", "x": "removed"},
    "revoked": {"x": "removed"},
}
# Reachable generations, separated by whether a receipt exists.
# 按有无回执分别列出可达的代次。
_EMPTY = {"installed": (1,), "granted": (2,), "uncertain": (3,),
          "revoked": (3,), "removed": (2, 3, 4)}
_COMPLETED = {"done": (4,), "revoked": (5,), "removed": (5, 6)}


def _require(ok):
    if not ok:
        raise ValueError("meter state rejected")


def _valid(value):
    return type(value) is int and 0 <= value <= 1536


def _encode(state):
    return (json.dumps(state, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def _restore(fd, raw, pin):
    generation, data = journal.read(fd)
    if generation == 0:
        return dict(generation=0, status="absent", result=None)
    _require(len(data) <= 1024 and data.isascii())
    try:
        state = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError("invalid meter record") from None
    _validate_state(state, generation, raw, pin)
    _require(_encode(state) == data)
    return state


def _validate_state(state, generation, raw, pin):
    _require(type(state) is dict and state.keys() == {
        "generation", "status", "result", "identity", "app", "pin"})
    _require(type(state["generation"]) is int and state["generation"] == generation
             and type(state["identity"]) is str and re.fullmatch("[0-9a-f]{64}", state["identity"])
             and type(state["app"]) is str and state["app"] == raw.decode("ascii")
             and type(state["pin"]) is str and state["pin"] == pin)
    result = state["result"]
    _require(result is None or _valid(result))
    reachable = _EMPTY if result is None else _COMPLETED
    _require(type(state["status"]) is str and generation in reachable.get(state["status"], ()))


class Store:
    """Serial desktop actions. Reopen after any journal error.
    串行处理桌面操作，日志出错后须重新打开。
    """

    def __init__(self, fd, raw: bytes, pin: str, runner):
        app_manifest.parse(raw, pin)
        _require(raw == recovery_guest._METER and pin == recovery_guest._PIN and callable(runner))
        self._fd, self._raw, self._pin, self._runner = fd, raw, pin, runner
        self._state = _restore(fd, raw, pin)
        self._denied = False

    def snapshot(self):
        state = self._state
        _require(state is not None)
        return dict(status=state["status"], generation=state["generation"],
                    result=state["result"], denied=self._denied)

    def _publish(self, previous, status, **updates):
        # Invalidate stale UI state even if publication fails after writing.
        # 即使在写入后才报错，也禁止沿用旧界面状态。
        self._state = None
        _require(_restore(self._fd, self._raw, self._pin) == previous)
        expected = previous["generation"]
        state = dict(previous, generation=expected + 1, status=status, **updates)
        committed = journal.commit(self._fd, expected, _encode(state))
        _require(type(committed) is int and committed == expected + 1)
        _require(_restore(self._fd, self._raw, self._pin) == state)
        self._state = state

    def handle(self, key):
        state = self._state
        _require(state is not None)
        target = _NEXT.get(state["status"], {}).get(key) if type(key) is str else None
        self._denied = target is None
        if target is None:
            return False
        if key == "i":
            self._publish(state, target, identity=os.urandom(32).hex(),
                          app=self._raw.decode("ascii"), pin=self._pin)
        else:
            self._publish(state, target)
        if key == "r":
            # No action clears uncertainty, including revoke and uninstall.
            # 未决时禁止任何操作覆盖记录，包括撤权和卸载。
            intent = self._state
            try:
                result = self._runner(self._raw, self._pin)
            except Exception:
                result = None
            if not _valid(result):
                self._denied = True
                return False
            self._publish(intent, "done", result=result)
        self._denied = False
        return True
