"""Synthetic receipt ledger for disposable host and emulated state experiments."""

import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple


LIMIT = 1024
QUESTION = "Show memory usage"


class Counts(NamedTuple):
    dispatches: int
    reads: int
    deductions: int


class Receipt(NamedTuple):
    request: str
    sequence: int
    result: str


class Interrupted(RuntimeError):
    pass


def _sample():
    """A fixed synthetic target. Never inspect the host."""
    return "fixture-memory-v1"


def _initialize(db, quota):
    """Shared disposable fixture schema. The caller owns the connection."""
    db.executescript(f"""
        CREATE TABLE policy (
            singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
            quota INTEGER NOT NULL CHECK(quota BETWEEN 0 AND {LIMIT}),
            spent INTEGER NOT NULL CHECK(spent BETWEEN 0 AND quota),
            revoked INTEGER NOT NULL CHECK(revoked IN (0, 1)),
            model_allowed INTEGER NOT NULL DEFAULT 1 CHECK(model_allowed IN (0, 1)),
            target_allowed INTEGER NOT NULL DEFAULT 1 CHECK(target_allowed IN (0, 1)),
            fresh INTEGER NOT NULL DEFAULT 1 CHECK(fresh IN (0, 1))
        );
        CREATE TABLE dispatch (
            request TEXT PRIMARY KEY NOT NULL,
            receipt INTEGER UNIQUE CHECK(receipt BETWEEN 1 AND {LIMIT}),
            result TEXT,
            CHECK((receipt IS NULL) = (result IS NULL))
        );
    """)
    db.execute("INSERT INTO policy(singleton, quota, spent, revoked) VALUES (1, ?, 0, 0)", (quota,))


@contextmanager
def experiment(quota):
    """One trusted operator, domain, task and grant epoch per disposable volume."""
    if type(quota) is not int or not 0 <= quota <= LIMIT:
        raise ValueError("invalid quota")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "state.sqlite"
        with closing(sqlite3.connect(path)) as db, db:
            _initialize(db, quota)
        # An opaque fixture handle stands in for a previously authenticated peer.
        session = object()
        yield _Volume(path.as_uri() + "?mode=rw", session), session


def _switch(column):
    """Only the harness selects these fixed policy columns, never a request."""
    def read(store):
        with store._transaction() as db:
            return db.execute(f"SELECT {column} FROM policy").fetchone()[0] == 1

    def write(store, value):
        with store._transaction() as db:
            db.execute(f"UPDATE policy SET {column} = ?", (int(value is True),))

    return property(read, write)


class _Volume:
    model_allowed = _switch("model_allowed")
    target_allowed = _switch("target_allowed")
    fresh = _switch("fresh")

    def __init__(self, uri, session):
        if type(session) is not object:
            raise PermissionError("session")
        self._uri = uri
        self._session = session

    @contextmanager
    def _transaction(self):
        with closing(sqlite3.connect(self._uri, uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def revoke(self):
        with self._transaction() as db:
            db.execute("UPDATE policy SET revoked = 1")

    @staticmethod
    def _counts(db):
        # Each dispatch row consumes exactly one logical unit.
        calls, reads, last = db.execute(
            "SELECT count(*), count(receipt), coalesce(max(receipt), 0) FROM dispatch"
        ).fetchone()
        spent, = db.execute("SELECT spent FROM policy").fetchone()
        if not (reads == last and calls == spent <= LIMIT):
            raise RuntimeError("inconsistent quota journal")
        return Counts(calls, reads, spent)

    def counts(self):
        """Operator diagnostic only."""
        with self._transaction() as db:
            return self._counts(db)

    def suggest(self, session, request, question, *, failure=None):
        return self._step(session, request, question, False, failure)

    def confirm(self, session, request, question, *, failure=None):
        """Simulate a trusted confirmation event for this exact suggestion."""
        return self._step(session, request, question, True, failure)

    def _step(self, session, request, question, confirm, failure):
        if session is not self._session:
            raise PermissionError("session")
        if type(request) is not str or not re.fullmatch("[a-z0-9-]{1,48}", request):
            raise ValueError("invalid request")
        if type(question) is not str or question != QUESTION:
            raise PermissionError("unknown intent")
        if failure not in (None, "before_commit", "after_commit"):
            raise ValueError("invalid failure point")
        with self._transaction() as db:
            quota, revoked, model, target, fresh = db.execute(
                "SELECT quota, revoked, model_allowed, target_allowed, fresh FROM policy"
            ).fetchone()
            if revoked or model != 1:
                raise PermissionError("dispatch grant")
            if fresh != 1:
                raise PermissionError("timeout")
            if confirm and target != 1:
                raise PermissionError("target grant")
            row = db.execute(
                "SELECT receipt, result FROM dispatch WHERE request = ?", (request,)
            ).fetchone()
            counts = self._counts(db)
            if confirm:
                if row is None:
                    raise PermissionError("missing suggestion")
                sequence, sample = row
                if sequence is None:
                    sequence = counts.reads + 1
                    sample = _sample()
                    db.execute("UPDATE dispatch SET receipt = ?, result = ? WHERE request = ?",
                               (sequence, sample, request))
                result = Receipt(request, sequence, sample)
            else:
                if row is None:
                    if counts.deductions >= quota:
                        raise PermissionError("quota")
                    db.execute("UPDATE policy SET spent = spent + 1")
                    db.execute("INSERT INTO dispatch(request) VALUES (?)", (request,))
                result = QUESTION
            if failure == "before_commit":
                raise Interrupted(failure)
        if failure == "after_commit":
            raise Interrupted(failure)
        return result
