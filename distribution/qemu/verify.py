"""Check the guest's two serial transcripts for durable PAOS state."""

import json
from pathlib import Path
import sys
import uuid


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_boot(path, phase, expected_records):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    require(lines.count(f"PAOS_PASS {phase}") == 1, f"{phase}: guest did not finish")
    require(not any(line.startswith("PAOS_FAIL ") for line in lines), f"{phase}: guest failed")
    boot_ids = [uuid.UUID(line.split()[1]) for line in lines if line.startswith("PAOS_BOOT_ID ")]
    require(len(boot_ids) == 1, f"{phase}: expected one boot ID")
    records = {}
    for line in lines:
        if line.startswith("PAOS_JSON "):
            _, key, payload = line.split(" ", 2)
            require(key not in records, f"{phase}: duplicate record {key}")
            records[key] = json.loads(payload)
    require(records.keys() == expected_records, f"{phase}: unexpected records {records.keys()}")
    return boot_ids[0], records


def verify(evidence):
    first_id, first = read_boot(evidence / "first.log", "first", {"receipt", "after"})
    recovery_id, recovery = read_boot(
        evidence / "recovery.log", "recovery", {"before", "receipt", "denial", "audit", "after"}
    )
    require(first_id != recovery_id, "expected two distinct Linux boots")
    receipt = first["receipt"]
    require(receipt["run_id"] == "run:boot", "wrong run ID in receipt")
    require(receipt["invocation_id"] == "inv:boot", "wrong invocation ID in receipt")
    require(receipt["result"]["simulated"] is True, "expected a simulated result")
    require(receipt["result"]["temperature"] == 25.3, "wrong mock temperature")
    require(receipt["replayed"] is False, "first receipt was unexpectedly a replay")
    require(recovery["receipt"] == {**receipt, "replayed": True}, "durable receipt changed")
    require(recovery["before"] == first["after"], "state changed between boots")
    for status in (first["after"], recovery["after"]):
        require(status["consumed_calls"] == 1, "expected one quota charge")
        require(status["completed_invocations"] == 1, "expected one completion")
    require(recovery["denial"]["code"] == "REVOKED", "revoked grant still accepted")
    events = recovery["audit"]["events"]
    require(
        [(event["seq"], event["action"]) for event in events]
        == [
            (1, "grant.issue"),
            (2, "invocation.authorize"),
            (3, "invocation.complete"),
            (4, "invocation.replay"),
            (5, "grant.revoke"),
            (6, "invocation.deny"),
        ],
        "unexpected durable audit sequence",
    )
    require(events[-1]["outcome"] == "REVOKED", "audit did not retain denial")
    print("PASS two QEMU boots with one durable receipt, one quota charge and revocation")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
