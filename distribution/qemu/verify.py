"""Check that PAOS state survives both a clean shutdown and a virtual power cut."""

import json
from pathlib import Path
import sys
import uuid


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_boot(path, phase, expected_records, *, interrupted=False):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    guest_finished = lines.count(f"PAOS_PASS {phase}")
    cut = "PAOS_CUT_READY"
    if interrupted:
        require(guest_finished == 0, f"{phase}: guest shut down before the cut")
        require(lines.count(cut) == 1, f"{phase}: no unique cut point")
        require(lines[-1] == "PAOS_HOST_SIGKILL 137", f"{phase}: host did not confirm SIGKILL")
        require(
            not any(line.startswith("PAOS_JSON ") for line in lines[lines.index(cut) + 1 :]),
            f"{phase}: state reported after cut point",
        )
    else:
        require(guest_finished == 1, f"{phase}: guest did not finish")
    require(not any(line.startswith("PAOS_FAIL ") for line in lines), f"{phase}: guest failed")
    boot_lines = [i for i, line in enumerate(lines) if line.startswith("PAOS_BOOT_ID ")]
    require(len(boot_lines) == 1, f"{phase}: expected one boot ID")
    if phase in {"first", "recovery"}:
        require(
            any("PAOS_GRUB_BOOT" in line for line in lines[:boot_lines[0]]),
            f"{phase}: no GRUB output before Linux boot",
        )
    boot_id = uuid.UUID(lines[boot_lines[0]].split()[1])
    records = {}
    for line in lines:
        if line.startswith("PAOS_JSON "):
            _, key, payload = line.split(" ", 2)
            require(key not in records, f"{phase}: duplicate record {key}")
            records[key] = json.loads(payload)
    require(records.keys() == expected_records, f"{phase}: unexpected records {records.keys()}")
    return boot_id, records


def verify_pair(evidence, initial, resumed, *, interrupted=False):
    first_id, first = read_boot(
        evidence / f"{initial}.log", initial, {"receipt", "after"}, interrupted=interrupted
    )
    recovery_id, recovery = read_boot(
        evidence / f"{resumed}.log", resumed, {"before", "receipt", "denial", "audit", "after"}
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
    print(f"PASS {initial} → {resumed}: one durable receipt, one quota charge and revocation")
    return first_id, recovery_id


def verify(evidence):
    clean = verify_pair(evidence, "first", "recovery")
    cut = verify_pair(evidence, "cut-after-commit", "recover-after-cut", interrupted=True)
    require(len(set(clean + cut)) == 4, "expected four distinct Linux boots")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
