"""Drive the two serial sessions and independently replay sanitized guest records."""
import json
import os
import re
from pathlib import Path
import select
import subprocess
import sys
import time

from cancel_evidence import check_cancel
from due_evidence import check_due
from inspection_evidence import check_inspection
from snapshot_evidence import check_snapshots
from verify import read_boot, require


READY = "PAOS_READY 65534"
INSPECTION_PROBES = [
    ("status", "status"), ("system extra", "rejected"), ("system", "system"),
    ("serviceX", "rejected"), ("service", "service"), ("status", "status"),
]
INTENT_LABELS = {"ask show memory usage": "system", "ask 查看任务进度": "task"}
ASK_PROBES = [
    *((verb, "intent") for verb in INTENT_LABELS),
    ("ask \x00x", "rejected"), ("ask ", "rejected"),
]
LEGACY_ROUTE_PROBES = [
    ("route show memory usage", "route"), ("limit show memory usage", "route"),
    ("route ", "rejected"),
]
TASK_QUERY = "查看任务进度"
FULL_QUERY = TASK_QUERY + " " * (96 - len(TASK_QUERY.encode("utf-8")))
PRECISE_LABELS = {"precise show memory usage": "system", "precise " + FULL_QUERY: "task"}
PRECISE_PROBES = [
    ("precise show memory usage", "route"), ("precise ", "rejected"),
    ("precise \x00x", "rejected"), ("precise " + FULL_QUERY + "x", "rejected"),
    ("precise " + FULL_QUERY, "route"),
]
ROUTE_PROBES = [*LEGACY_ROUTE_PROBES, *PRECISE_PROBES]
DUE_PROBES = [
    ("due extra", "rejected"), ("du\x00e", "rejected"),
    ("due", "due"), ("due", "rejected"),
]
CANCEL_PROBES = [
    ("cancel extra", "rejected"), ("can\x00cel", "rejected"),
    ("cancel", "cancel"), ("cancel", "rejected"),
]
PLAN_PROBES = [
    ("snap", "rejected"),
    ("plan extra", "rejected"), ("pl\x00an", "rejected"),
    ("plan", "plan"), ("plan", "rejected"),
    ("snap extra", "rejected"), ("sn\x00ap", "rejected"),
    ("snap", "snap"), ("snap", "rejected"),
]
FIRST = [
    *INSPECTION_PROBES,
    ("status", "status"), ("unknown", "rejected"), ("call extra", "rejected"),
    ("ca\x00ll", "rejected"), ("PAOS_PASS console-first", "rejected"),
    ("call\rextra", "rejected"), ("revoke\r", "rejected"),
    ("receipt", "missing"), ("status", "status"), ("task", "task"),
    ("call", "receipt"), ("task", "task"),
    *ASK_PROBES, *ROUTE_PROBES, *DUE_PROBES, *CANCEL_PROBES, *PLAN_PROBES,
    ("status", "status"), ("quit", "quit"),
]
RESUME = [
    *INSPECTION_PROBES,
    ("status", "status"), ("task", "task"), ("receipt", "receipt"),
    ("call", "receipt"), ("status", "status"), ("revoke", "revoke"),
    ("call", "denial"), ("receipt", "denial"),
    *ASK_PROBES, *ROUTE_PROBES, *DUE_PROBES, *CANCEL_PROBES, *PLAN_PROBES,
    ("status", "status"), ("quit", "quit"),
]
SESSIONS = (("console-first", FIRST), ("console-resume", RESUME))


def unique_object(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate JSON key")
    return data


def revoked(value):
    return (isinstance(value, dict)
            and value.keys() == {"code", "message", "retryable", "correlation_id"}
            and value["code"] == "REVOKED"
            and value["message"] == "Local invocation failed."
            and value["retryable"] is False
            and isinstance(value["correlation_id"], str)
            and re.fullmatch(r"corr:client-[0-9]{1,21}", value["correlation_id"]) is not None)


def check_intent(value, profile, label):
    estimate = 4096 if profile == "compact" else 8192
    require(isinstance(value, dict)
            and type(value.get("elapsed_us")) is int
            and 0 <= value["elapsed_us"] < 2_000_000
            and type(value.get("budget_kib")) is int
            and type(value.get("estimated_kib")) is int
            and value == dict(mode="LOCAL_INTENT", profile=profile, label=label,
                              elapsed_us=value["elapsed_us"], budget_kib=8192,
                              estimated_kib=estimate), "invalid intent evidence")


# rating.rs floors the percentage of correct answers on six status-v1 probes.
STATUS_V1_SCORES = frozenset(100 * correct // 6 for correct in range(7))


def check_route(value, verb):
    require(isinstance(value, dict) and all(type(value.get(key)) is int for key in
            ("charge", "dispatches", "budget_kib")), "invalid route counters")
    precise = verb in PRECISE_LABELS
    common = dict(mode="LOCAL_ROUTE", operation="precise" if precise else "standard", charge=0)
    if verb == "limit show memory usage":
        require(value == dict(common, reason="NO_MATCH", budget_kib=1024, dispatches=0),
                "invalid route refusal")
        return

    require(precise or verb == "route show memory usage", "unexpected routing probe")
    compact, context = value.get("compact_score"), value.get("context_score")
    require(all(type(score) is int and score in STATUS_V1_SCORES for score in (compact, context))
            and (context >= 66 if precise else max(compact, context) >= 50), "invalid route ratings")
    selected = "compact" if not precise and compact >= 50 else "context"
    result = value.get("result")
    check_intent(result, selected, PRECISE_LABELS.get(verb, "system"))
    require(value == dict(common, standard="status-v1", reason="ELIGIBLE", budget_kib=8192,
                          compact_score=compact, context_score=context, selected=selected,
                          dispatches=1, result=result), "invalid route decision")


def exchange(records, send, phase, steps, measurements=None):
    def take(prefix):
        line = next(records, "")
        require(line.startswith(prefix + " "), f"{phase}: expected {prefix}")
        return line

    for tag in ("BOOT_ID", "ARCH", "KERNEL", "TARGET_SHA256", "FIRMWARE"):
        take("PAOS_" + tag)
    responses = []
    for verb, kind in steps:
        require(take("PAOS_READY") == READY, "unexpected prompt or UID")
        send((verb + "\n").encode("utf-8"))
        line = take("PAOS_REPLY " + kind)
        require(len(line) < 65536, "oversized console reply")
        value = json.loads(line.split(" ", 2)[2], object_pairs_hook=unique_object)
        if kind in {"missing", "rejected", "quit"}:
            require(value is None, "unexpected payload")
        elif kind in {"intent", "route"}:
            if kind == "intent":
                check_intent(value, "context", INTENT_LABELS[verb])
            else:
                check_route(value, verb)
            if measurements is not None:
                measurements.append((phase, value))
        else:
            responses.append(value)
    take("PAOS_JSON after")
    require(take("PAOS_PASS") == "PAOS_PASS " + phase, "wrong shutdown")
    return responses


def check_state(first, resumed):
    initial, unchanged, queued, saved, task, staged, canceled, stopped, partial, charged = first
    (before, restored, inspected, retry, after, revoke, denied, hidden,
     dispatched, frozen, completed, comparisons, final) = resumed
    check_due(staged, dispatched)
    check_cancel(canceled, frozen)
    check_snapshots(partial, comparisons, stopped, completed)
    require(initial == unchanged and initial["consumed_calls"] == 0
            and initial["completed_invocations"] == 0, "invalid input changed counters")
    require(queued["run_id"] == "run:boot" and queued["run_status"] == "queued"
            and queued["invocation_id"] is None, "unexpected initial task")
    require(task == restored and task["run_id"] == "run:boot"
            and task["run_status"] == task["invocation_status"] == "succeeded"
            and task["invocation_id"] == "inv:boot", "task lost")
    require(saved["run_id"] == "run:boot" and saved["invocation_id"] == "inv:boot"
            and saved["result"]["simulated"] is True and saved["result"]["temperature"] == 25.3
            and saved["replayed"] is False, "wrong initial receipt")
    for replay in (inspected, retry):
        require(replay["replayed"] is True and replay == {**saved, "replayed": True},
                "changed or fresh receipt")
    require(charged == before and charged["revoked_grants"] == 0
            and charged["audit_records"] == 3 and after == {**charged, "audit_records": 5}
            and final == {**after, "audit_records": 8, "revoked_grants": 1}, "changed state")
    for state in (charged, final):
        for key in ("consumed_calls", "completed_invocations"):
            require(type(state[key]) is int and state[key] == 1, "duplicate charge or completion")
    require(revoke["grant_id"] == "grant:boot" and revoke["status"] == "revoked"
            and final["revoked_grants"] == 1
            and revoked(denied) and revoked(hidden), "missing revocation")


def verify_console(arch, evidence, *, legacy=False):
    boots = set()
    sessions = []
    measurements = []
    for phase, steps in SESSIONS:
        if legacy:
            # Only explicit offline replay can use pre-precise archives.
            steps = [step for step in steps if step not in PRECISE_PROBES]
        path = evidence / (phase + ".log")
        boot, data = read_boot(path, phase, {"after"}, arch=arch)
        boots.add(boot)
        lines = iter(path.read_text(encoding="ascii").splitlines())
        values = exchange(lines, lambda _: None, phase, steps, measurements)
        require(next(lines, None) is None and values[-1] == data["after"], "unexpected final state")
        before, system, service, after, *dialogue = values
        check_inspection(before, system, service, after, arch)
        require(before.get("grants") == 1 and before["revoked_grants"] == 0,
                f"{phase}: unexpected initial permissions")
        require(json.dumps(before, sort_keys=True) == json.dumps(dialogue[0], sort_keys=True),
                f"{phase}: status changed after inspection")
        sessions.append(dialogue)
    require(len(boots) == 2, "reused boot ID")
    check_state(*sessions)
    ratings = {(value["compact_score"], value["context_score"]) for _, value in measurements
               if value.get("reason") == "ELIGIBLE"}
    require(len(ratings) == 1, "status-v1 ratings changed across fixed probes")
    for phase, value in measurements:
        kind = "route" if value["mode"] == "LOCAL_ROUTE" else "intent"
        print(f"{kind} {arch} {phase} {json.dumps(value, sort_keys=True)}")
    print(f"PASS {arch} console records: guest resources and service registry inspected "
          "on both boots with unchanged status, rejected malformed input, consumed_calls=1, REVOKED, "
          "due dispatched once, retry empty, future UNAVAILABLE, "
          "canceled plan after grant: empty dispatch, manual CONFLICT, one call, "
          "plan step 2 PERMISSION_DENIED then succeeded, plan calls 1 -> 2, "
          "snap forward continuous, reverse divergent, active status unchanged")


def serial(stream):
    buf = b""
    deadline = time.monotonic() + 300
    while True:
        remaining = min(120, deadline - time.monotonic())
        if remaining <= 0 or not select.select([stream], [], [], remaining)[0]:
            raise TimeoutError("console stalled")
        chunk = os.read(stream.fileno(), 4096)
        if not chunk:
            require(b"PAOS_" not in buf, "partial marker")
            return
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            if b"PAOS_" in line:
                require(line.removesuffix(b"\r").isascii() and
                        all(32 <= c < 127 for c in line.removesuffix(b"\r")), "nonprinting marker")
                require(line.startswith(b"PAOS_"), "embedded marker")
                yield line.removesuffix(b"\r").decode("ascii")
        require(len(buf) <= 65536, "oversized serial line")


def drive(arch, evidence, argv):
    require(argv[:3] == ["docker", "run", "--rm"] and argv[-1] == "--console",
            "expected the build script's console container")
    with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as proc:
        try:
            records = serial(proc.stdout)
            for phase, steps in SESSIONS:
                with (evidence / (phase + ".log")).open("x", encoding="ascii") as log:
                    def capture():
                        for line in records:
                            print(line, file=log)
                            yield line
                    exchange(capture(), proc.stdin.write, phase, steps)
            require(next(records, None) is None, "extra guest marker")
            require(proc.wait(timeout=10) == 0, "console container failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    verify_console(arch, evidence)


if __name__ == "__main__":
    architecture, directory, *command = sys.argv[1:]
    if command:
        drive(architecture, Path(directory), command)
    else:
        verify_console(architecture, Path(directory))
