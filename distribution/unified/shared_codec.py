"""Canonical documents and meter journal record. / 文档与内存应用的规范化共享日志记录。"""
import json
import re

from . import app_manifest, documents, journal, meter_store, notes, recovery_guest


def _require(ok):
    if not ok:
        raise ValueError("shared record rejected")


def _folder(files):
    _require(type(files) is dict and len(files) <= documents.MAX_FILES)
    for name, text in files.items():
        _require(documents._valid(name))
        notes._validate_text(text)


def encode(snapshot: dict) -> bytes:
    _require(type(snapshot) is dict and snapshot.keys() == {
        "generation", "identity", "root", "work", "meter"})
    generation, identity = snapshot["generation"], snapshot["identity"]
    _require(type(generation) is int and 1 <= generation < 1 << 64)
    _require(type(identity) is str and re.fullmatch("[0-9a-f]{64}", identity))
    _folder(snapshot["root"])
    _folder(snapshot["work"])
    meter = snapshot["meter"]
    _require(type(meter) is dict and type(meter.get("generation")) is int)
    step = meter["generation"]
    # Each nonempty folder required a separate commit. / 每个非空目录至少独立提交过一次。
    folders = bool(snapshot["root"]) + bool(snapshot["work"])
    _require(0 <= step <= generation - folders and (folders or generation != step + 1))
    if step == 0:
        _require(meter == dict(generation=0, status="absent", result=None))
    else:
        app_manifest.parse(recovery_guest._METER, recovery_guest._PIN)
        meter_store._validate_state(meter, step, recovery_guest._METER, recovery_guest._PIN)
        _require(meter["identity"] == identity)
    data = (json.dumps(snapshot, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    _require(len(data) <= journal.MAX_BYTES)
    return data


def decode(data: bytes, generation: int) -> dict:
    _require(type(generation) is int and type(data) is bytes
             and 0 < len(data) <= journal.MAX_BYTES and data.isascii())
    try:
        snapshot = json.loads(data.decode("ascii"))
    except (ValueError, RecursionError):
        raise ValueError("invalid shared record") from None
    # Exact comparison also rejects duplicate keys. / 逐字节比较也会拒绝重复键。
    _require(encode(snapshot) == data and snapshot["generation"] == generation)
    return snapshot
