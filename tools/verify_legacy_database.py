"""Exercise old and current PAOS executables against one historical pilot database."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

from verify_linux_quickstart import require, run, running_daemon


def snapshot(db):
    with closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_schema WHERE type='table'")
        }
        return {
            "version": conn.execute("SELECT value FROM metadata WHERE key='version'").fetchone(),
            "domains": conn.execute("SELECT id,epoch,term,active FROM domains ORDER BY id").fetchall(),
            "grants": conn.execute("SELECT * FROM grants ORDER BY id").fetchall(),
            "runs": conn.execute("SELECT * FROM runs ORDER BY id").fetchall(),
            "invocations": conn.execute("SELECT * FROM invocations ORDER BY id").fetchall(),
            "audit": conn.execute("SELECT * FROM audit ORDER BY seq").fetchall(),
            "binding_table": conn.execute(
                "SELECT count(*) FROM sqlite_schema WHERE type='table' "
                "AND name='local_invocation_bindings'"
            ).fetchone()[0],
            "event_stream_table": "event_streams" in tables,
            "event_table": "lifecycle_events" in tables,
            "event_streams": conn.execute("SELECT count(*) FROM event_streams").fetchone()[0]
            if "event_streams" in tables else 0,
            "lifecycle_events": conn.execute("SELECT count(*) FROM lifecycle_events").fetchone()[0]
            if "lifecycle_events" in tables else 0,
            "incomplete_event_streams": conn.execute(
                "SELECT count(*) FROM event_streams WHERE history_complete=0 AND last_sequence=0"
            ).fetchone()[0] if "event_streams" in tables else 0,
        }


def verify(legacy, current, directory):
    cli, locald = current / "paos", current / "paos-locald"
    db, socket = directory / "pilot.db", directory / "paos.sock"
    run(legacy, db, "init")
    run(legacy, db, "grant", "grant:legacy-active", "600", "1")
    active = (db, "invoke", "grant:legacy-active", "inv:legacy-active")
    receipt = run(legacy, *active)
    require(receipt["replayed"] is False, "expected a legacy receipt from a new invocation")
    run(legacy, db, "grant", "grant:legacy-revoked", "600", "1")
    denied = (db, "invoke", "grant:legacy-revoked", "inv:legacy-revoked")
    run(legacy, *denied)
    run(legacy, db, "revoke", "grant:legacy-revoked")
    before = snapshot(db)
    require(before["version"] == ("pilot-1",), "unexpected legacy format")
    require(before["binding_table"] == 0, "expected a binary predating the binding table")
    old_status = run(legacy, db, "status")
    require(run(cli, db, "status") == old_status, "current read-only CLI could not read legacy state")
    require(snapshot(db) == before, "read-only status changed the legacy database")

    call = (locald, "call", socket, "grant:new", "run:new", "inv:new", "key:new")
    with running_daemon(locald, db, socket):
        upgraded_before = snapshot(db)
        expected_upgrade = {
            **before,
            "version": ("pilot-3",),
            "binding_table": 1,
            "event_stream_table": True,
            "event_table": True,
            "event_streams": len(before["runs"]),
            "lifecycle_events": 0,
            "incomplete_event_streams": len(before["runs"]),
        }
        require(upgraded_before == expected_upgrade,
                f"opening legacy state fabricated history or changed prior data: {upgraded_before}")
        require(run(cli, *active) == {**receipt, "replayed": True}, "legacy receipt changed on upgrade")
        require(run(cli, *denied, expected=1)["error"] == "REVOKED", "upgrade restored an old grant")
        run(cli, db, "grant", "grant:new", "600", "1")
        run(locald, "prepare", db, "run:new")
        daemon_receipt = run(*call)
        require(daemon_receipt["replayed"] is False, "expected a fresh daemon receipt")

    upgraded = run(cli, db, "status")
    require(upgraded["completed_invocations"] == upgraded["consumed_calls"] == 3,
            "expected two original completions and one daemon completion")
    migrated = snapshot(db)
    for args in [(db, "status"), active, denied, (db, "revoke", "grant:new")]:
        require(run(legacy, *args, expected=1)["error"] == "VERSION_MISMATCH",
                f"legacy writer did not reject the newer database format: {args}")
        require(snapshot(db) == migrated,
                "legacy binary changed a database after rejecting the newer format")

    run(cli, db, "revoke", "grant:new")
    with running_daemon(locald, db, socket):
        require(run(*call, expected=1)["code"] == "REVOKED", "daemon lost revocation on switchback")
    after = snapshot(db)
    require(after["domains"] == before["domains"], "domain epochs or terms changed")
    require(after["invocations"][:2] == before["invocations"], "prior invocation rows changed")
    require(after["audit"][:len(before["audit"])] == before["audit"], "original audit history changed")
    actions = [(event[5], event[6]) for event in after["audit"][len(before["audit"]):]]
    require(actions == [
        ("invocation.replay", "ALLOW"), ("invocation.deny", "REVOKED"),
        ("grant.issue", "ALLOW"), ("invocation.authorize", "ALLOW"), ("invocation.complete", "SIMULATED"),
        ("grant.revoke", "ALLOW"), ("invocation.deny", "REVOKED"),
    ], f"unexpected post-migration audit history: {actions}")
    final = run(cli, db, "status")
    require(final["consumed_calls"] == final["completed_invocations"] == 3,
            "switching binaries duplicated a completion or quota charge")


if __name__ == "__main__":
    require(sys.platform == "linux" and os.geteuid() != 0, "use a regular Linux account")
    require(len(sys.argv) == 3, "usage: verify_legacy_database.py LEGACY_PAOS CURRENT_BIN_DIR")
    with tempfile.TemporaryDirectory(prefix="paos-legacy-", dir="/tmp") as directory:
        verify(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(directory))
    print("PASS legacy database upgrade and version isolation: schema, event-history boundary, receipts, quota, revocation, audit")
