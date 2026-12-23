"""Canonical recovery state. Its bytes alone grant no authority.
规范化恢复状态。检查点字节本身不授予权限。
"""
import json
import re

from . import app_manifest, documents, notes


MAX_BYTES = 4096
_GENERATION = {"pending": 1, "uncertain": 2, "cancelled": 2, "done": 3}
_FIELDS = {"generation", "identity", "app", "pin", "allowed", "task", "result", "files"}


def _require(ok):
    if not ok:
        raise ValueError("invalid checkpoint")


def encode(state: dict) -> bytes:
    """Preserve the exact manifest text, including its original whitespace.
    保留清单原始文本及空白，避免改变已审核摘要。
    """
    _require(type(state) is dict and state.keys() == _FIELDS and all(type(k) is str for k in state))
    _require(type(state["generation"]) is int and state["generation"] > 0)
    identity = state["identity"]
    _require(type(identity) is str and re.fullmatch("[a-f0-9]{64}", identity))
    app = state["app"]
    _require(type(app) is str and 0 < len(app) <= app_manifest.MAX_BYTES and app.isascii())
    manifest = app_manifest.parse(app.encode("ascii"), state["pin"])

    allowed, task, result = state["allowed"], state["task"], state["result"]
    _require(type(task) is str and task in _GENERATION and state["generation"] == _GENERATION[task])
    _require(allowed is (task == "pending"))
    if task == "done":
        _require(type(result) is int and int(manifest["view"] == "total_mib") <= result < 10**10)
    else:
        _require(result is None)

    files = state["files"]
    _require(type(files) is dict and len(files) <= documents.MAX_FILES)
    for name, text in files.items():
        _require(documents._valid(name))
        notes._validate_text(text)

    raw = (json.dumps(state, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    _require(len(raw) <= MAX_BYTES)
    return raw


def decode(data: bytes) -> dict:
    """Reject duplicate fields and alternate spellings by exact re-encoding.
    逐字节比对重编码结果，拒绝重复字段和非规范表示。
    """
    _require(type(data) is bytes and 0 < len(data) <= MAX_BYTES and data.isascii())
    try:
        state = json.loads(data.decode("ascii"))
        _require(encode(state) == data)
    except (ValueError, RecursionError):
        raise ValueError("invalid checkpoint") from None
    return state
