"""Switch packaged assistants and recover their state with the native PAOS client."""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

from verify_linux_quickstart import require, run, running_daemon


def verify(bin_dir, ordered_adapters, directory):
    cli, locald = bin_dir / "paos", bin_dir / "paos-locald"
    db, socket = directory / "pilot.db", directory / "paos.sock"
    directory.mkdir(mode=0o700)
    installed = [
        (runtime, Path(shutil.copyfile(source, directory / source.name)))
        for runtime, source in ordered_adapters
    ]
    run(cli, db, "init")
    run(locald, "prepare", db, "run:assistant")
    run(cli, db, "grant", "grant:assistant", "300", "1")

    arguments = (
        "--bin-dir", bin_dir, "--socket", socket,
        "--run", "run:assistant", "--invocation", "inv:assistant", "--key", "key:assistant",
    )
    runtime, adapter = installed[0]
    ask = (*runtime, adapter, *arguments)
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
    for runtime, adapter in installed[1:]:
        with running_daemon(locald, db, socket):
            reply = run(*runtime, adapter, *arguments, "--grant", "grant:assistant", "读取温度")
            require(reply == {**first, "replayed": True}, "replacement adapter lost the original receipt")
        adapter.unlink()

    with running_daemon(locald, db, socket):
        require(run(*native) == {**first, "replayed": True}, "native client could not recover receipt")

    run(cli, db, "revoke", "grant:assistant")
    with running_daemon(locald, db, socket):
        require(run(*native, expected=1)["code"] == "REVOKED", "revocation did not block native retry")
        status = run(cli, db, "status")
        require(status["consumed_calls"] == 1, "expected one quota charge")
        require(status["completed_invocations"] == 1, "expected one completion")
        events = run(cli, db, "audit", "0", "20")["events"]
        expected_actions = ["grant.issue", "invocation.deny", "invocation.authorize", "invocation.complete"]
        expected_actions.extend(["invocation.replay"] * (1 + len(installed)))
        expected_actions.extend(["grant.revoke", "invocation.deny"])
        require([event["action"] for event in events] == expected_actions, "unexpected audit history")
        require(events[-1]["outcome"] == "REVOKED", "the audit did not preserve the denial")


if __name__ == "__main__":
    require(sys.platform == "linux" and os.geteuid() != 0, "run as an ordinary Linux account")
    require(len(sys.argv) in (3, 4), "usage: verify_offline_assistant.py BIN_DIR PYTHON_ADAPTER [TYPESCRIPT_ADAPTER]")
    bin_dir = Path(sys.argv[1]).resolve()
    python_adapter = ((sys.executable, "-I"), Path(sys.argv[2]).resolve())
    with tempfile.TemporaryDirectory(prefix="paos-assistant-", dir="/tmp") as directory:
        root = Path(directory).resolve()
        if len(sys.argv) == 3:
            verify(bin_dir, [python_adapter], root / "python")
            print("PASS offline assistant: Python, native recovery, quota and revocation")
        else:
            node = shutil.which("node")
            require(node is not None, "Node.js 24.12 or newer is required for the TypeScript adapter")
            typescript_adapter = ((node,), Path(sys.argv[3]).resolve())
            verify(bin_dir, [python_adapter, typescript_adapter], root / "python-first")
            verify(bin_dir, [typescript_adapter, python_adapter], root / "typescript-first")
            print("PASS offline assistant: Python and TypeScript switch both ways, native recovery, quota and revocation")
