"""Run bounded PAOS reference checks and emit partial evidence, never a CTS verdict."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.verify_linux_quickstart import require, run, running_daemon

LEGACY_REVISION = "5afe9c6d8f441269bc3c197099b3279987e5dfaa"

SUITES = {
    "pilot": ["CTS-014"],
    "boot": ["CTS-038", "CTS-049"],
    "intelligence": ["CTS-104", "CTS-105", "CTS-106", "CTS-107", "CTS-110",
                     "CTS-112", "CTS-113", "CTS-117", "CTS-118"],
}

LINKS = {
    "CTS-014": ["REQ-014", "REQ-018", "REQ-032"],
    "CTS-038": ["REQ-038", "REQ-039"],
    "CTS-049": ["REQ-045"],
    "CTS-104": ["REQ-094", "REQ-095"],
    "CTS-105": ["REQ-094", "REQ-095"],
    "CTS-106": ["REQ-096"],
    "CTS-107": ["REQ-095", "REQ-096"],
    "CTS-110": ["REQ-098", "REQ-100"],
    "CTS-112": ["REQ-100"],
    "CTS-113": ["REQ-101"],
    "CTS-117": ["REQ-013", "REQ-070", "REQ-101", "REQ-102"],
    "CTS-118": ["REQ-031", "REQ-097", "REQ-098", "REQ-099"],
}
# Reconcile the runner and scope notes when a canonical case changes.
REVIEWED = {
    "CTS-014": "a102184a4a02f86ffcd70603ca820d7d067a889a9ca8f33e3b738cc8b2e4ffc8",
    "CTS-038": "065f03ba85b026731ac2bc2d42b1dede7774b4f898f6818933908d2da5c14e4d",
    "CTS-049": "15aaac03df5d55591d066a19d7d0966c28d2f47e07da12054712d89c3d656d63",
    "CTS-104": "603e7496309cddb72a13848c3e823689f3ed6665f648b3a465c79589d353a7d3",
    "CTS-105": "488a6d493e80a1aea75540e5ecd753fec917b671ce0604d6048d0c2c38f0571c",
    "CTS-106": "32b2c9ce29cdabb86df1c32a5513c9e6502cba5aefb899228127a50b238c7ccd",
    "CTS-107": "9f0450dbbd0e8bbe0eb7b7987d379d4f4377fa77d864ede32e07db5fdd59362d",
    "CTS-110": "850b99a1b03d86eac41bb6579d93fd8c5ea66dcd03fb19b4d43078542402bf73",
    "CTS-112": "46543e9cf17d30f5da99b2aac88377efaeec5726ec6092eb5d6e749fe4dd228a",
    "CTS-113": "42908ba0e93d3a90c107d513fc3a3d9a30297037749a8a10aa010803a0673712",
    "CTS-117": "67fb1503e13bf6c0af81bedf9551a7f50d0bb8931cd5988570caca9a886dec85",
    "CTS-118": "b02f05d9fa523afdd37ad911f2f0a91a421305d799136e66a1a2da8df486c469",
}


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def case_links(catalog, ids):
    require(catalog["version"] == "0.5", "review the new acceptance catalog first")
    links = []
    for case_id in ids:
        matches = [c for c in catalog["cases"] if c["id"] == case_id]
        require(len(matches) == 1 and matches[0]["requirements"] == LINKS[case_id],
                f"missing, ambiguous or changed traceability for {case_id}")
        definition = json.dumps(matches[0], sort_keys=True, separators=(",", ":")).encode()
        fingerprint = hashlib.sha256(definition).hexdigest()
        require(fingerprint == REVIEWED[case_id], f"review the updated definition of {case_id}")
        links.append({"id": case_id, "requirements": LINKS[case_id],
                      "case_sha256": fingerprint, "coverage": "partial"})
    return links


def send(stream, message):
    body = json.dumps(message, allow_nan=False).encode()
    stream.sendall(len(body).to_bytes(4, "big") + body)


def read_exact(stream, size):
    data = bytearray()
    while len(data) < size:
        chunk = stream.recv(size - len(data))
        require(chunk, "unexpected EOF in response frame")
        data.extend(chunk)
    return bytes(data)


def receive(stream):
    size = int.from_bytes(read_exact(stream, 4), "big")
    require(0 < size <= 16384, "invalid response size")
    return json.loads(read_exact(stream, size))


def changed_arguments(endpoint, request, first):
    # The pilot accepts Celsius only. Change the argument, preserving the key,
    # run, grant and invocation. This tests input rejection, not a second unit.
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
        stream.settimeout(5)
        stream.connect(str(endpoint))
        send(stream, {"kind": "hello", "profile": "paos-local-mock",
                      "protocol_version": "0.1", "required_features": ["capability.invoke"]})
        ack = receive(stream)
        require(ack == {"kind": "hello-ack", "profile": "paos-local-mock",
                        "protocol_version": "0.1", "features": ["capability.invoke"]},
                "handshake failed")
        request["sent_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        # Confirm the positive control on this same connection as replay 100.
        send(stream, request)
        require(receive(stream)["body"]["result"] == {**first, "replayed": True},
                "baseline envelope was not a replay")
        request["id"] = "msg:cts-unit-change"
        request["body"]["arguments"] = {"unit": "fahrenheit"}
        send(stream, request)
        require(stream.recv(1) == b"", "unexpected response to a disallowed unit")


def pilot(binaries):
    require(sys.platform == "linux" and os.geteuid() != 0, "requires an unprivileged Linux user")
    cli, daemon = binaries / "paos", binaries / "paos-locald"
    hashes = {exe.name: digest(exe) for exe in (cli, daemon)}
    fixture = ROOT / "spec/proposals/wp-002-envelope-examples.json"
    request = json.loads(fixture.read_text(encoding="utf-8"))["messages"]["invoke-request"]
    body = request["body"]
    require(body["arguments"] == {"unit": "celsius"}, "unexpected baseline arguments")
    with tempfile.TemporaryDirectory(prefix="paos-cts-", dir="/tmp") as folder:
        db, endpoint = Path(folder) / "pilot.db", Path(folder) / "local.sock"
        run(cli, db, "init")
        run(daemon, "prepare", db, body["run_id"])
        run(cli, db, "grant", body["grant_id"], "300", "1")
        call = (daemon, "call", endpoint, body["grant_id"], body["run_id"],
                body["invocation_id"], body["idempotency_key"])
        with running_daemon(daemon, db, endpoint):
            first = run(*call)
            require(first["replayed"] is False and first["result"]["simulated"] is True
                    and first["invocation_id"] == body["invocation_id"]
                    and first["run_id"] == body["run_id"], "unexpected initial receipt")
            for _ in range(50):
                require(run(*call) == {**first, "replayed": True}, "receipt mismatch before restart")

        with running_daemon(daemon, db, endpoint):
            for _ in range(49):
                require(run(*call) == {**first, "replayed": True}, "receipt mismatch after restart")
            changed_arguments(endpoint, request, first)
            rebound = (*call[:-2], "inv:other", call[-1])
            require(run(*rebound, expected=1)["code"] == "CONFLICT", "key binding changed")
            run(cli, db, "revoke", body["grant_id"])
            require(run(*call, expected=1)["code"] == "REVOKED", "revoked replay accepted")
        state = run(cli, db, "status")
        require(state["consumed_calls"] == state["completed_invocations"] == state["runs"] == 1,
                "duplicate charge, completion or run")
        events = run(cli, db, "audit", "0", "100")["events"]
        events.extend(run(cli, db, "audit", str(events[-1]["seq"]), "100")["events"])
        require([e["action"] for e in events] == [
            "grant.issue", "invocation.authorize", "invocation.complete",
            *(["invocation.replay"] * 100), "invocation.deny", "grant.revoke", "invocation.deny"
        ] and events[-3]["outcome"] == "CONFLICT" and events[-1]["outcome"] == "REVOKED",
                "unexpected durable audit history")
    return {"binary_sha256": hashes, "replays": 100, "daemon_restarts": 1,
            "completed": state["completed_invocations"], "charges": state["consumed_calls"],
            "changed_unit": "rejected_at_input", "changed_binding": "CONFLICT",
            "after_revocation": "REVOKED"}


def verify_binding(record, arch, revision, iso):
    require(record["format"] == "paos-lab-image-2" and record["scope"] == "qemu-only"
            and record["source_commit"] == revision and record["arch"] == arch,
            "different source, scope or target")
    # The lab checks the actual file extents, firmware inputs and guest release.
    # Do not issue a live partial report from a legacy archive without this evidence.
    required = {"kernel", "kernel_release", "initramfs", "efi",
                "firmware_sha256", "firmware_vars_sha256"}
    if arch == "x86_64":
        required.add("bios")
    payloads = record.get("boot_payloads")
    require(isinstance(payloads, dict) and payloads.keys() == required,
            "missing boot payload evidence")
    require(record["iso"] == iso.name == f"paos-{arch}.iso" and iso.stat().st_size > 0
            and type(record["iso_bytes"]) is int
            and record["iso_bytes"] == iso.stat().st_size and record["iso_sha256"] == digest(iso),
            "ISO differs from verified archive")


def boot(evidence, arch, iso, revision):
    # Log replay alone cannot check EFI bytes. Re-read the live ISO and adjacent
    # initramfs against the standalone build before checking the guest history.
    verifier = [sys.executable, "-B", str(ROOT / "distribution/qemu/verify.py"), str(evidence), arch]
    standalone = subprocess.run([*verifier, "--build-only", "--iso", str(iso)],
                                check=True, stdout=subprocess.PIPE, timeout=90)
    require(standalone.stdout == (evidence / "build-image.json").read_bytes(),
            "missing or inconsistent standalone build evidence")
    # Replay the complete lab, including migration, reserved space and commit cuts.
    subprocess.run([*verifier, "--database-upgrade", "--migration-cut", "--invocation-cut"],
                   check=True, stdout=sys.stderr, timeout=90)
    image = json.loads((evidence / "target-image.json").read_text(encoding="utf-8"))
    require(json.loads(standalone.stdout) == {
        "format": "paos-lab-build-2", "guest_boot": "not_run", "image": image,
    }, "booted image differs from the standalone build")
    verify_binding(image, arch, revision, iso)
    payload = (evidence / "target.json").read_bytes()
    require(image["target_sha256"] == hashlib.sha256(payload).hexdigest(), "lab target changed")
    return {"image": image, "target": json.loads(payload),
            "checks": ["boot-replay-revoke", "migration-cut", "invocation-cut",
                       "ext4-reserve", "ext4-transaction-cut", "ext4-commit-cut", "ext4-precommit-cut"]}


def intelligence():
    # The lab and daemon suites do not need the spec's jsonschema dependency.
    from cts.offline import exercise

    return exercise()


def checkout(suite):
    def git(directory, *args):
        return subprocess.check_output(["git", *args], cwd=directory, text=True, encoding="utf-8").strip()

    revision = git(ROOT, "rev-parse", "HEAD")
    paths = ["."]
    status = ["status", "--porcelain", "--untracked-files=normal", "--"]
    historical = ROOT / "legacy-pilot"
    if suite == "boot" and historical.is_dir() and not historical.is_symlink() and (historical / ".git").exists():
        # Only exclude the pinned checkout after verifying its own state.
        if git(historical, "rev-parse", "HEAD") != LEGACY_REVISION or git(historical, *status, "."):
            return revision, False
        paths.append(":(exclude)legacy-pilot")
    return revision, not git(ROOT, *status, *paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--require-clean", action="store_true", help="reject uncommitted source changes")
    commands = parser.add_subparsers(dest="suite", required=True)
    commands.add_parser("pilot").add_argument("binaries", type=Path)
    commands.add_parser("intelligence", help="replay fictional ratings, selection and discovery")
    lab = commands.add_parser("boot")
    lab.add_argument("evidence", type=Path)
    lab.add_argument("arch", choices=["x86_64", "aarch64"])
    lab.add_argument("iso", type=Path)
    args = parser.parse_args()
    revision, clean = checkout(args.suite)
    require(clean or not args.require_clean, "evidence requires a clean checkout")
    catalog = json.loads((ROOT / "spec/tests/acceptance.json").read_text(encoding="utf-8"))
    cases = case_links(catalog, SUITES[args.suite])
    if args.suite == "pilot":
        facts = pilot(args.binaries.resolve())
    elif args.suite == "boot":
        facts = boot(args.evidence, args.arch, args.iso, revision)
    else:
        facts = intelligence()
    current, still_clean = checkout(args.suite)
    require(current == revision, "source revision changed during the checks")
    require(still_clean or not args.require_clean, "checkout changed during the checks")
    print(json.dumps({"format": "paos-partial-evidence-1", "suite": args.suite, "revision": revision,
                      "checkout_clean": clean and still_clean,
                      "platform": platform.system(), "machine": platform.machine(), "cases": cases,
                      "observations": facts, "review": "pending", "system_cts_pass": False},
                     sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
