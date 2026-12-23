"""Stopped lab pair, caller holds the session lock. / 仅限停机实验卷对，调用方持会话锁。"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from time import time_ns

from . import audit, lifetime, provision


class ConsentError(RuntimeError):
    """No authority to renew. / 无续期权限。"""


def _require(condition):
    if not condition:
        raise ConsentError("renewal consent denied")


def _pair(root, checkpoint, stack):
    folder = root / "volumes"
    window = provision.LaunchWindow("once")
    files, dates = provision._pair(stack, folder, checkpoint["pins"], False, False, window,
                                   renewal=True)
    stamps, bindings = {}, set()
    for role in provision.ROLES:
        path = folder / (role + ".img")
        fd, stamp = audit._snapshot(stack, path, checkpoint["pins"][role])
        stamps[role] = stamp
        domain, binding = provision.enrollment(fd, role)
        bindings.add(binding)
        session = audit.reader._listing(fd, "/session", audit.reader._SESSION)
        raw = audit._read(fd, "/session/", session, "identity.json")
        record = audit._record(raw, role, domain, binding)
        _require(record.boots == checkpoint["boots"]
                 and audit.identity.Identity(record).device == checkpoint["devices"][role]
                 and (role != "desktop" or record.grant == checkpoint["allowed"])
                 and (role != "desktop" or record.grant or checkpoint["completed"] == 0
                      or record.revision >= record.boots + 2))
    _require(len(bindings) == 2)
    for role, source in files.items():
        path = folder / (role + ".img")
        _require(stamps[role] == audit._stamp(path.lstat()) == audit._stamp(os.fstat(source)))
    return dates, window._previous


def inspect(root: Path, build: str) -> dict:
    """Return only public bindings and a UTC lifetime. / 仅返回公开绑定与 UTC 有效期。"""
    from .run import prior

    try:
        with ExitStack() as stack:
            start = time_ns()
            _require(not any(os.path.lexists(root / name) for name in ("pending", "next", "demo-final.json")))
            path = root / "checkpoint.json"
            info = path.lstat()
            state = prior(root, build)
            dates, floor = _pair(root, state, stack)
            _require(audit._stamp(info) == audit._stamp(path.lstat()))
            end = time_ns()
            _require(end >= max(start, floor, info.st_mtime_ns))
            now = lifetime.utc_second(end // 10**9)
            try:
                budget = lifetime.preflight("once", dates, now=now, previous=start // 10**9)
            except lifetime.RenewalRequired as short:
                budget = short.budget
            pair = "".join(state["pins"][role] for role in provision.ROLES)
            return dict(state, epoch=sha256(pair.encode("ascii")).hexdigest(),
                        observed_utc=now, credential_expires_utc=budget.expires_at,
                        remaining_seconds=budget.remaining_seconds)
    except (RuntimeError, ValueError, TypeError, KeyError, IndexError, OSError,
            AttributeError, OverflowError, subprocess.SubprocessError):
        raise ConsentError("stopped pair unavailable") from None


def _request(status, issued, nonce):
    _require(status["allowed"] is False)
    fields = {name: value for name, value in status.items()
              if name not in ("observed_utc", "remaining_seconds")}
    return dict(fields, scope="renew-stopped-lab-pair-v1", issued_utc=issued,
                expires_utc=min(issued + 300, status["credential_expires_utc"]), nonce=nonce)


def request(root: Path, build: str) -> dict:
    status = inspect(root, build)
    return _request(status, status["observed_utc"], secrets.token_hex(32))


def _canonical(value):
    _require(type(value) is dict)
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    except (ValueError, TypeError, RecursionError):
        raise ConsentError("invalid consent request") from None


def fingerprint(request_dict: dict) -> str:
    return sha256(_canonical(request_dict)).hexdigest()


def validate(request_dict: dict, root: Path, build: str, confirmation: str) -> None:
    """Local explicit confirmation only. Caller commits consumption under lock.
    仅核对本地显式确认，调用方在持锁时持久化消费记录。
    """
    _require(type(confirmation) is str and confirmation == fingerprint(request_dict))
    issued, nonce = request_dict.get("issued_utc"), request_dict.get("nonce")
    _require(type(issued) is int and issued > 0 and type(nonce) is str
             and re.fullmatch("[a-f0-9]{64}", nonce))
    before = time_ns()
    _require(issued <= before // 10**9)
    status = inspect(root, build)
    expected = _request(status, issued, nonce)
    after = time_ns()
    _require(before <= after and before // 10**9 <= status["observed_utc"] <= after // 10**9
             and after // 10**9 < expected["expires_utc"]
             and _canonical(request_dict) == _canonical(expected))
