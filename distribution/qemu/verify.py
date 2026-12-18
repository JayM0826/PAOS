"""Verify QEMU startup, state recovery and trial boot outcomes."""

import argparse
import hashlib
import json
from pathlib import Path
import uuid

from lab_target import canonical, kernel_release, verify_image


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_key_values(path, expected_keys, label):
    require(path.is_file(), f"missing {label}: {path.name}")
    records = {}
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        require("=" in line, f"{label}:{line_number}: expected key=value")
        key, value = line.split("=", 1)
        require(key and value and key not in records,
                f"{label}:{line_number}: empty or duplicate key")
        records[key] = value
    require(set(records) == expected_keys, f"{label}: unexpected keys {set(records)}")
    return records


def verify_build_provenance(evidence, arch):
    host_keys = {
        "source_commit", "target_arch", "machine_arch", "runner_os", "runner_arch",
        "runner_image_os", "runner_image_version", "host_os", "kernel", "bash",
        "rustc", "cargo", "cc", "libc", "git", "docker_client", "docker_server",
        "python3", "jq", "setpriv", "github_actions",
    }
    host = read_key_values(evidence / "host-provenance.txt", host_keys, "host provenance")
    require(host["target_arch"] == arch and host["machine_arch"] == arch,
            "host provenance: target and machine architecture do not match the verifier")
    expected_runner_arch = {
        "x86_64": {"x64", "x86_64"},
        "aarch64": {"arm64", "aarch64"},
    }[arch]
    require(host["runner_os"].lower() == "linux", "host provenance: expected a Linux runner")
    require(host["runner_arch"].lower() in expected_runner_arch,
            "host provenance: runner architecture does not match the target")
    require(host["github_actions"] in {"true", "false"}, "host provenance: invalid GitHub Actions flag")
    tool_versions = {
        "host_os", "kernel", "bash", "rustc", "cargo", "cc", "libc", "git",
        "docker_client", "docker_server", "python3", "jq", "setpriv",
    }
    require(all(host[key] != "not-reported" for key in tool_versions),
            "host provenance: a required host tool or OS version is missing")
    if host["github_actions"] == "true":
        require(host["runner_image_os"] != "not-reported" and host["runner_image_version"] != "not-reported",
                "host provenance: hosted runner image metadata is missing")
    else:
        require(host["runner_image_os"] == "not-reported" and host["runner_image_version"] == "not-reported",
                "host provenance: local runs must identify hosted image metadata as not-reported")
    source = host["source_commit"]
    require(len(source) == 40 and all(char in "0123456789abcdef" for char in source),
            "host provenance: invalid source commit")
    build_lines = (evidence / "build.txt").read_text(encoding="utf-8").splitlines()
    source_lines = [line.split("=", 1)[1] for line in build_lines if line.startswith("Source=")]
    require(source_lines == [source], "host provenance: source commit differs from build.txt")
    lock = read_key_values(evidence / "container-build-lock.txt", {
        "base_image", "apt_snapshot", "apt_suites",
    }, "container build lock")
    expected_lock = {
        "base_image": (
            "debian:trixie-20261123-slim@sha256:"
            "8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0"
        ),
        "apt_snapshot": "20261123T000000Z",
        "apt_suites": "trixie,trixie-updates,trixie-security",
    }
    require(lock == expected_lock, "container build lock does not match the reviewed builder inputs")
    return source


def read_boot(path, phase, expected_records, *, arch, interrupted=False):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    guest_phase = phase.removeprefix("uefi-")
    firmware = "efi" if phase.startswith("uefi-") else {"x86_64": "pc", "aarch64": "none"}[arch]
    guest_finished = lines.count(f"PAOS_PASS {guest_phase}")
    if interrupted:
        cut = {
            "slot-b": "PAOS_SLOT_B_FAILED",
            "slot-write-cut": "PAOS_SLOT_WRITE_CUT_READY",
            "cut-after-commit": "PAOS_CUT_READY",
            "full-disk-cut": "PAOS_FULL_DISK_CUT_READY",
            "reserve-full-disk-cut": "PAOS_EXT4_RESERVE_CUT_READY",
            "reserve-transaction-cut": "PAOS_STORAGE_CRASH_CUT_READY after-reserve-release",
            "reserve-commit-cut": "PAOS_INVOCATION_COMMIT_DURABLE_BEFORE_REPLY",
            "reserve-precommit-cut": "PAOS_EXT4_PRECOMMIT_CUT_READY",
            "invocation-cut": "PAOS_INVOCATION_COMMIT_PENDING",
            "migration-cut": "PAOS_MIGRATION_COMMIT_PENDING",
        }[phase]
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
    require(
        [line for line in lines if line.startswith("PAOS_ARCH ")] == [f"PAOS_ARCH {arch}"],
        f"{phase}: Linux did not detect the expected architecture",
    )
    release = kernel_release((path.parent / "inputs.txt").read_text(encoding="utf-8").splitlines(), arch)
    require(
        [line for line in lines if line.startswith("PAOS_KERNEL")] ==
        ([f"PAOS_KERNEL {release}"] if release else []),
        f"{phase}: guest kernel release differs from build inputs",
    )
    manifest = path.parent / "target.json"
    require(manifest.is_file() and manifest.stat().st_size > 0, f"{phase}: missing target manifest")
    target_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
    require(
        [line for line in lines if line.startswith("PAOS_TARGET_SHA256")]
        == [f"PAOS_TARGET_SHA256 {target_hash}"],
        f"{phase}: expected exactly one matching guest target digest",
    )
    require(
        [line for line in lines if line.startswith("PAOS_FIRMWARE ")]
        == [f"PAOS_FIRMWARE {firmware}"],
        f"{phase}: Linux did not detect the expected firmware",
    )

    def require_grub_marker(tag, value):
        markers = [(i, line) for i, line in enumerate(lines) if line.startswith(tag + " ")]
        require(
            len(markers) == 1 and markers[0][0] < boot_lines[0]
            and markers[0][1] == f"{tag} {value}",
            f"{phase}: expected one exact GRUB marker {tag} {value} before Linux boot",
        )

    if guest_phase in {"first", "recovery"}:
        require_grub_marker("PAOS_GRUB_BOOT", firmware)
    if phase.startswith("slot-"):
        slot = "B" if phase in {"slot-b", "slot-confirm", "slot-default"} else "A"
        require_grub_marker("PAOS_SLOT", slot)
    boot_id = uuid.UUID(lines[boot_lines[0]].split()[1])
    records = {}
    for line in lines:
        if line.startswith("PAOS_JSON "):
            _, key, payload = line.split(" ", 2)
            require(key not in records, f"{phase}: duplicate record {key}")
            records[key] = json.loads(payload)
    require(records.keys() == expected_records, f"{phase}: unexpected records {records.keys()}")
    return boot_id, records


def verify_pair(evidence, initial, resumed, *, arch, interrupted=False):
    first_id, first = read_boot(
        evidence / f"{initial}.log", initial, {"receipt", "after"},
        arch=arch, interrupted=interrupted,
    )
    recovery_id, recovery = read_boot(
        evidence / f"{resumed}.log", resumed, {"before", "receipt", "denial", "audit", "after"},
        arch=arch,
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


def verify_full_storage(evidence, arch):
    cut_id, cut = read_boot(
        evidence / "full-disk-cut.log", "full-disk-cut",
        {"prior_receipt", "before", "audit", "available_kib", "denial", "after", "queued"},
        arch=arch, interrupted=True,
    )
    recovery_id, recovery = read_boot(
        evidence / "full-disk-recovery.log", "full-disk-recovery",
        {"reboot_kib", "available_kib", "before", "audit", "queued", "prior_receipt",
         "receipt", "replay", "after", "final_audit"},
        arch=arch,
    )
    require(0 <= cut["available_kib"] < 4, "expected less space than a SQLite page")
    require(0 <= recovery["reboot_kib"] < recovery["available_kib"],
            "guest did not regain usable space by removing the filler")
    require(cut["denial"]["code"] == "RESOURCE_EXHAUSTED", "full disk did not reject the write")
    require(cut["before"] == cut["after"] == recovery["before"], "failed write changed counters")
    pending = cut["queued"]
    require(pending == recovery["queued"] and pending["run_id"] == "run:capacity"
            and pending["run_status"] == "queued" and pending["invocation_id"] is None,
            "failed write changed the queued run")
    prior = cut["prior_receipt"]
    require(prior["invocation_id"] == "inv:boot" and prior["replayed"] is False
            and recovery["prior_receipt"] == {**prior, "replayed": True},
            "original receipt did not survive the full disk and power cut")
    result = recovery["receipt"]
    require(result["run_id"] == "run:capacity" and result["invocation_id"] == "inv:capacity"
            and result["replayed"] is False and recovery["replay"] == {**result, "replayed": True},
            "retry did not commit and replay the original request")
    for counter in ("consumed_calls", "completed_invocations"):
        require(cut["before"][counter] == 1 and recovery["after"][counter] == 2,
                f"unexpected change in {counter}")
    original_audit = cut["audit"]["events"]
    final_audit = recovery["final_audit"]["events"]
    require(original_audit == recovery["audit"]["events"] == final_audit[:len(original_audit)],
            "full disk or recovery changed committed audit records")
    require(
        [(event["seq"], event["action"], event["request_id"]) for event in final_audit]
        == [
            (1, "grant.issue", "grant:boot"),
            (2, "grant.issue", "grant:capacity"),
            (3, "invocation.authorize", "inv:boot"),
            (4, "invocation.complete", "inv:boot"),
            (5, "invocation.replay", "inv:boot"),
            (6, "invocation.authorize", "inv:capacity"),
            (7, "invocation.complete", "inv:capacity"),
            (8, "invocation.replay", "inv:capacity"),
        ],
        "expected only one completion for each request in the recovered audit",
    )
    print("PASS full guest disk and power cut: no failed commit, prior receipt intact, retry charged once")
    return cut_id, recovery_id


def verify_reserved_full_storage(evidence, arch):
    cut_id, cut = read_boot(
        evidence / "reserve-full-disk-cut.log", "reserve-full-disk-cut",
        {"prior_receipt", "enabled_storage", "initial_storage", "before", "audit",
         "available_kib", "denial", "after", "degraded_storage", "degraded_audit", "queued"},
        arch=arch, interrupted=True,
    )
    recovery_id, recovery = read_boot(
        evidence / "reserve-full-disk-recovery.log", "reserve-full-disk-recovery",
        {"reboot_kib", "available_kib", "before", "storage_before", "audit", "queued",
         "recovery_receipt", "after_recovery", "storage_ready", "recovered_audit",
         "prior_receipt", "receipt", "replay", "after", "final_audit"},
        arch=arch,
    )
    require(cut_id != recovery_id, "expected two distinct reserve-profile guest boots")
    require(cut["initial_storage"]["status"] == "ready"
            and cut["initial_storage"]["reserve_bytes"] == 65536,
            "QEMU did not enable the expected ext4 reserve profile")
    require(64 <= cut["available_kib"] <= 160,
            "the reserve profile fixture did not preserve only admission headroom")
    require(cut["denial"]["code"] == "RESOURCE_EXHAUSTED",
            "the reserve-profile write did not fail closed on full storage")
    require(cut["before"]["storage"]["status"] == "ready"
            and cut["after"]["storage"]["status"] == "degraded"
            and cut["degraded_storage"]["status"] == "degraded",
            "ENOSPC did not durably enter degraded storage state")
    for counter in ("consumed_calls", "completed_invocations"):
        require(cut["before"][counter] == cut["after"][counter] == 1,
                f"failed invocation changed {counter}")
    require(cut["after"] == recovery["before"],
            "the abrupt VM stop changed the committed degraded status")
    require(cut["degraded_audit"] == recovery["audit"],
            "degraded audit history did not survive the virtual power cut")
    queued = cut["queued"]
    require(queued == recovery["queued"] and queued["run_id"] == "run:capacity"
            and queued["run_status"] == "queued" and queued["invocation_id"] is None,
            "the rejected request did not remain queued across the virtual power cut")
    degraded_events = cut["degraded_audit"]["events"]
    require(any(event["action"] == "storage.reserve.enable" for event in degraded_events)
            and degraded_events[-1]["action"] == "storage.degraded",
            "reserve activation or ENOSPC degradation was not audited")
    require(recovery["storage_before"]["status"] == "degraded",
            "reboot did not preserve the degraded storage state")
    receipt = recovery["recovery_receipt"]
    require(receipt["status"] == "recovered"
            and receipt["recovery_id"] == "recovery:qemu-ext4-full"
            and receipt["reserve_bytes"] == 65536
            and receipt["generation"] == 2,
            "operator recovery returned the wrong durable receipt")
    require(recovery["storage_ready"]["status"] == "ready"
            and recovery["storage_ready"]["reserve_bytes"] == 65536
            and recovery["storage_ready"]["generation"] == 2,
            "operator recovery did not restore the configured reserve")
    recovered_events = recovery["recovered_audit"]["events"]
    require(recovered_events[:len(degraded_events)] == degraded_events
            and recovered_events[-1]["action"] == "storage.recover",
            "recovery did not preserve and extend the degraded audit history")
    require(cut["prior_receipt"]["replayed"] is False
            and recovery["prior_receipt"] == {**cut["prior_receipt"], "replayed": True},
            "the committed receipt did not survive reserve recovery")
    result = recovery["receipt"]
    require(result["run_id"] == "run:capacity" and result["invocation_id"] == "inv:capacity"
            and result["replayed"] is False
            and recovery["replay"] == {**result, "replayed": True},
            "the queued invocation did not complete and replay after recovery")
    for counter in ("consumed_calls", "completed_invocations"):
        require(cut["before"][counter] == 1 and recovery["after"][counter] == 2,
                f"unexpected post-recovery change in {counter}")
    final_events = recovery["final_audit"]["events"]
    require(final_events[:len(recovered_events)] == recovered_events,
            "invocation retry changed the committed recovery audit prefix")
    require([(row["action"], row["request_id"]) for row in final_events[len(recovered_events):]] == [
        ("invocation.replay", "inv:boot"),
        ("invocation.authorize", "inv:capacity"),
        ("invocation.complete", "inv:capacity"),
        ("invocation.replay", "inv:capacity"),
    ], "unexpected audit tail after ext4 reserve recovery")
    print("PASS ext4 reserve ENOSPC, virtual power cut, durable recovery and one-charge retry")
    return cut_id, recovery_id


def verify_ext4_transaction_cut(evidence, arch):
    cut_id, cut = read_boot(
        evidence / "reserve-transaction-cut.log", "reserve-transaction-cut",
        {"prior_receipt", "initial_storage", "before", "audit", "queued", "available_kib"},
        arch=arch, interrupted=True,
    )
    recovery_id, recovery = read_boot(
        evidence / "reserve-transaction-recovery.log", "reserve-transaction-recovery",
        {"reboot_kib", "available_kib", "before", "storage_before", "audit", "queued",
         "rollback", "recovery_receipt", "after_recovery", "storage_ready", "recovered_audit",
         "prior_receipt", "receipt", "replay", "after", "final_audit"},
        arch=arch,
    )
    require(cut_id != recovery_id, "expected two distinct transaction-cut guest boots")
    require(cut["initial_storage"]["status"] == "ready"
            and cut["initial_storage"]["reserve_bytes"] == 65536,
            "transaction-cut fixture did not enable the expected ext4 reserve profile")
    require(1024 < cut["available_kib"] <= 8192,
            "transaction-cut fixture was not close enough to ext4 exhaustion")
    require(cut["before"]["storage"]["status"] == "ready"
            and cut["before"]["consumed_calls"] == 1
            and cut["before"]["completed_invocations"] == 1,
            "transaction-cut fixture did not begin with one committed invocation")
    queued = cut["queued"]
    require(queued["run_id"] == "run:capacity" and queued["run_status"] == "queued"
            and queued["invocation_id"] is None,
            "transaction-cut request was not queued before the failed invocation")
    require(recovery["before"]["storage"]["status"] == "degraded"
            and recovery["before"]["storage"]["write_intent"] == "active"
            and recovery["storage_before"]["status"] == "degraded",
            "the interrupted write intent did not fence writes after the virtual power cut")
    for counter in ("consumed_calls", "completed_invocations"):
        require(recovery["before"][counter] == cut["before"][counter] == 1,
                f"interrupted full transaction changed {counter}")
    require(recovery["audit"]["events"] == cut["audit"]["events"],
            "the cut changed the committed audit prefix before operator recovery")
    require(recovery["queued"] == queued,
            "the interrupted request acquired an invocation binding or left the queue")
    require(recovery["rollback"] == {"growth_rows": 0, "binding_exists": False},
            "the failed SQLite transaction left trigger data or an invocation binding")
    require(recovery["prior_receipt"] == {**cut["prior_receipt"], "replayed": True},
            "the previously committed receipt did not survive the transaction cut")
    receipt = recovery["recovery_receipt"]
    require(receipt["status"] == "recovered"
            and receipt["recovery_id"] == "recovery:qemu-ext4-transaction"
            and receipt["reserve_bytes"] == 65536 and receipt["generation"] == 2,
            "operator recovery returned the wrong transaction-cut recovery receipt")
    require(recovery["storage_ready"]["status"] == "ready"
            and recovery["storage_ready"]["reserve_bytes"] == 65536
            and recovery["storage_ready"]["generation"] == 2,
            "operator recovery did not restore the ext4 reserve")
    recovered_events = recovery["recovered_audit"]["events"]
    require(recovered_events[:-2] == cut["audit"]["events"]
            and [(row["action"], row["request_id"]) for row in recovered_events[-2:]] == [
                ("storage.degraded", "storage:degraded:1"),
                ("storage.recover", "storage:recovery:qemu-ext4-transaction"),
            ]
            and recovery["storage_ready"]["write_intent"] == "clean",
            "recovery did not preserve and extend the degraded audit history")
    result = recovery["receipt"]
    require(result["run_id"] == "run:capacity" and result["invocation_id"] == "inv:capacity"
            and result["replayed"] is False
            and recovery["replay"] == {**result, "replayed": True},
            "the queued invocation did not retry and replay exactly once after recovery")
    for counter in ("consumed_calls", "completed_invocations"):
        require(recovery["after"][counter] == 2,
                f"recovery retry did not charge exactly once for {counter}")
    final_events = recovery["final_audit"]["events"]
    require(final_events[:len(recovered_events)] == recovered_events
            and [(row["action"], row["request_id"])
                 for row in final_events[len(recovered_events):]] == [
                     ("invocation.replay", "inv:boot"),
                     ("invocation.authorize", "inv:capacity"),
                     ("invocation.complete", "inv:capacity"),
                     ("invocation.replay", "inv:capacity"),
                 ], "unexpected audit tail after recovery and idempotent retry")
    print("PASS ext4 ENOSPC transaction rollback, abrupt virtual power cut after reserve release, recovery and one-charge retry")
    return cut_id, recovery_id


def verify_ext4_commit_cut(evidence, arch):
    cut_id, cut = read_boot(
        evidence / "reserve-commit-cut.log", "reserve-commit-cut",
        {"prior_receipt", "before", "audit", "queued", "initial_storage", "available_kib"},
        arch=arch, interrupted=True,
    )
    recovery_id, recovery = read_boot(
        evidence / "reserve-commit-recovery.log", "reserve-commit-recovery",
        {"reboot_kib", "reclaimed_kib", "available_kib", "before", "storage_before",
         "audit", "run", "receipt", "replay", "after", "final_audit", "space"},
        arch=arch,
    )
    recovery_log = (evidence / "reserve-commit-recovery.log").read_text(
        encoding="utf-8", errors="replace").splitlines()
    require("PAOS_PROTECTED_FIXTURE_FILE_PRESERVED" in recovery_log,
            "selective pressure-file cleanup changed the separate protected fixture file")
    require(cut_id != recovery_id, "expected two distinct near-full transaction boots")
    require(cut["initial_storage"]["status"] == "ready"
            and cut["initial_storage"]["reserve_bytes"] == 65536,
            "commit-cut fixture did not enable the expected ext4 reserve profile")
    require(1024 < cut["available_kib"] <= 8192,
            "the commit-cut fixture was not close enough to ext4 exhaustion")
    cut_log = (evidence / "reserve-commit-cut.log").read_text(
        encoding="utf-8", errors="replace").splitlines()
    full_markers = [line for line in cut_log
                    if line.startswith("PAOS_EXT4_DISK_FULL_AFTER_COMMIT available_kib=")]
    require(len(full_markers) == 1,
            "the invocation was not followed by one explicit ext4 ENOSPC marker")
    try:
        full_kib = int(full_markers[0].split("=", 1)[1])
    except ValueError:
        raise AssertionError("the ext4 ENOSPC marker has an invalid available-space value")
    require(0 <= full_kib <= 3,
            f"ext4 was not full after the commit: {full_kib} KiB remain")
    require(cut_log.index(full_markers[0]) < cut_log.index(
                "PAOS_INVOCATION_COMMIT_DURABLE_BEFORE_REPLY"),
            "the ext4 ENOSPC event did not precede the power cut marker")
    require(cut["before"]["storage"]["status"] == "ready"
            and cut["before"]["consumed_calls"] == 1
            and cut["before"]["completed_invocations"] == 1,
            "commit-cut fixture did not begin with one committed invocation on ready storage")
    queued = cut["queued"]
    require(queued["run_id"] == "run:capacity" and queued["run_status"] == "queued"
            and queued["invocation_id"] is None,
            "commit-cut request was not queued before submission")
    require(cut["prior_receipt"]["invocation_id"] == "inv:boot"
            and cut["prior_receipt"]["replayed"] is False,
            "the seed receipt was not committed before the near-full transaction")

    before = recovery["before"]
    require(before["storage"]["status"] == "ready"
            and before["consumed_calls"] == 2
            and before["completed_invocations"] == 2,
            "the committed invocation did not survive the abrupt virtual power cut")
    require(recovery["storage_before"]["status"] == "ready",
            "near-full recovery unexpectedly degraded the reserve profile")
    require(0 <= recovery["reboot_kib"] <= 256,
            "ext4 journal replay left too much free space before fixture reclamation")
    require(recovery["reclaimed_kib"] > 8192,
            "recovery did not reclaim the fixture-owned pressure file")
    require(1024 < recovery["available_kib"] <= 8192,
            "recovery was not rerun with ext4 near full after fixture reclamation")
    run = recovery["run"]
    require(run["run_id"] == "run:capacity" and run["run_status"] == "succeeded"
            and run["invocation_id"] == "inv:capacity",
            "the committed transaction did not retain its terminal run binding")
    receipt = recovery["receipt"]
    require(receipt["invocation_id"] == "inv:capacity"
            and receipt["run_id"] == "run:capacity"
            and receipt["replayed"] is True
            and receipt["result"]["simulated"] is True
            and receipt["result"]["temperature"] == 25.3,
            "retry after the lost reply did not return the committed receipt")
    require(recovery["replay"] == receipt,
            "repeating the lost-reply request changed its durable receipt")
    require(recovery["after"]["consumed_calls"] == 2
            and recovery["after"]["completed_invocations"] == 2,
            "receipt replay charged the committed invocation more than once")

    initial_events = cut["audit"]["events"]
    committed_events = recovery["audit"]["events"]
    require(committed_events[:len(initial_events)] == initial_events
            and [(row["action"], row["request_id"])
                 for row in committed_events[len(initial_events):]] == [
                     ("invocation.authorize", "inv:capacity"),
                     ("invocation.complete", "inv:capacity"),
                 ], "the near-full commit did not persist exactly one complete audit sequence")
    final_events = recovery["final_audit"]["events"]
    require(final_events[:len(committed_events)] == committed_events
            and [(row["action"], row["request_id"])
                 for row in final_events[len(committed_events):]] == [
                     ("invocation.replay", "inv:capacity"),
                     ("invocation.replay", "inv:capacity"),
                 ], "the retries changed the committed audit prefix or charged a second completion")
    space = recovery["space"]
    require(1024 < space["before_cleanup_kib"] <= 8192
            and space["before_cleanup_kib"] < space["after_cleanup_kib"],
            "receipt replay left the near-full range or cleanup did not reclaim the pressure file")
    print("PASS ext4 ENOSPC after durable commit, abrupt virtual power cut before reply, selective fixture reclamation, near-full receipt replay and one-charge accounting")
    return cut_id, recovery_id


def verify_ext4_precommit_cut(evidence, arch):
    cut_id, cut = read_boot(
        evidence / "reserve-precommit-cut.log", "reserve-precommit-cut",
        {"prior_receipt", "before", "audit", "queued", "initial_storage", "available_kib"},
        arch=arch, interrupted=True,
    )
    recovery_id, recovery = read_boot(
        evidence / "reserve-precommit-recovery.log", "reserve-precommit-recovery",
        {"reboot_kib", "reclaimed_kib", "available_kib", "before", "storage_before",
         "audit", "queued", "rollback", "recovery_receipt", "after_recovery",
         "storage_ready", "recovered_audit", "prior_receipt", "receipt", "replay",
         "after", "final_audit"},
        arch=arch,
    )
    require(cut_id != recovery_id, "expected two distinct pre-commit guest boots")
    require(cut["initial_storage"]["status"] == "ready"
            and cut["initial_storage"]["reserve_bytes"] == 65536,
            "pre-commit fixture did not enable the expected ext4 reserve profile")
    require(1024 < cut["available_kib"] <= 8192,
            "pre-commit fixture was not close enough to ext4 exhaustion")
    cut_log = (evidence / "reserve-precommit-cut.log").read_text(
        encoding="utf-8", errors="replace").splitlines()
    full_markers = [line for line in cut_log if line == "PAOS_EXT4_DISK_FULL_BEFORE_COMMIT"]
    require(len(full_markers) == 1,
            "the ext4 filesystem did not reach ENOSPC before the transaction cut")
    require(cut_log.index(full_markers[0]) < cut_log.index("PAOS_EXT4_PRECOMMIT_CUT_READY"),
            "the ext4 ENOSPC event did not precede the virtual power cut")
    require(cut["before"]["storage"]["status"] == "ready"
            and cut["before"]["consumed_calls"] == 1
            and cut["before"]["completed_invocations"] == 1,
            "pre-commit fixture did not begin with one committed invocation")
    require(cut["queued"]["run_status"] == "queued"
            and cut["queued"]["invocation_id"] is None,
            "pre-commit request was not queued before submission")
    require(cut["prior_receipt"]["invocation_id"] == "inv:boot"
            and cut["prior_receipt"]["replayed"] is False,
            "the prior receipt was not committed before the near-full request")

    before = recovery["before"]
    require(before["storage"]["status"] == "degraded"
            and before["storage"]["write_intent"] == "active"
            and before["consumed_calls"] == 1
            and before["completed_invocations"] == 1,
            "the interrupted write intent did not block writes after the abrupt virtual power cut")
    require(recovery["storage_before"]["status"] == "degraded",
            "the interrupted write intent did not leave the reserve profile degraded")
    require(recovery["audit"] == cut["audit"],
            "the pre-commit cut changed the previously committed audit prefix")
    require(recovery["queued"] == cut["queued"],
            "pre-commit recovery changed the queued run or created a binding")
    require(recovery["rollback"] == {"binding_exists": False},
            "the interrupted transaction left its idempotency binding")
    require(recovery["prior_receipt"] == {**cut["prior_receipt"], "replayed": True},
            "the previously committed receipt did not survive the pre-commit cut")
    recovery_receipt = recovery["recovery_receipt"]
    require(recovery_receipt["status"] == "recovered"
            and recovery_receipt["recovery_id"] == "recovery:qemu-ext4-precommit"
            and recovery_receipt["reserve_bytes"] == 65536
            and recovery_receipt["generation"] == 2,
            "operator recovery returned the wrong pre-commit recovery receipt")
    require(recovery["after_recovery"]["storage"]["status"] == "ready"
            and recovery["after_recovery"]["storage"]["generation"] == 2
            and recovery["after_recovery"]["consumed_calls"] == 1
            and recovery["after_recovery"]["completed_invocations"] == 1
            and recovery["after_recovery"]["storage"]["write_intent"] == "clean"
            and recovery["storage_ready"]["status"] == "ready"
            and recovery["storage_ready"]["generation"] == 2,
            "operator recovery did not clear the intent while preserving pre-commit state")
    recovered_events = recovery["recovered_audit"]["events"]
    require(recovered_events[:-2] == recovery["audit"]["events"]
            and [(row["action"], row["request_id"]) for row in recovered_events[-2:]] == [
                ("storage.degraded", "storage:degraded:1"),
                ("storage.recover", "storage:recovery:qemu-ext4-precommit"),
            ], "pre-commit recovery did not preserve and extend the audit prefix")
    require(0 <= recovery["reboot_kib"] <= 256,
            "ext4 journal replay left too much free space before fixture reclamation")
    require(recovery["reclaimed_kib"] > 8192,
            "recovery did not reclaim the fixture-owned pressure file")
    require(1024 < recovery["available_kib"] <= 8192,
            "the retry was not performed with ext4 near full")

    receipt = recovery["receipt"]
    require(receipt["invocation_id"] == "inv:capacity"
            and receipt["run_id"] == "run:capacity"
            and receipt["replayed"] is False
            and receipt["result"]["simulated"] is True
            and receipt["result"]["temperature"] == 25.3,
            "retry after rollback did not create the expected first receipt")
    require(recovery["replay"] == {**receipt, "replayed": True},
            "repeating the successful retry changed its durable receipt")
    require(recovery["after"]["consumed_calls"] == 2
            and recovery["after"]["completed_invocations"] == 2,
            "retry after the uncommitted cut was not charged exactly once")
    events = recovery["final_audit"]["events"]
    require(events[:len(recovered_events)] == recovered_events
            and [(row["action"], row["request_id"])
                 for row in events[len(recovered_events):]] == [
                     ("invocation.replay", "inv:boot"),
                     ("invocation.authorize", "inv:capacity"),
                     ("invocation.complete", "inv:capacity"),
                     ("invocation.replay", "inv:capacity"),
                 ],
            "the pre-commit cut changed prior audit history or duplicated the retry")
    recovery_log = (evidence / "reserve-precommit-recovery.log").read_text(
        encoding="utf-8", errors="replace").splitlines()
    require("PAOS_PROTECTED_FIXTURE_FILE_PRESERVED" in recovery_log,
            "pre-commit cleanup changed the separate protected fixture file")
    print("PASS near-full ext4 ENOSPC before commit, abrupt power cut, durable-intent recovery and one-charge retry")
    return cut_id, recovery_id


def verify_invocation_cut(evidence, arch):
    recovery_log = evidence / "invocation-recovery.log"
    cut_id, cut = read_boot(
        evidence / "invocation-cut.log", "invocation-cut",
        {"prior_receipt", "wal_bytes", "before", "audit", "queued"}, arch=arch, interrupted=True,
    )
    recovery_id, recovery = read_boot(
        recovery_log, "invocation-recovery",
        {"before", "audit", "queued", "prior_receipt", "receipt", "replay", "after", "final_audit"},
        arch=arch,
    )
    require(cut["wal_bytes"] > 32, "no WAL frames before commit")
    require("PAOS_INVOCATION_SPILL_ROLLED_BACK" in
            recovery_log.read_text(encoding="utf-8", errors="replace").splitlines(),
            "recovery did not verify that the uncommitted rows vanished")
    require(cut["before"] == recovery["before"], "uncommitted invocation changed counters")
    queued = cut["queued"]
    require(queued == recovery["queued"] and queued["run_id"] == "run:cut"
            and queued["run_status"] == "queued" and queued["invocation_id"] is None,
            "interrupted run did not recover as queued without an invocation")
    require(cut["prior_receipt"]["replayed"] is False
            and recovery["prior_receipt"] == {**cut["prior_receipt"], "replayed": True},
            "the committed receipt was not retained")
    receipt = recovery["receipt"]
    require(receipt["run_id"] == "run:cut" and receipt["invocation_id"] == "req:cut"
            and receipt["replayed"] is False and recovery["replay"] == {**receipt, "replayed": True},
            "retry did not commit and replay the same invocation")
    for counter in ("consumed_calls", "completed_invocations"):
        require(cut["before"][counter] == 1 and recovery["after"][counter] == 2,
                f"unexpected change in {counter}")
    original = cut["audit"]["events"]
    final = recovery["final_audit"]["events"]
    require(len(original) == 4 and original == recovery["audit"]["events"] == final[:4],
            "the committed audit prefix changed")
    require([(row["action"], row["request_id"]) for row in final[4:]] == [
        ("invocation.replay", "inv:boot"), ("invocation.authorize", "req:cut"),
        ("invocation.complete", "req:cut"), ("invocation.replay", "req:cut"),
    ], "unexpected audit tail after retry")
    print("PASS power cut before invocation commit: uncommitted WAL discarded and retry charged once")
    return cut_id, recovery_id


def verify_slot_write(evidence, arch, seed):
    cut_id, _ = read_boot(
        evidence / "slot-write-cut.log", "slot-write-cut", set(), arch=arch, interrupted=True,
    )
    recovered_id, recovered = read_boot(
        evidence / "slot-write-recovered.log", "slot-write-recovered",
        {"before", "denial", "audit", "run", "after"}, arch=arch,
    )
    sizes, partial_hash, prefix_hash = (evidence / "slot-write-payload.txt").read_text().splitlines()
    partial_size, candidate_size = map(int, sizes.split())
    require(partial_size == 1024 * 1024 < candidate_size, "expected the first MiB of a larger candidate")
    require(partial_hash.split()[0] == prefix_hash.split()[0], "partial slot bytes differ from the candidate")
    entries = {
        line.split("/")[5] for line in (evidence / "slot-write-directory.txt").read_text().splitlines()
        if line.startswith("/")
    }
    require("slot-b.cpio.gz.partial" in entries, "staged file is missing after the cut")
    require(entries.isdisjoint({"slot-b.cpio.gz", "paos-b-active", "exercise-write-cut"}),
            "interrupted staging published a candidate or left the write fixture armed")
    require((evidence / "slot-write-request.txt").read_text().splitlines() == [],
            "interrupted staging armed the trial")
    before, after = (evidence / "slot-write-data-before-after.txt").read_text().splitlines()
    require(before == after, "interrupted staging wrote to the PAOS data disk")
    require(recovered["run"] == seed["run"], "previous invocation changed after interrupted staging")
    require(recovered["before"] == seed["after"], "PAOS counters changed during staging")
    require(recovered["after"] == {
        **recovered["before"], "audit_records": recovered["before"]["audit_records"] + 1,
    }, "the recovery probe should add only its denial audit record")
    require(recovered["denial"]["code"] == "REVOKED", "revocation was lost after interrupted staging")
    events = recovered["audit"]["events"]
    require(events[:-1] == seed["audit"]["events"], "interrupted staging changed earlier audit records")
    require(events[-1]["action"] == "invocation.deny" and events[-1]["outcome"] == "REVOKED",
            "recovery did not audit the revoked grant")
    print("PASS interrupted B payload write: partial bytes persisted, A retained its invocation and revocation")
    return cut_id, recovered_id, recovered


def verify_slots(evidence, arch):
    seed_id, seed = read_boot(
        evidence / "slot-seed.log", "slot-seed",
        {"receipt", "denial", "audit", "run", "after"}, arch=arch,
    )
    cut_id, write_recovered_id, write_recovered = verify_slot_write(evidence, arch, seed)
    trial_id, _ = read_boot(
        evidence / "slot-b.log", "slot-b", set(), arch=arch, interrupted=True,
    )
    resumed_id, resumed = read_boot(
        evidence / "slot-recovered.log", "slot-recovered",
        {"before", "denial", "audit", "run", "after"}, arch=arch,
    )
    require(
        (evidence / "slot-request.txt").read_text().splitlines() == ["paos_trial=B"],
        "B was not requested",
    )
    require(
        (evidence / "slot-request-after.txt").read_text().splitlines() in ([], ["paos_trial="]),
        "the one-time boot request was not cleared",
    )
    payloads = (evidence / "slot-payloads.txt").read_text().splitlines()
    require(len(payloads) == 2 and payloads[0].split()[0] != payloads[1].split()[0],
            "the two boot slots have identical payloads")
    hashes = (evidence / "slot-data-before-after.txt").read_text().splitlines()
    require(len(hashes) == 2 and hashes[0] == hashes[1], "failed slot changed the data disk")
    require(resumed["before"] == write_recovered["after"], "slot A did not preserve PAOS counters")
    require(resumed["run"] == seed["run"], "slot A did not preserve the recorded invocation")
    require(resumed["run"]["invocation_id"] == seed["receipt"]["invocation_id"], "wrong invocation")
    require(resumed["run"]["invocation_status"] == "succeeded", "completion was lost")
    require(
        seed["denial"]["code"] == resumed["denial"]["code"] == "REVOKED",
        "slot A failed to preserve revocation across the failed update",
    )
    original = seed["audit"]["events"]
    restored = resumed["audit"]["events"]
    require(
        [event["action"] for event in original]
        == ["grant.issue", "invocation.authorize", "invocation.complete", "grant.revoke", "invocation.deny"],
        "unexpected pre-trial audit sequence",
    )
    require(restored[:-1] == write_recovered["audit"]["events"], "slot A changed the original audit records")
    require(
        restored[-1]["action"] == "invocation.deny" and restored[-1]["outcome"] == "REVOKED",
        "slot A did not log the recovered denial",
    )
    for status in (seed["after"], resumed["after"]):
        require(status["consumed_calls"] == status["completed_invocations"] == 1, "duplicate invocation")
    print("PASS slot A → failed B → slot A: prior invocation and revocation preserved")
    confirmed_id, confirmed = read_boot(
        evidence / "slot-confirm.log", "slot-confirm",
        {"before", "denial", "audit", "run", "after"}, arch=arch,
    )
    default_id, default = read_boot(
        evidence / "slot-default.log", "slot-default",
        {"before", "denial", "audit", "run", "after"}, arch=arch,
    )
    require(
        (evidence / "slot-confirm.log").read_text().splitlines().count("PAOS_SLOT_CONFIRMED B") == 1,
        "guest did not confirm B",
    )
    require(
        (evidence / "slot-active.txt").read_text().splitlines() == ["B"],
        "the guest did not persist its default slot selection",
    )
    require(
        (evidence / "slot-confirmed-request.txt").read_text().splitlines() in ([], ["paos_trial="]),
        "default B was still a one-time request",
    )
    control_hashes = (evidence / "slot-control-before-after.txt").read_text().splitlines()
    require(
        len(control_hashes) == 2 and control_hashes[0] == control_hashes[1],
        "booting the confirmed default modified its boot-control disk",
    )
    for prior, current in ((resumed, confirmed), (confirmed, default)):
        require(current["before"] == prior["after"], "B did not preserve earlier PAOS state")
        require(current["run"] == seed["run"], "B changed the existing invocation")
        require(current["denial"]["code"] == "REVOKED", "B did not preserve revocation")
        events = current["audit"]["events"]
        require(events[:-1] == prior["audit"]["events"], "B changed earlier audit records")
        require(
            events[-1]["action"] == "invocation.deny" and events[-1]["outcome"] == "REVOKED",
            "B did not log the denial",
        )
        status = current["after"]
        require(status["consumed_calls"] == status["completed_invocations"] == 1, "duplicate invocation")
    print("PASS healthy trial B → default B: confirmation and prior PAOS state persisted")
    return seed_id, cut_id, write_recovered_id, trial_id, resumed_id, confirmed_id, default_id


def verify_database_upgrade(evidence, arch, *, migration_cut):
    common = {"build"}
    cases = [
        ("migration-seed", {"legacy_receipt", "audit", "after"}, 1, 1, [
            ("grant.issue", "ALLOW"), ("invocation.authorize", "ALLOW"),
            ("invocation.complete", "SIMULATED"), ("grant.issue", "ALLOW"), ("grant.revoke", "ALLOW"),
        ]),
        ("migration-upgrade", {"before", "legacy_receipt", "current_receipt", "denial", "audit", "after"}, 2, 1, [
            ("invocation.replay", "ALLOW"), ("invocation.deny", "REVOKED"),
            ("grant.issue", "ALLOW"), ("invocation.authorize", "ALLOW"), ("invocation.complete", "SIMULATED"),
        ]),
        ("migration-return", {"legacy_guard"}, 2, 1, None),
        ("migration-recover", {"before", "current_receipt", "denial", "audit", "after"}, 2, 2, [
            ("grant.revoke", "ALLOW"), ("invocation.deny", "REVOKED"), ("invocation.replay", "ALLOW"),
        ]),
    ]
    historical = "5afe9c6d8f441269bc3c197099b3279987e5dfaa"
    boots = []
    records = []
    prior_events = []
    last_status = None
    for phase, fields, completions, revoked, actions in cases:
        boot, record = read_boot(evidence / f"{phase}.log", phase, common | fields, arch=arch)
        boots.append(boot)
        expected_build = historical if phase in {"migration-seed", "migration-return"} else "current"
        require(record["build"] == expected_build, f"{phase}: wrong boot image")
        if "before" in record and last_status is not None:
            require(record["before"] == last_status, f"{phase}: storage changed across reboot")
        records.append(record)
        if "audit" in record:
            events = record["audit"]["events"]
            require(events[:len(prior_events)] == prior_events, f"{phase}: earlier audit records changed")
            require([(event["action"], event["outcome"]) for event in events[len(prior_events):]] == actions,
                    f"{phase}: unexpected audit changes")
            prior_events = events
        if "after" in record:
            status = record["after"]
            require(status["completed_invocations"] == status["consumed_calls"] == completions,
                    f"{phase}: completion or quota changed unexpectedly")
            require(status["revoked_grants"] == revoked, f"{phase}: wrong number of revoked grants")
            last_status = status
        if phase == "migration-return":
            require(record["legacy_guard"] == ["status", "active-replay", "revoked-invoke", "revoke-new"],
                    "legacy binary did not reject every migrated-database operation")
        if "denial" in fields:
            require(record["denial"]["error"] == "REVOKED", f"{phase}: revoked grant was accepted")

    seed, upgrade, rollback, recovered = records
    original = seed["legacy_receipt"]
    fresh = upgrade["current_receipt"]
    require(not original["replayed"] and not fresh["replayed"], "the seed receipts must be fresh")
    require(upgrade["legacy_receipt"] == {**original, "replayed": True},
            "legacy receipt changed during upgrade")
    require(recovered["current_receipt"] == {**fresh, "replayed": True},
            "current receipt or binding did not survive the rejected legacy access")
    if migration_cut:
        cut_id, cut = read_boot(
            evidence / "migration-cut.log", "migration-cut",
            {"build", "before", "audit"}, arch=arch, interrupted=True,
        )
        unchanged_log = evidence / "migration-unchanged.log"
        unchanged_id, unchanged = read_boot(
            unchanged_log, "migration-unchanged", common | {"before", "audit", "after"}, arch=arch,
        )
        require(unchanged_log.read_text().splitlines().count("PAOS_MIGRATION_LEGACY_SCHEMA") == 1,
                "the post-cut probe did not confirm the legacy schema")
        require(cut["build"] == unchanged["build"] == "current", "wrong migration probe image")
        require(cut["before"] == unchanged["before"] == unchanged["after"] == upgrade["before"] == seed["after"],
                "the interrupted migration changed durable status")
        require(cut["audit"] == unchanged["audit"] == seed["audit"],
                "the interrupted migration changed durable audit records")
        boots.extend((cut_id, unchanged_id))
        print("PASS power cut before migration commit: prior schema and state recovered, upgrade retry succeeded")
    print("PASS historical → current → rejected legacy access → current: receipts, quota and revocations preserved")
    return tuple(boots)


def build_summary(evidence, image):
    version = "paos-lab-build-2" if "boot_payloads" in image else "paos-lab-build-1"
    record = canonical({"format": version, "guest_boot": "not_run", "image": image})
    # Older archives and the first standalone check have no build summary yet.
    build = evidence / "build-image.json"
    if build.exists():
        require(build.read_bytes() == record, "standalone build differs from the verified image")
    return record


def verify_build_only(evidence, arch, iso):
    """Check the files handed to the boot phase without creating any boot evidence."""
    require(iso is not None, "build-only verification requires a live ISO")
    source = verify_build_provenance(evidence, arch)
    image = verify_image(evidence, arch, source, iso, initramfs=iso.with_name("initramfs.cpio.gz"))
    return build_summary(evidence, image)


def verify(evidence, arch, *, database_upgrade=False, migration_cut=False, invocation_cut=False, iso=None):
    require(arch in {"x86_64", "aarch64"}, f"unsupported lab architecture: {arch}")
    source = verify_build_provenance(evidence, arch)
    image = verify_image(evidence, arch, source, iso, database_upgrade=database_upgrade)
    record = canonical(image)
    if "boot_payloads" in image:
        require((evidence / "build-image.json").is_file(), "missing standalone v2 build summary")
    build_summary(evidence, image)
    uefi = verify_pair(evidence, "uefi-first", "uefi-recovery", arch=arch)
    cut = verify_pair(evidence, "cut-after-commit", "recover-after-cut", arch=arch, interrupted=True)
    boots = uefi + cut + verify_full_storage(evidence, arch)
    boots += verify_reserved_full_storage(evidence, arch)
    if arch == "x86_64":
        boots += verify_pair(evidence, "first", "recovery", arch=arch)
        boots += verify_slots(evidence, arch)
    if database_upgrade:
        boots += verify_database_upgrade(evidence, arch, migration_cut=migration_cut)
    if invocation_cut:
        boots += verify_ext4_transaction_cut(evidence, arch)
        boots += verify_ext4_commit_cut(evidence, arch)
        boots += verify_ext4_precommit_cut(evidence, arch)
        boots += verify_invocation_cut(evidence, arch)
    require(len(set(boots)) == len(boots), "expected distinct Linux boots")
    summary = evidence / "target-image.json"
    if iso is None:
        require(summary.read_bytes() == record, "archived lab summary differs from the build records")
        if "boot_payloads" in image:
            print("PASS archived QEMU v2 payload records and guest logs (ISO bytes not rechecked)")
        else:
            print("PASS legacy QEMU v1 replay only (no embedded kernel or initramfs evidence)")
    else:
        with summary.open("xb") as output:
            output.write(record)
        print("PASS QEMU target, live ISO kernel, initramfs, EFI, independent rebuild and guest logs (emulation only)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("arch", choices=("x86_64", "aarch64"))
    parser.add_argument("--iso", type=Path, help="verify live ISO and write target-image.json once")
    parser.add_argument("--build-only", action="store_true", help="check live build files without guest logs")
    for flag in ("--database-upgrade", "--migration-cut", "--invocation-cut"):
        parser.add_argument(flag, action="count", default=0)
    args = parser.parse_args()
    if max(args.database_upgrade, args.migration_cut, args.invocation_cut) > 1:
        parser.error("duplicate verification option")
    if args.migration_cut and not args.database_upgrade:
        parser.error("--migration-cut requires --database-upgrade")
    if args.build_only:
        if args.iso is None or args.database_upgrade or args.migration_cut or args.invocation_cut:
            parser.error("--build-only requires --iso and excludes boot checks")
        print(verify_build_only(args.evidence, args.arch, args.iso).decode("utf-8"), end="")
    else:
        del args.build_only
        verify(**vars(args))
