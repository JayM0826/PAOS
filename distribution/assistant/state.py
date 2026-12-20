"""One boot task and a read-only recovery path. / 单次启动任务与只读恢复。"""
from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat

from ..fabric.jobs import MAX_KIB, MIN_KIB
from ..inference import budget


@dataclass(frozen=True, slots=True)
class Receipt:
    query: str
    desktop: int
    edge: int
    server: int
    status: str
    winner: str
    cost: int
    remaining: int


class StateError(RuntimeError):
    """Stop on rejected or uncertain state. / 状态被拒绝或结果不明时停止执行。"""


_TASK = """CREATE TABLE task (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    owner TEXT NOT NULL,
    generation BLOB NOT NULL,
    grant_state TEXT NOT NULL CHECK (grant_state IN ('PENDING','REVOKED')),
    query TEXT, desktop INTEGER, edge INTEGER, server INTEGER,
    status TEXT, winner TEXT, cost INTEGER, remaining INTEGER, checksum TEXT
) STRICT"""
_DIGEST = re.compile("[0-9a-f]{64}")
_ROLES = ("desktop", "edge", "server")


def _require(condition):
    if not condition:
        raise StateError("invalid assistant state")


def _validate(receipt):
    _require(type(receipt) is Receipt)
    _require(type(receipt.query) is str and receipt.query in ("compare", "show"))
    _require(type(receipt.status) is str and receipt.status in ("NORMAL", "LOW"))
    sizes = (receipt.desktop, receipt.edge, receipt.server)
    _require(all(type(size) is int and 0 <= size <= MAX_KIB for size in sizes))
    # The guest checks the exact total. Reject statuses impossible for any accepted total.
    # 来宾核对实际总量，回执只保留可用量，拒绝所有合法总量下均不成立的分级。
    _require(5 * receipt.edge < MAX_KIB if receipt.status == "LOW" else 5 * receipt.edge >= MIN_KIB)
    _require(type(receipt.winner) is str and receipt.winner == _ROLES[sizes.index(max(sizes))])
    _require(type(receipt.cost) is int and receipt.cost == 350)
    _require(type(receipt.remaining) is int and receipt.remaining == 650)


@contextmanager
def _storage():
    try:
        yield
    except (OSError, ValueError, sqlite3.Error, OverflowError):
        # A failed commit acknowledgement does not imply a rollback.
        # 提交确认失败时，不能推断事务已回滚。
        raise StateError("assistant storage unavailable") from None


def _layout(root, *, fresh=False):
    info = root.lstat()
    _require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
             and stat.S_IMODE(info.st_mode) == 0o700 and root.resolve(strict=True) == root)
    names = set() if fresh else {"state.db", "budget.db"}
    _require({item.name for item in root.iterdir()} == names)
    for name in names:
        info = (root / name).lstat()
        _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                 and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600
                 and 0 < info.st_size <= 1024 * 1024)
        # SQLite can create WAL sidecars even in mode=ro. Require rollback format first.
        # 只读连接也可能创建 WAL 辅助文件，打开数据库前先确认回滚日志格式。
        with (root / name).open("rb") as stream:
            header = stream.read(20)
        _require(header[:16] == b"SQLite format 3\x00" and header[18:20] == b"\x01\x01")


@contextmanager
def _database(path, schema, *, write=False):
    uri = path.as_uri() + ("?mode=rw" if write else "?mode=ro")
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None, timeout=2)) as db:
        db.execute("PRAGMA trusted_schema = OFF")
        if write:
            db.execute("PRAGMA synchronous = EXTRA")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        actual = db.execute("SELECT sql FROM sqlite_schema ORDER BY name LIMIT 3").fetchall()
        _require(actual == [(sql,) for sql in schema])
        _require(db.execute("PRAGMA quick_check(1)").fetchall() == [("ok",)])
        yield db
        if write:
            db.execute("COMMIT")


def _generation(ledger):
    accounts = ledger.execute("SELECT singleton,cap,generation FROM account LIMIT 2").fetchall()
    _require(len(accounts) == 1 and accounts[0][:2] == (1, 1000))
    generation = accounts[0][2]
    _require(type(generation) is bytes and len(generation) == 16)
    return generation


def _checksum(ledger, owner, generation, receipt):
    # Preserve the seven live decision bindings, including the transient HTTPS endpoint.
    # 留存七次决策绑定的校验值，包含当次 HTTPS 端点。
    _validate(receipt)
    rows = ledger.execute("""SELECT invocation,binding,ceiling,state,actual FROM intents
                             ORDER BY invocation LIMIT 8""").fetchall()
    expected = [f"assistant.eval.{n}" for n in range(1, 7)] + ["assistant." + receipt.query]
    _require([row[0] for row in rows] == sorted(expected))
    _require(all(type(row[1]) is str and _DIGEST.fullmatch(row[1])
                 and row[2:] == (320, "SETTLED", 50) for row in rows))
    _require(len({row[1] for row in rows}) == 7)
    data = (owner, generation.hex(), astuple(receipt), rows)
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode("ascii")).hexdigest()


class Store:
    """Only the originating desktop process has a live approval.
    只有发起任务的桌面进程持有本次批准。
    """

    def __init__(self, root: str, owner: str):
        _require(type(root) is str and os.path.isabs(root) and "\x00" not in root)
        _require(type(owner) is str and _DIGEST.fullmatch(owner))
        self._root = Path(root)
        self._owner = owner
        self._live = None
        self._used = False

    def begin(self) -> None:
        _require(not self._used)
        self._used = True
        with _storage():
            _layout(self._root, fresh=True)
            state = self._root / "state.db"
            os.close(os.open(state, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            account = self._root / "budget.db"
            budget.Ledger(str(account), 1000)
            with _database(account, (budget._ACCOUNT, budget._INTENTS)) as ledger:
                generation = _generation(ledger)
                _require(ledger.execute("SELECT 1 FROM intents LIMIT 1").fetchone() is None)
            with _database(state, (), write=True) as db:
                db.execute(_TASK)
                db.execute("""INSERT INTO task (id,owner,generation,grant_state)
                              VALUES(1,?,?,'PENDING')""", (self._owner, generation))
            _layout(self._root)
            self._live = (os.getpid(), generation)

    @contextmanager
    def _read(self, *, write=False):
        with _storage():
            _layout(self._root)
            # Keep the budget snapshot locked through the task commit.
            # 任务提交完成前保持预算账本的读事务。
            with _database(self._root / "budget.db", (budget._ACCOUNT, budget._INTENTS)) as ledger:
                generation = _generation(ledger)
                with _database(self._root / "state.db", (_TASK,), write=write) as db:
                    rows = db.execute("SELECT * FROM task LIMIT 2").fetchall()
                    _require(len(rows) == 1 and rows[0][:3] == (1, self._owner, generation))
                    yield db, ledger, generation, rows[0][3:]

    def authorized(self) -> bool:
        if self._live is None:
            return False
        try:
            with self._read() as (_, _, generation, row):
                _require(self._live == (os.getpid(), generation) and row == ("PENDING",) + (None,) * 9)
            return True
        except StateError:
            self._live = None
            return False

    def commit(self, receipt: Receipt) -> None:
        live, self._live = self._live, None
        _require(live is not None)
        with self._read(write=True) as (db, ledger, generation, row):
            _require(live == (os.getpid(), generation) and row == ("PENDING",) + (None,) * 9)
            digest = _checksum(ledger, self._owner, generation, receipt)
            changed = db.execute("""UPDATE task SET grant_state='REVOKED',
                query=?,desktop=?,edge=?,server=?,status=?,winner=?,cost=?,remaining=?,checksum=?
                WHERE id=1 AND grant_state='PENDING'""", (*astuple(receipt), digest)).rowcount
            _require(changed == 1)

    def restore(self) -> Receipt:
        self._used = True
        self._live = None
        with self._read() as (_, ledger, generation, row):
            _require(row[0] == "REVOKED")
            receipt = Receipt(*row[1:-1])
            _require(row[-1] == _checksum(ledger, self._owner, generation, receipt))
            return receipt
