"""Isolated SQLite cost probe for the structural check during pilot writes.

All rows are synthetic. No stream here represents a completed pilot run.
Use the Rust history_scale test to exercise real mock invocations and exports.
"""

from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from statistics import median
from time import perf_counter_ns


ROOT = Path(__file__).resolve().parents[1]
TARGET = ("demo", "run:" + "1" * 64)


def query():
    """Fail on query drift rather than time an out-of-date copy."""
    source = (ROOT / "crates/paos-core/src/history.rs").read_text(encoding="utf-8")
    predicate = re.findall(r'const INVALID_STREAM: &str = "([^"]+)";', source)
    statement = re.findall(r'"(SELECT s\.last_sequence,s\.history_complete FROM event_streams s'
                           r'[^"]+?HAVING NOT \(\{INVALID_STREAM\}\))"', source)
    if len(statement) != 1 or len(predicate) != 1:
        raise RuntimeError("review the current pilot stream query before measuring")
    return statement[0].replace("{INVALID_STREAM}", predicate[0])


def append(db, key, start, end, offset=0):
    if start == 1:
        db.execute("INSERT INTO event_streams VALUES(?,?,0,1)", key)
    for seq in range(start, end + 1):
        db.execute("UPDATE event_streams SET last_sequence=? WHERE domain_id=? AND source_id=?",
                   (seq, *key))
        db.execute("INSERT INTO lifecycle_events VALUES(?,?,?,?,?,?,?,?)", (
            f"event:{seq + offset:064x}", *key, seq,
            "run.created" if seq == 1 else "run.state_changed",
            "2026-01-01T00:00:00Z", "id:test", "{}",
        ))


def sample(db, sql, size, unrelated):
    def read():
        if db.execute(sql, TARGET).fetchall() != [(size, 1)]:
            raise RuntimeError("unexpected structural result")

    steps = 0

    def count():
        nonlocal steps
        steps += 1
        return 0

    for _ in range(3):
        read()
    db.set_progress_handler(count, 1)
    try:
        read()
    finally:
        db.set_progress_handler(None, 0)
    timings = []
    for _ in range(21):
        start = perf_counter_ns()
        read()
        timings.append(perf_counter_ns() - start)
    return {"target_rows": size, "other_rows": unrelated, "vm_steps": steps,
            "median_us": median(timings) / 1000}


def measure():
    sql = query()
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript((ROOT / "pilot/schema.sql").read_text(encoding="utf-8"))
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO domains VALUES(?,?,?,?,?)", ("demo", "mock", 1, 1, 1))
        plans = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + sql, TARGET)]
        append(db, TARGET, 1, 7)
        results = [sample(db, sql, 7, 0)]
        for i in range(1000):
            append(db, ("demo", f"run:{i + 33:064x}"), 1, 10, 10000 + i * 10)
        results.append(sample(db, sql, 7, 10000))
        previous = 7
        for size in (64, 1024, 10000):
            append(db, TARGET, previous + 1, size)
            results.append(sample(db, sql, size, 10000))
            previous = size
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise RuntimeError("inconsistent fixture keys")
        db.rollback()
    return {"synthetic_only": True, "sqlite": sqlite3.sqlite_version, "query_plan": plans,
            "sql_sha256": hashlib.sha256(sql.encode()).hexdigest(), "samples": results}


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
