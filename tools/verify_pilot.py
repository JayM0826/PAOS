#!/usr/bin/env python3
"""Independent stdlib policy oracle and SQLite smoke checks for PILOT-001.

Not a Rust test, not a production implementation, not PAOS CTS evidence.
Does not execute a model, arbitrary code, hardware, network or real payment.
"""
import json
import re
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "pilot"
SPEC = ROOT / "spec"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def decision(case):
    r, c, g = (case[k] for k in ("request", "context", "grant"))
    if any(not re.fullmatch(r"[a-zA-Z0-9:._-]{1,96}", r[key]) for key in (
        "id", "domain_id", "actor_id", "grant_id", "capability_id", "capability_version", "task_id"
    )) or r["unit"] != "celsius":
        return "INVALID_ARGUMENT"
    if r["actor_id"] != c["authenticated_actor"]:
        return "UNAUTHENTICATED"
    bindings = (
        (r["domain_id"], c["domain_id"], g["domain_id"]),
        (r["grant_id"], g["id"]), (r["actor_id"], g["subject_id"]),
        (g["issuer_id"], c["issuer_id"]), (g["audience_id"], c["provider_id"]),
        (r["capability_id"], c["capability_id"], g["capability_id"]),
        (r["task_id"], c["task_id"], g["task_id"]),
    )
    if not c["all_active"] or any(len(set(group)) != 1 for group in bindings):
        return "PERMISSION_DENIED"
    if g["revoked"]:
        return "REVOKED"
    if len({r["capability_version"], c["capability_version"], g["capability_version"]}) != 1:
        return "VERSION_MISMATCH"
    if (g["epoch"], g["term"]) != (c["epoch"], c["term"]):
        return "STALE_EPOCH"
    if not g["not_before"] <= c["now"] < g["expires_at"]:
        return "EXPIRED"
    if case["new_call"] and not 0 <= g["calls"] < g["max_calls"]:
        return "RESOURCE_EXHAUSTED"
    return "ALLOW"


def verify_vectors():
    suite = json.loads((PILOT / "policy-vectors.json").read_text(encoding="utf-8"))
    errors = set(json.loads((SPEC / "contract.json").read_text(encoding="utf-8"))["error_codes"])
    for case in suite["cases"]:
        require(case["expected"] in errors | {"ALLOW"}, "unknown error")
        actual = decision(case)
        require(actual == case["expected"], f"{case['id']}: {actual} != {case['expected']}")
    print(f"PASS independent Python oracle: {len(suite['cases'])} policy vectors")
    return suite["cases"][0]


def connect(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("PRAGMA foreign_keys=ON")
    require(db.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal", "WAL unavailable")
    db.execute("PRAGMA synchronous=FULL")
    require(db.execute("PRAGMA synchronous").fetchone()[0] == 2, "FULL unavailable")
    return db


def expect_constraint(db, sql, args=()):
    try:
        db.execute(sql, args)
    except sqlite3.IntegrityError:
        return
    raise AssertionError("constraint did not reject: " + sql)


def verify_sql(base):
    with tempfile.TemporaryDirectory(prefix="paos-pilot-") as temp:
        path = Path(temp) / "pilot.db"
        db = connect(path)
        db.executescript("BEGIN IMMEDIATE;\n" + (PILOT / "schema.sql").read_text(encoding="utf-8") + "\nCOMMIT;")
        db.executescript("BEGIN IMMEDIATE;\n" + (PILOT / "seed.sql").read_text(encoding="utf-8") + "\nCOMMIT;")
        g, r = base["grant"], base["request"]
        db.execute("INSERT INTO metadata VALUES ('version','pilot-1')")
        keys = ("id", "domain_id", "issuer_id", "subject_id", "audience_id", "capability_id", "capability_version", "task_id", "epoch", "term", "not_before", "expires_at", "max_calls")
        db.execute("INSERT INTO grants (" + ",".join(keys) + ") VALUES (" + ",".join("?" for _ in keys) + ")", tuple(g[k] for k in keys))
        expect_constraint(db, "UPDATE grants SET expires_at=not_before")
        expect_constraint(db, "UPDATE grants SET calls=max_calls+1")
        expect_constraint(db, "UPDATE grants SET subject_id='principal:missing'")
        run = "run:" + r["id"]
        # Simulate the atomic, read-only mock transaction and abort before commit.
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE grants SET calls=calls+1")
        db.execute("INSERT INTO runs VALUES (?,?,?,'queued')", (run,r["task_id"],r["domain_id"]))
        db.close()  # rollback uncommitted state
        db = connect(path)
        require(db.execute("SELECT calls FROM grants").fetchone()[0] == 0, "rollback lost quota")
        require(db.execute("SELECT count(*) FROM runs").fetchone()[0] == 0, "rollback left run")
        # Completed local mock, not a test of an external effect or Rust binary.
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE grants SET calls=calls+1")
        db.execute("INSERT INTO runs VALUES (?,?,?,'succeeded')", (run,r["task_id"],r["domain_id"]))
        vals = (r["id"],r["domain_id"],run,r["task_id"],r["actor_id"],r["grant_id"],r["capability_id"],r["capability_version"],r["unit"])
        payload = json.dumps({"temperature":25.3,"unit":"celsius","simulated":True})
        db.execute("INSERT INTO invocations VALUES (?,?,?,?,?,?,?,?,?,'succeeded',?)", (*vals,payload))
        db.execute("INSERT INTO audit(timestamp,actor_id,domain_id,request_id,action,outcome) VALUES (101,?,?,?,'invocation.complete','SIMULATED')", (r["actor_id"],r["domain_id"],r["id"]))
        db.execute("COMMIT")
        expect_constraint(db, "INSERT INTO invocations VALUES (?,?,?,?,?,?,?,?,?,'succeeded',?)", (*vals,payload))
        expect_constraint(db, "UPDATE invocations SET result_json=NULL")
        expect_constraint(db, "UPDATE audit SET outcome='ALTERED'")
        expect_constraint(db, "DELETE FROM audit")
        db.close()
        db = connect(path)
        require(json.loads(db.execute("SELECT result_json FROM invocations WHERE id=?", (r["id"],)).fetchone()[0])["simulated"], "lost receipt")
        require(db.execute("SELECT calls FROM grants").fetchone()[0] == 1, "lost quota")
        db.execute("UPDATE grants SET revoked=1")
        db.close()
        db = connect(path)
        require(db.execute("SELECT revoked FROM grants").fetchone()[0] == 1, "lost revocation")
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "integrity check")
        require(not db.execute("PRAGMA foreign_key_check").fetchall(), "foreign key check")
        db.close()
    print("PASS shared SQLite schema: foreign keys, quota/time bounds, rollback on close, unique receipt, append-only audit triggers, reopen/revoke persistence and integrity")


def verify_rust_sql_literals():
    # Parse and prepare the embedded SQL independently of the Rust toolchain.
    source = (ROOT / "crates/paos-core/src/lib.rs").read_text(encoding="utf-8")
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript((PILOT / "schema.sql").read_text(encoding="utf-8"))
    db.executescript((PILOT / "seed.sql").read_text(encoding="utf-8"))
    queries = []
    for raw in re.findall(r'"((?:[^"\\]|\\.)*)"', source, re.S):
        query = re.sub(r'\\\n\s*', '', raw)
        if not re.match(r'^(SELECT |INSERT |UPDATE |PRAGMA )', query):
            continue
        count = max([int(x) for x in re.findall(r'\?(\d+)', query)] or [0])
        db.execute("EXPLAIN " + query, [None] * count).fetchall()
        queries.append(query)
        if query.startswith("SELECT d.issuer_id"):
            row = db.execute(query, ("domain:demo", "cap:mock-temperature", "task:demo", "principal:demo-agent")).fetchone()
            require(row == ("principal:demo-operator", 1, 1, "principal:mock-sensor", "1.0.0", 1), "context SQL mismatch")
    require(len(queries) >= 20, "SQL extraction unexpectedly incomplete")
    db.close()
    print(f"PASS SQLite prepared {len(queries)} literal queries from Rust source; seeded context lookup checked (not Rust execution)")


if __name__ == "__main__":
    verify_sql(verify_vectors())
    verify_rust_sql_literals()
    print("RESULT: Python oracle/SQL smoke passed. Rust compile, Rust unit/integration tests, actual CTS and production security NOT verified by this script.")
