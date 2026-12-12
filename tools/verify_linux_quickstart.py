"""Run the documented Linux daemon demo through the built command-line tools."""

from contextlib import contextmanager
import json
import re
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


def verify_run_history(cli, db, first_receipt):
    baseline = run(cli, db, "status")
    first = run(cli, db, "run-history", "run:demo", "2")
    require(first["source"] == "active", "expected a live history view")
    require(first["run_status"] == "succeeded", "history lost the completed run")
    require(first["invocation"] == {
        "id": first_receipt["invocation_id"], "status": "succeeded", "grant_id": "grant:demo",
        "grant_revoked": True, "reading": first_receipt["result"],
    }, "history did not return the saved receipt or current revocation")
    require([(event["seq"], event["action"]) for event in first["events"]] ==
            [(2, "invocation.authorize"), (3, "invocation.complete")], "wrong first history page")
    require(first["next_cursor"] == 3, "wrong history continuation cursor")
    tail = run(cli, db, "run-history", "run:demo", "2", str(first["next_cursor"]))
    require([event["action"] for event in tail["events"]] == ["invocation.replay"],
            "unrelated or unattributed events entered the history")
    require(tail["next_cursor"] is None, "the history has no more events")
    canceled = run(cli, db, "run-history", "run:cancel", "2")
    require(canceled["run_status"] == "canceled" and canceled["invocation"] is None,
            "canceled run has an unexpected invocation")
    require([event["action"] for event in canceled["events"]] == ["run.cancel"],
            "canceled run did not retain its cancellation event")

    archive = db.with_name("history.sqlite")
    run(cli, db, "snapshot", archive)
    require(run(cli, archive, "run-history", "run:demo", "2") == {**first, "source": "snapshot"},
            "archived history differs from its source")
    denied = run(cli, archive, "invoke", "grant:demo", "inv:demo", expected=1)
    require(denied["error"] == "VERSION_MISMATCH", "the history archive opened as a live store")
    for database, source in ((db, "active"), (archive, "snapshot")):
        command = subprocess.run(
            (cli, database, "task-center"), text=True, capture_output=True, timeout=10, check=True,
        )
        embedded = re.search(r'<script id="paos-data" type="application/json">(.*?)</script>', command.stdout)
        require(embedded is not None, "the Task Center export did not embed saved records")
        data = json.loads(embedded[1])
        require(data["source"] == source, "wrong source in the Task Center")
        require([record["run_id"] for record in data["runs"]] == ["run:cancel", "run:demo"],
                "the Task Center did not export both runs")
        completed = data["runs"][1]
        require(completed["invocation"] == first["invocation"], "the Task Center lost the saved result")
        require([event["seq"] for event in completed["events"]] == ["2", "3", "4"],
                "the Task Center omitted or changed history")
    require(run(cli, db, "status") == baseline, "history inspection changed the database")


def verify_plan(cli, directory, name=None):
    basename = "anonymous-plan" if name is None else "saved-plan"
    db = directory / f"{basename}.db"
    plan = directory / f"{basename}.json"
    definition = {
        "format": "paos-local-plan-1",
        "steps": [
            {"invocation_id": "inv:plan-first", "grant_id": "grant:plan-first"},
            {"invocation_id": "inv:plan-last", "grant_id": "grant:plan-last"},
        ],
    }
    if name is not None:
        definition["plan_id"] = name
    plan.write_text(json.dumps(definition), encoding="utf-8")
    run(cli, db, "init")
    if name is not None:
        registered = run(cli, db, "stage-plan", plan)
        require(registered["status"] == "saved" and registered["plan_id"] == name,
                "the named plan was not saved")
        staged = run(cli, db, "plan-status", name)
        require(staged["steps"] == definition["steps"] and staged["confirmed_steps"] == 0,
                "the saved definition or initial progress is wrong")
        counts = run(cli, db, "status")
        require(counts["grants"] == counts["consumed_calls"] == counts["runs"] == 0,
                "staging unexpectedly issued a grant or invoked a capability")
    run(cli, db, "grant", "grant:plan-first", "300", "1")
    first_command = (cli, db, "run-plan", plan) if name is None else (cli, db, "resume-plan", name)
    first = subprocess.run(
        first_command, text=True, capture_output=True, timeout=10, check=False,
    )
    require(first.returncode == 1 and not first.stderr, "expected the plan to stop with a report")
    stopped = json.loads(first.stdout)
    require(stopped["status"] == "stopped" and stopped["failed"]["step"] == 2
            and stopped["failed"]["code"] == "PERMISSION_DENIED", "unexpected plan failure")
    receipt, = stopped["completed"]
    require(receipt["invocation_id"] == "inv:plan-first" and not receipt["replayed"],
            "plan did not keep the first result")
    run(cli, db, "grant", "grant:plan-last", "300", "1")
    if name is None:
        resumed = run(cli, db, "run-plan", plan)
    else:
        plan.unlink()
        progress = run(cli, db, "plan-status", name)
        require(progress["confirmed_steps"] == 1 and progress["next_step"] == 2,
                "saved plan lost its progress")
        resumed = run(cli, db, "resume-plan", name)
        require(resumed["plan_id"] == name, "the wrong saved plan was resumed")
    require(resumed["status"] == "succeeded", "the resumed plan did not finish")
    require(resumed["completed"][0] == {**receipt, "replayed": True}, "plan lost its first receipt")
    require(resumed["completed"][1]["invocation_id"] == "inv:plan-last"
            and not resumed["completed"][1]["replayed"], "the remaining step did not complete")
    status = run(cli, db, "status")
    require(status["completed_invocations"] == status["consumed_calls"] == 2,
            "the resumed plan duplicated a charge or completion")


def verify_plan_watcher(cli, directory):
    db = directory / "watcher.db"
    manifest = directory / "watcher.json"
    run(cli, db, "init")

    def stage(name, due):
        manifest.write_text(json.dumps({
            "format": "paos-local-plan-1", "plan_id": f"plan:{name}", "not_before_utc": due,
            "steps": [{"invocation_id": f"inv:{name}", "grant_id": f"grant:{name}"}],
        }), encoding="utf-8")
        run(cli, db, "stage-plan", manifest)

    @contextmanager
    def watcher(name):
        log = directory / f"watch-{name}.jsonl"
        with log.open("wb") as output, subprocess.Popen(
            [cli, db, "watch-due", "5", "2"], stdout=output, stderr=subprocess.PIPE,
        ) as child:
            def records(count, last_status=None):
                deadline = time.monotonic() + 18
                while time.monotonic() < deadline:
                    require(child.poll() is None, "plan watcher exited early")
                    lines = log.read_bytes().split(b"\n")[:-1]
                    if len(lines) >= count:
                        entries = [json.loads(line) for line in lines]
                        if last_status is None or entries[-1]["status"] == last_status:
                            return entries
                    time.sleep(0.05)
                raise RuntimeError(f"plan watcher did not emit {count} complete rows")

            try:
                require(records(1)[0]["status"] == "watching", "plan watcher did not start")
                yield records
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=5)

    with watcher("first") as records:
        due = int(time.time()) + 2
        stage("waited", due)
        blocked = records(2)[1]
        require(blocked["evaluated_at_utc"] >= due and blocked["status"] == "stopped",
                "the watcher did not wait for the due time")
        require(blocked["plans"][0]["failed"]["code"] == "PERMISSION_DENIED",
                "the watcher accepted a missing grant")
        require(run(cli, db, "status")["consumed_calls"] == 0, "denial consumed quota")
        run(cli, db, "grant", "grant:waited", "90", "1")
        resumed = records(3, "succeeded")[-1]
        require(resumed["plans"][0]["status"] == "succeeded", "the watcher did not retry")
    stage("after-restart", int(time.time()))
    run(cli, db, "grant", "grant:after-restart", "90", "1")
    with watcher("restart") as records:
        restarted = records(2)[1]
        require([result["plan_id"] for result in restarted["plans"]] == ["plan:after-restart"],
                "the restarted watcher attempted the completed plan again")
    status = run(cli, db, "status")
    require(status["completed_invocations"] == status["consumed_calls"] == 2,
            "watcher restart did not preserve the intended two completions")
    print("PASS foreground plan watcher: due time, denial, retry and restart")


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
        verify_run_history(cli, db, first)


def main():
    require(sys.platform == "linux", "this demo requires Linux")
    require(os.geteuid() != 0, "run the demo as an ordinary Linux account")
    bin_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "target/debug").resolve()
    cli, locald = bin_dir / "paos", bin_dir / "paos-locald"
    require(cli.is_file() and locald.is_file(), "build first with cargo build --workspace --locked")
    with tempfile.TemporaryDirectory(prefix="paos-", dir="/tmp") as directory:
        root = Path(directory).resolve()
        verify_demo(cli, locald, root)
        verify_plan(cli, root)
        verify_plan(cli, root, "plan:demo")
        verify_plan_watcher(cli, root)
    print("PASS Linux quickstart: daemon lifecycle, run history and deterministic plan resume")


if __name__ == "__main__":
    main()
