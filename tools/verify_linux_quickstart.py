"""Run the documented Linux daemon demo through the built command-line tools."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(*args, expected=0):
    result = subprocess.run(
        args, capture_output=True, text=True, timeout=10, umask=0o077, check=False
    )
    require(
        result.returncode == expected,
        f"{args[0]} {args[1:]} exited {result.returncode}, expected {expected}\n"
        f"{result.stdout}{result.stderr}",
    )
    output = result.stderr if expected else result.stdout
    return json.loads(output) if output.strip() else None


def wait_for_socket(daemon, socket):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        require(daemon.poll() is None, f"daemon exited at startup ({daemon.returncode})")
        try:
            mode = socket.lstat().st_mode
        except FileNotFoundError:
            pass
        else:
            if stat.S_ISSOCK(mode) and stat.S_IMODE(mode) == 0o600:
                return
        time.sleep(0.02)
    raise RuntimeError("daemon socket did not become ready")


@contextmanager
def running_daemon(locald, db, socket):
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8", dir=db.parent) as log:
        daemon = subprocess.Popen(
            (locald, "serve", db, socket),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            umask=0o077,
        )
        try:
            wait_for_socket(daemon, socket)
            yield daemon
        finally:
            if daemon.poll() is None:
                daemon.terminate()
                try:
                    daemon.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    daemon.kill()
                    daemon.wait()
            log.seek(0)
            if log_text := log.read().strip():
                print(log_text, file=sys.stderr)
        require(daemon.returncode == 0, f"daemon shutdown failed ({daemon.returncode})")
        require(not socket.exists(), "daemon left its socket behind")


def verify_audit(cli, db):
    first_page = run(cli, db, "audit", "0", "2")["events"]
    require(
        [(event["seq"], event["action"]) for event in first_page]
        == [(1, "grant.issue"), (2, "invocation.authorize")],
        f"unexpected first audit page: {first_page}",
    )
    cursor = str(first_page[-1]["seq"])
    second_page = run(cli, db, "audit", cursor, "10")["events"]
    require(
        [(event["seq"], event["action"]) for event in second_page]
        == [(3, "invocation.complete"), (4, "invocation.replay"),
            (5, "grant.revoke"), (6, "invocation.deny")],
        f"unexpected second audit page: {second_page}",
    )
    require(second_page[-1]["outcome"] == "REVOKED", "audit did not record revocation denial")


def verify_cancellation(cli, locald, db, socket):
    completed = run(cli, db, "cancel-run", "run:demo", expected=1)
    require(completed["error"] == "CONFLICT", "cancellation must preserve a completed run")
    run(locald, "prepare", db, "run:cancel")
    run(cli, db, "grant", "grant:cancel", "300", "1")
    args = (cli, db, "cancel-run", "run:cancel")
    canceled = run(*args)
    require(canceled["run_status"] == "canceled", "expected a canceled run")
    require(run(*args) == canceled, "repeated cancellation must return the same state")

    denied = run(locald, "call", socket, "grant:cancel", "run:cancel",
                 "inv:cancel", "key:cancel", expected=1)
    require(denied["code"] == "CONFLICT", "canceled run must reject dispatch")
    snapshot = run(cli, db, "run-status", "run:cancel")
    require(snapshot["run_status"] == "canceled", "canceled state was lost")
    require(snapshot["invocation_id"] is None, "canceled run gained an invocation")
    status = run(cli, db, "status")
    require(status["completed_invocations"] == 1, "canceled run completed")
    require(status["consumed_calls"] == 1, "canceled run consumed quota")
    events = run(cli, db, "audit", "6", "10")["events"]
    require(
        [(event["action"], event["request_id"]) for event in events]
        == [("grant.issue", "grant:cancel"), ("run.cancel", "run:cancel"),
            ("invocation.deny", "inv:cancel")],
        f"unexpected cancellation audit: {events}",
    )


def verify_run_listing(cli, db):
    completed = {"run_id": "run:demo", "run_status": "succeeded"}
    canceled = {"run_id": "run:cancel", "run_status": "canceled"}
    baseline = run(cli, db, "status")
    first = run(cli, db, "runs", "1")
    require(first["runs"] == [canceled], "unexpected first run page")
    require(first["next_cursor"] == canceled["run_id"], "wrong continuation cursor")
    last = run(cli, db, "runs", "1", first["next_cursor"])
    require(last["runs"] == [completed], "unexpected final run page")
    require(last["next_cursor"] is None, "last page must have no cursor")
    require(run(cli, db, "runs", "0", expected=1)["error"] == "INVALID_ARGUMENT",
            "zero page size must be rejected")
    require(run(cli, db, "status") == baseline, "run listing changed the database state")


def verify_demo(cli, locald, directory):
    db = directory / "pilot.db"
    socket = directory / "paos.sock"
    run(cli, db, "init")
    run(locald, "prepare", db, "run:demo")
    queued = run(cli, db, "run-status", "run:demo")
    require(queued["run_status"] == "queued", "expected a queued run")
    require(queued["invocation_id"] is None, "queued run already has an invocation")
    require(run(cli, db, "runs", "1")["runs"] ==
            [{"run_id": "run:demo", "run_status": "queued"}], "queued run missing from list")
    run(cli, db, "grant", "grant:demo", "300", "1")
    call = (locald, "call", socket, "grant:demo", "run:demo", "inv:demo", "key:demo")

    with running_daemon(locald, db, socket):
        first = run(*call)
        require(first["result"]["simulated"] is True, "expected a simulated result")
        require(first["result"]["temperature"] == 25.3, "unexpected temperature")
        require(first["invocation_id"] == "inv:demo", "unexpected invocation ID")
        require(first["run_id"] == "run:demo", "unexpected run ID")
        require(first["replayed"] is False, "first invocation unexpectedly replayed")
        snapshot = run(cli, db, "run-status", "run:demo")
        require(snapshot["run_status"] == "succeeded", "run did not complete")
        require(snapshot["invocation_status"] == "succeeded", "invocation did not complete")
        require(snapshot["invocation_id"] == first["invocation_id"], "invocation ID differs")
        require(run(*call) == {**first, "replayed": True}, "stored receipt differs")
        run(cli, db, "revoke", "grant:demo")
        require(run(*call, expected=1)["code"] == "REVOKED", "expected REVOKED")
        status = run(cli, db, "status")
        require(status["completed_invocations"] == 1, "expected one completion")
        require(status["consumed_calls"] == 1, "expected one quota charge")
        verify_audit(cli, db)
        verify_cancellation(cli, locald, db, socket)
        verify_run_listing(cli, db)


def main():
    require(sys.platform == "linux", "this demo requires Linux")
    require(os.geteuid() != 0, "run the demo as an ordinary Linux account")
    bin_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "target/debug").resolve()
    cli, locald = bin_dir / "paos", bin_dir / "paos-locald"
    require(cli.is_file() and locald.is_file(), "build first with cargo build --workspace --locked")
    with tempfile.TemporaryDirectory(prefix="paos-", dir="/tmp") as directory:
        verify_demo(cli, locald, Path(directory).resolve())
    print("PASS Linux quickstart: receipt, replay, quota, revocation, audit, cancellation, runs, shutdown")


if __name__ == "__main__":
    main()
