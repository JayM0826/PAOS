"""Two cold boots through a trusted standalone preview SDK and synthetic files.
用可信独立 SDK 和合成文件验证两次冷启动。Only run on reviewed packages / 仅使用经审核的包。
"""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import sys
import time


INSPECTOR = "org.example.inspector"
MONITOR = "org.example.monitor"
TOOL = "document.inspect"
SCOPE = "review"
SAMPLE = "files=2 bytes=38 paragraphs=4 duplicates=1 todo=2"
ORIGINAL = "files=1 bytes=5 paragraphs=1 duplicates=0 todo=0"
UPDATED = "files=1 bytes=5 paragraphs=1 duplicates=0 todo=1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ok(vm, *args):
    reply = vm.call(*args)
    require(reply["ok"], f"unexpected rejection of {args[0]}")
    return reply["data"]


def denied(vm, *args):
    reply = vm.call(*args)
    require(not reply["ok"] and reply["error"] == "denied", f"expected denial of {args[0]}")


def metrics(report, previous=None):
    match = re.fullmatch(
        r"cpu=([0-9]+) memory_mib=([0-9]+) storage_mib=([0-9]+) "
        r"delta_memory_mib=(na|-?[0-9]+) delta_storage_mib=(na|-?[0-9]+)", report)
    require(match is not None, "invalid resource report")
    cpu, memory, disk = map(int, match.groups()[:3])
    require(cpu > 0 and memory > 0 and disk > 0, "empty resource sample")
    expected = ("na", "na") if previous is None else (
        str(memory - previous[0]), str(disk - previous[1]))
    require(match.groups()[3:] == expected, "incorrect resource deltas")
    return memory, disk


def registry(vm, inspector_pin, monitor_pin, version):
    rows = ok(vm, "list")
    require(len(rows) == 2 and {r["id"]: (r["pin"], r["version"]) for r in rows} ==
            {INSPECTOR: (inspector_pin, version), MONITOR: (monitor_pin, 1)}, "wrong registry")


def grant(vm, app, scope, actor="owner"):
    ok(vm, "grant", app, actor, scope, "600")


def exercise(bundle, session, update):
    # The local user has reviewed this SDK and these three synthetic test packages.
    # 本地用户须已审核此 SDK 与三个合成测试包。摘要不认证发布者。
    sys.path.insert(0, str(bundle / "sdk"))
    from live import Console

    inspector = bundle / "examples" / "inspector.paos"
    monitor = bundle / "examples" / "monitor.paos"
    pins = [digest(p) for p in (inspector, monitor, update)]
    session.mkdir(mode=0o700)
    start = time.monotonic()
    with Console(bundle, session) as vm:
        require(ok(vm, "list") == [], "need a clean volume")
        for path, pin in zip((inspector, monitor), pins[:2]):
            ok(vm, "install", str(path), pin)
        registry(vm, pins[0], pins[1], 1)
        for scope, name, body in ((SCOPE, "a.txt", "TODO ship\n\nhello"),
                                  (SCOPE, "b.txt", "hello\n\n待办：检查"),
                                  ("change", "rule.txt", "FIXME")):
            path = session / name
            path.write_bytes(body.encode("utf-8"))
            ok(vm, "put", scope, name, str(path))

        denied(vm, "run", INSPECTOR)
        denied(vm, "run", MONITOR)
        grant(vm, INSPECTOR, SCOPE)
        require(ok(vm, "run", INSPECTOR) == SAMPLE, "unexpected document report")
        first_ms = round((time.monotonic() - start) * 1000)
        denied(vm, "invoke", TOOL)
        grant(vm, INSPECTOR, SCOPE, "ai")
        require(ok(vm, "invoke", TOOL) == SAMPLE, "unexpected tool report")
        ok(vm, "revoke", INSPECTOR, "owner")
        denied(vm, "run", INSPECTOR)
        denied(vm, "invoke", TOOL)
        require(ok(vm, "logs", INSPECTOR) == [SAMPLE, SAMPLE], "unexpected inspector history")
        grant(vm, MONITOR, "-")
        initial = ok(vm, "run", MONITOR)
        first = metrics(initial)
        grant(vm, INSPECTOR, SCOPE)
        # Leave both grants active to test their loss on reboot.
        # 两个授权均保持有效，复验重启后不再生效。
    with Console(bundle, session) as vm:
        registry(vm, pins[0], pins[1], 1)
        denied(vm, "run", INSPECTOR)
        denied(vm, "run", MONITOR)
        require(ok(vm, "logs", INSPECTOR) == [SAMPLE, SAMPLE], "lost inspector history")
        require(ok(vm, "logs", MONITOR) == [initial], "lost monitor history")
        grant(vm, MONITOR, "-")
        next_report = ok(vm, "run", MONITOR)
        metrics(next_report, first)
        ok(vm, "revoke", MONITOR, "owner")
        denied(vm, "run", MONITOR)
        require(ok(vm, "logs", MONITOR) == [initial, next_report], "wrong monitor history")
        grant(vm, INSPECTOR, SCOPE)
        require(ok(vm, "run", INSPECTOR) == SAMPLE, "lost document data")
        grant(vm, INSPECTOR, "change")
        require(ok(vm, "run", INSPECTOR) == ORIGINAL, "wrong original rule")
        ok(vm, "update", str(update), pins[2])
        registry(vm, pins[2], pins[1], 2)
        denied(vm, "run", INSPECTOR)
        grant(vm, INSPECTOR, "change")
        require(ok(vm, "run", INSPECTOR) == UPDATED, "rule change not applied")
        ok(vm, "rollback", INSPECTOR)
        registry(vm, pins[0], pins[1], 1)
        denied(vm, "run", INSPECTOR)
        grant(vm, INSPECTOR, "change")
        require(ok(vm, "run", INSPECTOR) == ORIGINAL, "rollback failed")
        for app in (INSPECTOR, MONITOR):
            ok(vm, "uninstall", app)
        require(ok(vm, "list") == [], "apps remain installed")
        denied(vm, "invoke", TOOL)
    return dict(schema="paos.dp420.accept.v1", boots=2, package_sha256=pins,
                boot_sha256=digest(bundle / "boot.img"), report=SAMPLE, monitor=[initial, next_report],
                todo=[0, 1, 0], first_run_ms=first_ms,
                elapsed_ms=round((time.monotonic() - start) * 1000))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("new_session", type=Path)
    parser.add_argument("inspector_v2", type=Path)
    args = parser.parse_args()
    print(json.dumps(exercise(args.bundle.resolve(strict=True), args.new_session.absolute(),
                              args.inspector_v2.resolve(strict=True)), sort_keys=True))
