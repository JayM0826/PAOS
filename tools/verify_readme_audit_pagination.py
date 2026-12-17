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


def run(cli, database, *arguments):
    command = [str(cli), str(database), *arguments]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=15,
        umask=0o077,
        check=False,
    )
    require(
        result.returncode == 0,
        f"{' '.join(command)} exited {result.returncode}\n{result.stdout}{result.stderr}",
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"{' '.join(command)} returned invalid JSON: {result.stdout!r}") from error


def main():
    require(sys.platform == "linux", "the README quickstart smoke requires Linux")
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

        grant = run(cli, database, "grant", "grant:onboarding", "300", "1")
        require(grant.get("status") == "active", "the demo grant was not issued")
        receipt = run(cli, database, "invoke", "grant:onboarding", "req:onboarding")
        require(receipt.get("result", {}).get("simulated") is True, "the invocation was not marked as simulated")
        require(receipt.get("result", {}).get("temperature") == 25.3, "the mock reading changed")
        require(receipt.get("replayed") is False, "the first invocation unexpectedly replayed")

        first_page = run(cli, database, "audit", "0", "2").get("events")
        require(
            [(event.get("seq"), event.get("action")) for event in first_page or []]
            == [(1, "grant.issue"), (2, "invocation.authorize")],
            f"unexpected first audit page: {first_page}",
        )
        cursor = str(first_page[-1]["seq"])
        second_page = run(cli, database, "audit", cursor, "2").get("events")
        require(
            [(event.get("seq"), event.get("action")) for event in second_page or []]
            == [(3, "invocation.complete")],
            f"unexpected second audit page after cursor {cursor}: {second_page}",
        )

        status = run(cli, database, "status")
        require(status.get("consumed_calls") == 1, "the demo consumed more than one call")
        require(status.get("completed_invocations") == 1, "the demo did not complete exactly one invocation")

    print("PASS README onboarding demo: simulated invocation and audit cursor 2 -> 3")


if __name__ == "__main__":
    main()
