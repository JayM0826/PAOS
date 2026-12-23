"""Trusted local task inbox. / 可信宿主的本地待办。"""

from contextlib import closing, contextmanager
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

from . import report_service, trial_service
from .budget import Ledger
from .runtime import _fingerprint


_SCHEMA = """CREATE TABLE tasks (
    id TEXT PRIMARY KEY CHECK(length(id)=64),
    action TEXT NOT NULL CHECK(action IN ('review_memory','monitor')),
    state TEXT NOT NULL CHECK(state IN ('OPEN','VOID'))
) STRICT, WITHOUT ROWID"""
_PAIR = """CREATE TABLE pair (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    generation BLOB NOT NULL CHECK(length(generation)=16)
) STRICT"""
_LIMIT = 512


def _check(value):
    if not value:
        raise ValueError("local task blocked")


def _path(ledger):
    _check(type(ledger) is str and os.name == "posix")
    path = Path(ledger)
    _check(path.is_absolute() and path.resolve() == path and not ledger.startswith("//"))
    info = path.parent.stat()
    _check(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFDIR | 0o700)
    return path.with_name(path.name + ".tasks")


def _generation(ledger):
    path = Path(ledger)
    _check(os.path.lexists(path))
    info = path.lstat()
    _check(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1
           and info.st_uid == os.geteuid())
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        rows = db.execute("SELECT generation FROM account WHERE singleton=1 LIMIT 2").fetchall()
        _check(len(rows) == 1 and type(rows[0][0]) is bytes and len(rows[0][0]) == 16)
        return rows[0][0]


@contextmanager
def _store(ledger, *, initialize=False, expected=None):
    path = _path(ledger)
    generation = _generation(ledger)
    _check(expected is None or generation == expected)
    _check(os.path.lexists(path))
    info = path.lstat()
    _check(info.st_mode == stat.S_IFREG | 0o600 and info.st_nlink == 1
           and info.st_uid == os.geteuid() and info.st_size <= 1 << 20)
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=3,
                                 isolation_level=None)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        if initialize:
            db.execute(_PAIR)
            db.execute("INSERT INTO pair VALUES(1, ?)", (generation,))
            db.execute(_SCHEMA)
        schema = db.execute("SELECT sql FROM sqlite_schema ORDER BY name LIMIT 3").fetchall()
        _check(schema == [(_PAIR,), (_SCHEMA,)])
        _check(db.execute("SELECT generation FROM pair").fetchall() == [(generation,)])
        rows = db.execute("SELECT id, action, state FROM tasks ORDER BY id LIMIT 513").fetchall()
        _check(len(rows) <= _LIMIT and all(re.fullmatch("[0-9a-f]{64}", key)
               and action in ("review_memory", "monitor") and state in ("OPEN", "VOID")
               for key, action, state in rows))
        yield db, rows
        _check(os.path.samestat(info, path.lstat()) and _generation(ledger) == generation)
        db.execute("COMMIT")


def list_tasks(ledger_path):
    """Include void records so operators can reconcile. / 保留作废记录供核对。"""
    with _store(ledger_path) as (_, rows):
        return tuple(dict(id=key, action=action, state=state) for key, action, state in rows)


def void_task(ledger_path, task_id, *, approve=False):
    _check(approve is True and type(task_id) is str and re.fullmatch("[0-9a-f]{64}", task_id))
    with _store(ledger_path) as (db, _):
        _check(db.execute("UPDATE tasks SET state='VOID' WHERE id=? AND state='OPEN'",
                          (task_id,)).rowcount == 1)
    return "VOID"


def _settled(ledger, invocation, binding, ceiling, charge):
    with ledger._transaction() as (db, _):
        row = db.execute("SELECT binding, ceiling, state, actual FROM intents WHERE invocation=?",
                         (invocation,)).fetchone()
        _check(row == (binding, ceiling, "SETTLED", charge))


def run_task(target, pressure, approval, review):
    """Only a fresh in-process answer can be reviewed. Never accept a pasted receipt.
    仅复核本进程新取得的建议，拒绝导入外部回执。
    """
    quote = report_service.run_report(target, pressure)
    config = quote["config"]
    trial_service.validate_approval(approval, config, target.ceiling)
    invocation = approval.invocation
    _check(callable(review) and re.fullmatch("[A-Za-z0-9._-]{1,64}", invocation))
    path = _path(approval.ledger)
    _check(Path(approval.key_file).resolve().parent != path.parent)
    fresh = not os.path.lexists(path)
    _check(fresh == (not os.path.lexists(approval.ledger)))
    if fresh:
        # Reserve the sidecar exclusively. An interrupted initialization blocks reuse.
        # 独占创建配套库，中断后禁止自动补建。
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    else:
        with _store(approval.ledger):
            pass
    ledger = Ledger(approval.ledger, approval.cap)
    binding = _fingerprint("memory-intent-v1", invocation, config, approval.cap)
    task_id = _fingerprint("local-memory-task-v1", ledger._generation.hex(), invocation)
    with ledger._transaction() as (db, _):
        _check(db.execute("SELECT 1 FROM intents WHERE invocation=?", (invocation,)).fetchone() is None)

    def check_pair(*, initialize=False):
        with _store(approval.ledger, initialize=initialize, expected=ledger._generation) as (_, rows):
            _check(len(rows) < _LIMIT and all(key != task_id for key, _, _ in rows))

    check_pair(initialize=fresh)
    result = report_service.run_report(target, pressure, approval, _ledger=ledger,
                                       _check_pair=check_pair)
    _check(type(result) is dict and result.keys() == {
        "scope", "config", "unit", "state", "advice", "charge", "remaining"})
    _check(result["scope"] == "external" and result["config"] == config
           and result["unit"] == "micro-USD" and result["state"] == "SETTLED"
           and type(result["charge"]) is int and 0 < result["charge"] <= target.ceiling
           and type(result["remaining"]) is int and 0 <= result["remaining"] <= approval.cap)
    action = report_service.validate_advice(result["advice"])
    _check(action == ("review_memory" if pressure == "low" else "monitor"))
    _settled(ledger, invocation, binding, target.ceiling, result["charge"])
    confirmation = _fingerprint("create-local-todo-v1", binding, task_id, action, result["charge"])
    start = time.monotonic()
    decision = review(dict(id=task_id, action=action, effect="create_local_todo",
                           config=config, confirm=confirmation))
    _check(type(decision) is str and decision == confirmation and 0 <= time.monotonic() - start < 300)
    _settled(ledger, invocation, binding, target.ceiling, result["charge"])
    with _store(approval.ledger, expected=ledger._generation) as (db, rows):
        _check(len(rows) < _LIMIT)
        db.execute("INSERT INTO tasks VALUES (?, ?, 'OPEN')", (task_id, action))
    return dict(id=task_id, action=action, state="OPEN")
