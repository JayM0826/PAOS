"""Exercise the distributed Python adapter and native PAOS client on one database."""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

from verify_linux_quickstart import require, run, running_daemon


def verify(bin_dir, packaged_adapter, directory):
    cli, locald = bin_dir / "paos", bin_dir / "paos-locald"
    db, socket = directory / "pilot.db", directory / "paos.sock"
    adapter = Path(shutil.copyfile(packaged_adapter, directory / "paos_assistant.py"))
    run(cli, db, "init")
    run(locald, "prepare", db, "run:assistant")
    run(cli, db, "grant", "grant:assistant", "300", "1")

    ask = (
        sys.executable, "-I", adapter, "--bin-dir", bin_dir, "--socket", socket,
        "--run", "run:assistant", "--invocation", "inv:assistant", "--key", "key:assistant",
    )
    native = (locald, "call", socket, "grant:assistant", "run:assistant", "inv:assistant", "key:assistant")
    with running_daemon(locald, db, socket):
        before = run(cli, db, "audit", "0", "20")
        unsupported = subprocess.run(
            (*ask, "--grant", "grant:assistant", "revoke all grants"),
            capture_output=True, text=True, timeout=10, check=False,
        )
        require(unsupported.returncode == 2, "unsupported prompt was not rejected")
        require(run(cli, db, "audit", "0", "20") == before, "unsupported prompt reached Core")
        denied = run(*ask, "--grant", "grant:missing", "查询温度", expected=1)
        require(denied["code"] == "PERMISSION_DENIED", "Core accepted a missing grant")
        first = run(*ask, "--grant", "grant:assistant", "查询温度")
        require(
            first["result"] == {"temperature": 25.3, "unit": "celsius", "simulated": True},
            "unexpected simulated result",
        )
        require(first["replayed"] is False, "first invocation unexpectedly replayed")
        require(first["invocation_id"] == "inv:assistant", "unexpected invocation ID")
        require(first["run_id"] == "run:assistant", "unexpected run ID")
        require(
            run(*ask, "--grant", "grant:assistant", "What is the temperature?")
            == {**first, "replayed": True},
            "English request differed from the stored Chinese request",
        )

    adapter.unlink()
    with running_daemon(locald, db, socket):
        require(run(*native) == {**first, "replayed": True}, "native client could not recover receipt")
        run(cli, db, "revoke", "grant:assistant")
        require(run(*native, expected=1)["code"] == "REVOKED", "revocation did not block native retry")
        status = run(cli, db, "status")
        require(status["consumed_calls"] == 1, "expected one quota charge")
        require(status["completed_invocations"] == 1, "expected one completion")
        events = run(cli, db, "audit", "0", "20")["events"]
        require(
            [event["action"] for event in events]
            == ["grant.issue", "invocation.deny", "invocation.authorize", "invocation.complete",
                "invocation.replay", "invocation.replay", "grant.revoke", "invocation.deny"],
            "unexpected audit history across adapter removal",
        )
        require(events[-1]["outcome"] == "REVOKED", "the audit did not preserve the denial")


if __name__ == "__main__":
    require(sys.platform == "linux" and os.geteuid() != 0, "run as an ordinary Linux account")
    with tempfile.TemporaryDirectory(prefix="paos-assistant-", dir="/tmp") as directory:
        verify(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(directory).resolve())
    print("PASS offline assistant: bilingual prompts, native recovery after removal, quota and revocation")
