"""Desktop-only user profile and comparison history. / 桌面用户配置和比较记录。"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat


ROOT = Path("/persist/users")
UID = GID = 1101
MAX_BYTES = 512 * 1024
MAX_REPORTS = 512
_NAME = "reports.json"
_NOTES = "notes.json"
_NOTE_LIMIT = 1024
_NEXT = ".reports.next"
_WINNERS = {"desktop": "桌面", "edge": "边缘设备", "equal": "相同"}
_ALERTS = {"none": "无", "desktop": "桌面", "edge": "边缘设备", "both": "两端"}


class ReportError(RuntimeError):
    """A report cannot be trusted or its publication is uncertain. / 校验或发布失败。"""


def _require(ok):
    if not ok:
        raise ReportError("report rejected")


@contextmanager
def _guard():
    try:
        yield
    except (OSError, TypeError, KeyError, ValueError, RecursionError, OverflowError):
        raise ReportError("report unavailable") from None


def _row(number, winner, desktop, edge, low):
    _require(type(number) is int and 1 <= number <= MAX_REPORTS
             and type(winner) is str and winner in _WINNERS
             and all(type(n) is int and 0 <= n <= 768 for n in (desktop, edge))
             and type(low) is tuple and len(low) == 2 and all(type(flag) is bool for flag in low))
    # Winner and alerts use KiB before rounding. Equal MiB can mask a difference.
    # 优胜方和告警由原始 KiB 得出，取整后的 MiB 相同仍可能有差异。
    if desktop != edge:
        _require(winner == ("desktop" if desktop > edge else "edge"))
    alert = ("none", "desktop", "edge", "both")[low[0] + 2 * low[1]]
    return dict(number=number, winner=winner, desktop_mib=desktop, edge_mib=edge,
                desktop_low=low[0], edge_low=low[1], notification=alert,
                summary_en=(f"Available memory in MiB. Desktop {desktop}, Edge {edge}. "
                            f"Comparison {winner}. Below 20% {alert}."),
                summary_zh=(f"可用内存，桌面 {desktop} MiB，边缘设备 {edge} MiB。"
                            f"比较结果为{_WINNERS[winner]}。低于 20% 的设备为{_ALERTS[alert]}。"))


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _snapshot(domain, enrollment, reports):
    _require(all(type(value) is str and re.fullmatch("[0-9a-f]{64}", value)
                 for value in (domain, enrollment)))
    profile = dict(domain=domain, enrollment=enrollment, languages=["en", "zh"],
                   unit="MiB", low_percent=20, notify="local")
    data = dict(version=1, profile=profile, reports=reports)
    # Consistency check only. / 仅检测意外损坏。
    data["sha256"] = sha256(_json(data)).hexdigest()
    raw = _json(data) + b"\n"
    _require(len(raw) <= MAX_BYTES)
    return raw


def encode(domain, enrollment, rows):
    """Canonical test fixture encoding. / 生成规范测试数据。"""
    with _guard():
        _require(type(rows) is tuple and len(rows) <= MAX_REPORTS)
        records = tuple(_row(i, *row) for i, row in enumerate(rows, 1))
        return _snapshot(domain, enrollment, records)


def verify(raw, domain, enrollment, history):
    """Validate the complete byte stream against the Core. / 逐字节核对完整数据及核心历史。"""
    with _guard():
        _require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES
                 and type(history) is tuple and len(history) <= MAX_REPORTS)
        rows = json.loads(raw.decode("utf-8"))["reports"]
        _require(type(rows) is list and len(rows) == len(history))
        records = tuple(_row(i, winner, row["desktop_mib"], row["edge_mib"],
                             (row["desktop_low"], row["edge_low"]))
                        for i, (winner, row) in enumerate(zip(history, rows), 1))
        _require(raw == _snapshot(domain, enrollment, records))
        return records


@contextmanager
def _directory():
    import fcntl

    _require(os.geteuid() == UID and os.getegid() == GID
             and ROOT.resolve(strict=True) == ROOT)
    fd = os.open(ROOT, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY | os.O_CLOEXEC)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        info = os.fstat(fd)
        _require(info.st_uid == UID and info.st_gid == GID and info.st_mode == stat.S_IFDIR | 0o700
                 and os.path.samestat(info, ROOT.lstat()))
        yield fd
    finally:
        os.close(fd)


def _entries(directory):
    """Check entries without reading siblings. / 只校验同级文件的元数据。"""
    limits = {_NAME: MAX_BYTES, _NOTES: _NOTE_LIMIT, "files.json": 4096}
    entries = {}
    with os.scandir(directory) as files:
        for entry in files:
            name = entry.name
            _require(name in limits and name not in entries)
            info = os.stat(name, dir_fd=directory, follow_symlinks=False)
            _require(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1
                     and info.st_uid == UID and info.st_gid == GID
                     and 0 < info.st_size <= limits[name])
            entries[name] = info
    return entries


def _read(directory):
    entries = _entries(directory)
    if not entries:
        return None
    _require(_NAME in entries)
    fd = os.open(_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY,
                 dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        _require(info == entries[_NAME])
        raw = stream.read(MAX_BYTES + 1)
        _require(len(raw) == info.st_size)
        return raw


def _write(directory, raw):
    # An interrupted stage or a missing post-commit report blocks reopening.
    # 写入中断遗留的临时文件、核心提交后缺失的报告均阻止重新打开。
    fd = os.open(_NEXT, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory)
    with os.fdopen(fd, "wb") as stream:
        _require(stream.write(raw) == len(raw))
        stream.flush()
        os.fsync(fd)
        info = os.fstat(fd)
        _require(info.st_size == len(raw) and info.st_mode == stat.S_IFREG | 0o600
                 and info.st_uid == UID and info.st_gid == GID and info.st_nlink == 1)
    os.replace(_NEXT, _NAME, src_dir_fd=directory, dst_dir_fd=directory)
    os.fsync(directory)


class User:
    def __init__(self, device, book, raw, records):
        self._domain = device.domain
        self._enrollment = device.enrollment
        self._book = book
        self._raw = raw
        self._records = records
        self._blocked = False

    @property
    def count(self):
        return len(self._records)

    @property
    def latest(self):
        return self._records[-1].copy() if self._records else None

    def publish(self, number, winner, desktop_mib, edge_mib, *, low):
        _require(not self._blocked)
        self._blocked = True
        with _guard(), _directory() as directory:
            row = _row(number, winner, desktop_mib, edge_mib, low)
            rows = self._records + (row,)
            _require(number == len(rows) and self._book.history == tuple(r["winner"] for r in rows)
                     and _read(directory) == self._raw)
            raw = _snapshot(self._domain, self._enrollment, rows)
            _write(directory, raw)
        self._raw, self._records = raw, rows
        self._blocked = False
        return self.latest


def open_user(device, book):
    """Open after identity and Core recovery, never reconstruct samples.
    身份和核心恢复后再打开，不重新执行采样。
    """
    with _guard(), _directory() as directory:
        _require(getattr(book, "role", None) == "desktop")
        history = book.history
        raw = _read(directory)
        if raw is None:
            _require(type(device.boots) is int and device.boots == 1 and history == ())
            raw = encode(device.domain, device.enrollment, ())
            _write(directory, raw)
        records = verify(raw, device.domain, device.enrollment, history)
        return User(device, book, raw, records)
