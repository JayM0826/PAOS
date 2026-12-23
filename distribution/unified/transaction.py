"""One memory task on a trusted, exclusively owned guest volume.
可信来宾独占卷上的单次内存任务。日志与 Core 不共享事务。
"""
import os

from . import app_manifest, app_runtime, checkpoint, journal


def _require(ok):
    if not ok:
        raise ValueError("transaction denied")


def restore(fd):
    """Recover state only. Never run, repair or retry. / 只读恢复，不执行、修复或重试。"""
    generation, data = journal.read(fd)
    if generation == 0:
        _require(data == b"")
        return None
    state = checkpoint.decode(data)
    _require(state["generation"] == generation)
    return state


def _publish(fd, state, hook):
    generation = state["generation"]
    data = checkpoint.encode(state)
    committed = journal.commit(fd, generation - 1, data, hook)
    _require(type(committed) is int and committed == generation)
    # Verify the selected slot again before exposing a result or starting Core.
    # 返回结果或调用 Core 前重新核对实际选中的提交。
    _require(journal.read(fd) == (generation, data))
    return checkpoint.decode(data)


def initialize(fd, raw: bytes, pin: str, files: dict) -> dict:
    """The host supplies an independently approved pin. / 由宿主提供独立批准的摘要。"""
    app_manifest.parse(raw, pin)
    _require(restore(fd) is None)
    state = dict(generation=1, identity=os.urandom(32).hex(), app=raw.decode("ascii"),
                 pin=pin, allowed=True, task="pending", result=None, files=files)
    return _publish(fd, state, lambda stage: None)


def _pending(fd, expected):
    _require(type(expected) is int and expected > 0)
    state = restore(fd)
    _require(state is not None and state["generation"] == expected
             and state["allowed"] is True and state["task"] == "pending")
    return state


def execute(fd, expected, hook=lambda stage: None) -> dict:
    """Consume authority before dispatch. Lost receipts leave an uncertain task.
    派发前消耗授权。丢失回执时保留未决任务。
    """
    state = _pending(fd, expected)
    raw, pin = state["app"].encode("ascii"), state["pin"]
    manifest = app_manifest.parse(raw, pin)
    intent = _publish(fd, dict(state, generation=expected + 1, task="uncertain", allowed=False), hook)
    receipt = app_runtime.run(raw, pin)
    _require(type(receipt) is dict and type(receipt.get("value")) is int
             and receipt == dict(id=manifest["id"], view=manifest["view"],
                                 task="app.1", value=receipt["value"])
             and int(manifest["view"] == "total_mib") <= receipt["value"] < 10**10)
    _require(restore(fd) == intent)
    return _publish(fd, dict(intent, generation=expected + 2, task="done", result=receipt["value"]), hook)


def revoke(fd, expected, files, hook=lambda stage: None) -> dict:
    """Cancel a pending task and replace its file set atomically.
    在同一次日志提交中取消待执行任务、撤权并替换文件集。
    """
    state = _pending(fd, expected)
    return _publish(fd, dict(state, generation=expected + 1, task="cancelled",
                             allowed=False, files=files), hook)
