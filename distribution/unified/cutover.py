"""Offline pair replacement under run.locked, Linux private lab only.
仅在 Linux 私有实验目录持有 run.locked 时离线切换双卷。
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from ..constellation.machines import local, require
from . import run


def _bytes(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode("ascii")


def _retired(root, checkpoint):
    return root / ("retired-" + hashlib.sha256(_bytes(checkpoint)).hexdigest())


def guard(root, checkpoint=None):
    """Never reconcile at launch. / 启动时禁止自动对账。"""
    require(not os.path.lexists(root / "cutover.json"), "offline reconciliation required")
    if checkpoint is not None:
        require(not os.path.lexists(_retired(root, checkpoint)), "retired checkpoint")


def _sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _move(source, dest):
    # Linux renameat2(AT_FDCWD, ..., RENAME_NOREPLACE), including empty targets.
    # 禁止覆盖既有目录，即使目标为空。
    rename = ctypes.CDLL(None).renameat2
    require(rename(-100, os.fsencode(source), -100, os.fsencode(dest), 1) == 0,
            "exclusive rename failed")
    _sync(dest.parent)


def _publish(path, value, *, replace=False):
    # Unpublished partial writes can never be interpreted as an intent.
    # 未发布的临时文件不参与对账。
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(stream.name)
    try:
        with stream:
            stream.write(_bytes(value))
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(tmp, path)
            _sync(path.parent)
        else:
            _move(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _check(root, old, pins):
    require(type(old) is dict and type(old.get("pins")) is dict and type(pins) is dict,
            "invalid cutover")
    for pair in (old["pins"], pins):
        require(pair.keys() == {"desktop", "edge"} and all(
            type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in pair.values()),
            "invalid pins")
    require(len(set(old["pins"].values()) | set(pins.values())) == 4, "partial renewal")
    new = dict(old, pins=pins)
    actual = run.prior(root, old.get("build"))
    require(_bytes(actual) in (_bytes(old), _bytes(new)), "checkpoint drift")
    require(not os.path.lexists(_retired(root, new)), "retired target")
    return new, _bytes(actual) == _bytes(new)


def _validate(path, pins, validate_pair):
    local(path, directory=True)
    info = path.lstat()
    require(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.geteuid(),
            "private pair required")
    require(validate_pair(path, pins.copy()) is None, "invalid pair")


def promote(root, old_checkpoint, new_pins, validate_pair):
    guard(root, old_checkpoint)
    _, committed = _check(root, old_checkpoint, new_pins)
    require(not committed, "already committed")
    _validate(root / "volumes", old_checkpoint["pins"], validate_pair)
    _validate(root / "replacement", new_pins, validate_pair)
    _sync(root / "replacement")
    _sync(root)
    _publish(root / "cutover.json", dict(old=old_checkpoint, pins=new_pins))
    return recover(root, validate_pair)


def recover(root, validate_pair):
    """Only the three ordered directory layouts can advance.
    仅允许按顺序形成的三种目录布局继续前进。
    """
    marker = root / "cutover.json"
    require(local(marker) <= 4096, "invalid intent")
    info = marker.lstat()
    require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid(),
            "private intent required")
    raw = marker.read_bytes()
    intent = json.loads(raw)
    require(type(intent) is dict and intent.keys() == {"old", "pins"} and _bytes(intent) == raw,
            "invalid intent")
    old, pins = intent["old"], intent["pins"]
    new, committed = _check(root, old, pins)
    live, stage, retired = root / "volumes", root / "replacement", _retired(root, old)
    active, waiting, saved = map(os.path.lexists, (live, stage, retired))
    require(active + waiting + saved == 2 and (not committed or not waiting), "ambiguous cutover")
    _validate(retired if saved else live, old["pins"], validate_pair)
    _validate(stage if waiting else live, pins, validate_pair)
    _sync(root)
    if not saved:
        _move(live, retired)
    if waiting:
        _move(stage, live)
        _validate(retired, old["pins"], validate_pair)
        _validate(live, pins, validate_pair)
    if not committed:
        _, changed = _check(root, old, pins)
        require(not changed, "unexpected checkpoint change")
        _publish(root / "checkpoint.json", new, replace=True)
    require(_bytes(run.prior(root, old["build"])) == _bytes(new), "commit failed")
    marker.unlink()
    _sync(root)
    return new
