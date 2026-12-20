"""Local micro-USD reservations. No provider calls or payments.
本地整数微美元预留，不调用供应商或执行付款。
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import sqlite3
import stat


class BudgetError(ValueError):
    """A rejected operation conveys no permission to send or retry."""


class BudgetUncertain(BudgetError):
    """Commit unconfirmed. Reconcile before acting. / 提交结果未知，须先对账。"""


_MAX = (1 << 63) - 1
_ACCOUNT = """CREATE TABLE account (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    cap INTEGER NOT NULL CHECK (cap >= 0),
    generation BLOB NOT NULL CHECK (length(generation) = 16)
) STRICT"""
_INTENTS = """CREATE TABLE intents (
    invocation TEXT PRIMARY KEY,
    binding TEXT NOT NULL CHECK (length(binding) = 64),
    ceiling INTEGER NOT NULL CHECK (ceiling >= 0),
    state TEXT NOT NULL CHECK (state IN ('RESERVED','CANCELED','STARTED','SETTLED')),
    actual INTEGER CHECK (
        (state = 'SETTLED' AND actual IS NOT NULL AND actual BETWEEN 0 AND ceiling)
        OR (state <> 'SETTLED' AND actual IS NULL)
    )
) STRICT, WITHOUT ROWID"""


def _amount(value: int) -> None:
    if type(value) is not int or not 0 <= value <= _MAX:
        raise BudgetError("invalid amount")


def _invocation(invocation: str) -> None:
    if type(invocation) is not str or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", invocation):
        raise BudgetError("invalid invocation")


def _validate(invocation: str, binding: str) -> None:
    _invocation(invocation)
    if type(binding) is not str or not re.fullmatch(r"[0-9A-Fa-f]{64}", binding):
        raise BudgetError("invalid binding")


def _plain_file(path: Path) -> None:
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & 0x400):
        raise BudgetError("expected a dedicated file")


def _remaining(db, cap):
    # Derive the balance from the intents instead of trusting a separate mutable total.
    # 直接根据调用记录计算余额，避免单独维护的计数器与记录不一致。
    used, = db.execute("""SELECT coalesce(sum(
        CASE WHEN state = 'SETTLED' THEN actual ELSE ceiling END
    ), 0) FROM intents WHERE state <> 'CANCELED'""").fetchone()
    if type(used) is not int or not 0 <= used <= cap:
        raise BudgetError("inconsistent balance")
    return cap - used


@dataclass(frozen=True, slots=True, repr=False)
class Ledger:
    """One trusted private directory and one fixed cap per account.
    每个账户使用一个可信私有目录和固定预算上限。
    """
    path: str
    cap: int
    _generation: bytes = field(init=False)

    def __post_init__(self):
        _amount(self.cap)
        if (type(self.path) is not str or not self.path or "\x00" in self.path
                or self.path == ":memory:" or self.path.lower().startswith(("file:", "\\\\", "//"))):
            raise BudgetError("invalid ledger path")
        try:
            path = Path(self.path).absolute()
            if ".." in path.parts or path.parent.resolve(strict=True) != path.parent:
                raise BudgetError("invalid ledger directory")
            object.__setattr__(self, "path", str(path))
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                fresh = False
            else:
                os.close(fd)
                fresh = True
        except (OSError, UnicodeError, RuntimeError, OverflowError):
            raise BudgetError("cannot open ledger") from None
        with self._transaction(fresh=fresh):
            pass  # Validate even a reopened ledger before returning it to the caller.

    @contextmanager
    def _transaction(self, *, fresh=False):
        try:
            path = Path(self.path)
            _plain_file(path)
            # No creation on reopen. Serialize the check and mutation across processes.
            # 重开禁止新建文件。跨进程串行化检查与写入。
            uri = path.as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=3, isolation_level=None)) as db:
                db.execute("PRAGMA trusted_schema = OFF")
                db.execute("PRAGMA synchronous = FULL")
                db.execute("BEGIN IMMEDIATE")
                if fresh:
                    db.execute(_ACCOUNT)
                    db.execute(_INTENTS)
                    db.execute("INSERT INTO account VALUES(1, ?, randomblob(16))", (self.cap,))
                schema = db.execute("SELECT sql FROM sqlite_schema ORDER BY name LIMIT 3").fetchall()
                if schema != [(_ACCOUNT,), (_INTENTS,)]:
                    raise BudgetError("unexpected ledger schema")
                account = db.execute("SELECT cap, generation FROM account WHERE singleton=1").fetchone()
                if not account or account[0] != self.cap:
                    raise BudgetError("ledger cap mismatch")
                if not hasattr(self, "_generation"):
                    object.__setattr__(self, "_generation", account[1])
                elif self._generation != account[1]:
                    raise BudgetError("ledger replaced")
                # Recheck even on an old handle, before permitting a new dispatch.
                # 旧句柄也必须在派发前复核账本。
                yield db, _remaining(db, self.cap)
                # The write may already be durable when the acknowledgement fails.
                # 提交回执可能在落盘后丢失。不要推断事务未生效或自动补偿。
                try:
                    db.execute("COMMIT")
                except (sqlite3.Error, OSError, UnicodeError, OverflowError):
                    raise BudgetUncertain("ledger commit unconfirmed") from None
        except (sqlite3.Error, OSError, UnicodeError, OverflowError):
            raise BudgetError("ledger unavailable") from None

    def remaining(self) -> int:
        with self._transaction() as (_, balance):
            return balance

    def state(self, invocation: str) -> str:
        _invocation(invocation)
        with self._transaction() as (db, _):
            row = db.execute("SELECT state FROM intents WHERE invocation=?", (invocation,)).fetchone()
            if not row:
                raise BudgetError("unknown invocation")
            return row[0]

    def reserve(self, invocation: str, binding: str, ceiling: int) -> None:
        _validate(invocation, binding)
        _amount(ceiling)
        with self._transaction() as (db, balance):
            if ceiling > balance:
                raise BudgetError("insufficient budget")
            changed = db.execute("""INSERT INTO intents VALUES(?, ?, ?, 'RESERVED', NULL)
                ON CONFLICT(invocation) DO NOTHING""", (invocation, binding, ceiling)).rowcount
            if changed != 1:
                raise BudgetError("invocation already used")

    def _advance(self, invocation, binding, target):
        _validate(invocation, binding)
        with self._transaction() as (db, _):
            changed = db.execute("""UPDATE intents SET state=?
                WHERE invocation=? AND binding=? AND state='RESERVED'""",
                                 (target, invocation, binding)).rowcount
            if changed != 1:
                raise BudgetError("reservation required")

    def cancel(self, invocation: str, binding: str) -> None:
        self._advance(invocation, binding, "CANCELED")

    def start(self, invocation: str, binding: str) -> None:
        self._advance(invocation, binding, "STARTED")

    def settle(self, invocation: str, binding: str, actual: int) -> None:
        _validate(invocation, binding)
        _amount(actual)
        with self._transaction() as (db, _):
            row = db.execute("""SELECT state, actual, ceiling FROM intents
                WHERE invocation=? AND binding=?""", (invocation, binding)).fetchone()
            if row and row[:2] == ("SETTLED", actual):
                return
            if not row or row[0] != "STARTED" or actual > row[2]:
                raise BudgetError("unconfirmed settlement")
            db.execute("UPDATE intents SET state='SETTLED', actual=? WHERE invocation=?",
                       (actual, invocation))
