"""Single-host receipt journal for simulated memory.indicate. / 单宿主模拟指示回执。"""
from contextlib import contextmanager
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory

from . import advice, reports


_MAX = 1 << 20
_NAME = "receipts.json"


def _require(ok):
    if not ok:
        raise PermissionError("indicator journal blocked")


def _owner(scope):
    _require(type(scope) is advice.Observation)
    return [scope.domain, scope.enrollment, scope.edge_device]


def _encode(owner, rows):
    data = dict(schema="paos.simulated.indicator.v1", owner=owner, rows=rows)
    data["sha256"] = sha256(json.dumps(data, sort_keys=True).encode("ascii")).hexdigest()
    return (json.dumps(data, sort_keys=True) + "\n").encode("ascii")


def _validate(owner, rows):
    _require(type(rows) is list and len(rows) <= reports.MAX_REPORTS)
    last = 0
    for index, row in enumerate(rows):
        _require(type(row) is dict and row.keys() == {"observation", "state", "status", "receipt"})
        scope = advice.Observation(**row["observation"])
        _require(_owner(scope) == owner and last < scope.number and scope.sampled_ns < 2**63)
        last = scope.number
        state, status = row["state"], row["status"]
        token = f"{scope.session} {last:08x}"
        if state == "matched":
            _require(status in ("LOW", "NORMAL") and row["receipt"] == [
                f"ACK {token} {status}", f"STATE {token} {status}", f"HEALTH {token} {status} OK"])
        else:
            _require(row["receipt"] is None and
                     ((state == "revoked" and status is None) or
                      (state == "uncertain" and status in ("LOW", "NORMAL") and index == len(rows)-1)))


def _publish(fd, owner, rows):
    _validate(owner, rows)
    raw = _encode(owner, rows)
    _require(len(raw) <= _MAX)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open("pending", flags, 0o600, dir_fd=fd), "wb") as out:
        _require(out.write(raw) == len(raw))
        out.flush()
        os.fsync(out.fileno())
    os.replace("pending", _NAME, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


def _directory(root):
    _require(isinstance(root, Path) and root.is_absolute() and root.resolve(strict=True) == root)
    info = root.lstat()
    _require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFDIR | 0o700)
    return info


@contextmanager
def _locked(root, owner, *, create=False):
    _require(sys.platform == "linux" and os.geteuid() != 0)
    import fcntl
    if create:
        _directory(root.parent)
        root.mkdir(mode=0o700)
    info = _directory(root)
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        _require(os.path.samestat(info, os.fstat(fd)))
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if create:
            _publish(fd, owner, [])
            parent = os.open(root.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
        with os.scandir(fd) as entries:
            first = next(entries, None)
            _require(first is not None and first.name == _NAME and next(entries, None) is None)
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
        before = os.stat(_NAME, dir_fd=fd, follow_symlinks=False)
        _require(stat.S_ISREG(before.st_mode))
        with os.fdopen(os.open(_NAME, flags, dir_fd=fd), "rb") as stream:
            info = os.fstat(stream.fileno())
            _require(os.path.samestat(before, info) and info.st_uid == os.geteuid()
                     and info.st_mode == stat.S_IFREG | 0o600
                     and info.st_nlink == 1 and 0 < info.st_size <= _MAX)
            raw = stream.read(_MAX+1)
            _require(len(raw) == info.st_size)
        try:
            rows = json.loads(raw)["rows"]
            _validate(owner, rows)
        except (TypeError, KeyError, ValueError, RecursionError):
            raise PermissionError("invalid indicator journal") from None
        _require(raw == _encode(owner, rows))
        yield fd, rows
    finally:
        os.close(fd)


def initialize(root: Path, scope: advice.Observation):
    """Explicit enrollment only. Never recreate on recovery. / 仅初次登记，恢复时禁止重建。"""
    with _locked(root, _owner(scope), create=True):
        pass


def inspect(root, scope):
    """Return the exact stored observation's outcome without any action. / 只读核对原观测。"""
    with _locked(root, _owner(scope)) as (_, rows):
        for row in rows:
            if row["observation"]["number"] == scope.number:
                _require(row["observation"] == asdict(scope))
                return row
        raise LookupError("no recorded action")


def _admit(rows, scope):
    if rows:
        _require(rows[-1]["state"] != "uncertain" and rows[-1]["observation"]["number"] < scope.number)


def revoke(root, scope):
    """Burn the ordinal before dispatch. / 交付前永久作废该序号。"""
    owner = _owner(scope)
    with _locked(root, owner) as (fd, rows):
        _admit(rows, scope)
        rows.append(dict(observation=asdict(scope), state="revoked", status=None, receipt=None))
        _publish(fd, owner, rows)


def deliver(root, scope, review):
    """Only a live, independently granted review can cross the simulated boundary.
    仅独立获准且仍有效的审核可以执行模拟交付。
    """
    owner = _owner(scope)
    with _locked(root, owner) as (fd, rows):
        _admit(rows, scope)
        _require(type(review) is advice.Review and review.phase == "granted")
        review._check(scope)
        row = dict(observation=asdict(scope), state="uncertain", status=review._status, receipt=None)
        rows.append(row)
        _publish(fd, owner, rows)
        # Review rechecks freshness and revocation after the durable write.
        # 持久写入后，原审核会再次复查时效与撤销状态。
        actual = review.deliver(scope)
        row.update(state="matched", receipt=list(actual))
        _publish(fd, owner, rows)
        return row


def _approved(scope, raw, history):
    review = advice.Review(scope)
    suggestion = review.propose(scope, raw, history)
    review.grant_indicator(scope, suggestion, "LOW")
    return review


def run_demo():
    scope, raw, history = advice._example(True)
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / "journal"
        initialize(root, scope)
        deliver(root, scope, _approved(scope, raw, history))
        row = inspect(root, scope)
        try:
            deliver(root, scope, _approved(scope, raw, history))
        except PermissionError:
            return dict(scope="offline", recovered=row["state"], receipts=len(row["receipt"]),
                        replay="denied", device_writes=0, external_calls=0)
        raise RuntimeError("duplicate simulated action")


if __name__ == "__main__":
    print(json.dumps(run_demo(), sort_keys=True))
