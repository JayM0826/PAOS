"""Exercise the README's isolated demo and audit-cursor example with the Rust CLI."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(cli, database, *arguments, expected=0):
    command = [str(cli), str(database), *arguments]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=15,
        umask=0o077 if os.name == "posix" else -1,
        check=False,
    )
    require(
        result.returncode == expected,
        f"{' '.join(command)} exited {result.returncode}\n{result.stdout}{result.stderr}",
    )
    try:
        return json.loads(result.stderr if expected else result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"{' '.join(command)} returned invalid JSON: {result.stdout!r}") from error


def main():
    cli = Path(sys.argv[1] if len(sys.argv) > 1 else "target/debug/paos").resolve()
    require(cli.is_file() and os.access(cli, os.X_OK), "build the paos CLI first")

    with tempfile.TemporaryDirectory(prefix="paos-readme-") as temporary:
        directory = Path(temporary)
        directory.chmod(0o700)
        database = directory / "pilot.db"
        require(not database.exists(), "the smoke database must start absent")

        initialized = run(cli, database, "init")
        require(initialized.get("mode") == "LOCAL_SIMULATION_ONLY", "init did not create a pilot database")
        discovered = run(cli, database, "discover")
        require(discovered.get("mode") == "LOCAL_SIMULATION_ONLY", "discover did not return the local pilot mode")

        grant = run(cli, database, "grant", "grant:demo", "300", "1")
        require(grant.get("status") == "active", "the demo grant was not issued")
        receipt = run(cli, database, "invoke", "grant:demo", "req:one")
        require(receipt.get("result", {}).get("simulated") is True, "the invocation was not marked as simulated")
        require(receipt.get("result", {}).get("temperature") == 25.3, "the mock reading changed")
        require(receipt.get("replayed") is False, "the first invocation unexpectedly replayed")

        replay = run(cli, database, "invoke", "grant:demo", "req:one")
        require(replay == {**receipt, "replayed": True}, "stored receipt changed on replay")
        before = run(cli, database, "status")
        run(cli, database, "revoke", "grant:demo")
        denial = run(cli, database, "invoke", "grant:demo", "req:one", expected=1)
        require(denial.get("error") == "REVOKED", "revoked grant allowed replay")

        expected = [
            [(1, "grant.issue"), (2, "invocation.authorize"), (3, "invocation.complete")],
            [(4, "invocation.replay"), (5, "grant.revoke"), (6, "invocation.deny")],
            [],
        ]
        cursor = 0
        for page in expected:
            events = run(cli, database, "audit", str(cursor), "3")["events"]
            require([(e["seq"], e["action"]) for e in events] == page,
                    f"unexpected audit page after cursor {cursor}: {events}")
            if events:
                cursor = events[-1]["seq"]
        after = run(cli, database, "status")
        for status in (before, after):
            require(status["consumed_calls"] == status["completed_invocations"] == 1,
                    "expected exactly one completion and one charge")
        require(after["audit_records"] == 6, "reading audit pages changed the event count")
    print("PASS README pilot replay, revocation and audit cursors 0 -> 3 -> 6")


if __name__ == "__main__":
    main()
