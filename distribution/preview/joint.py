"""Full offline two-boot capability check / Full 离线双启动能力验证。
Run with a reviewed SDK bundle, a new session and reviewed synthetic probes.
仅使用已审阅的 SDK 包、新会话和已审阅的合成探针。
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accept import denied, digest, grant, ok, require


KINDS = ("devices", "events", "files", "network", "process")


def validate(kind, report):
    if kind == "events":
        require(report == "events.txt 8 2", "expected two changed writes only")
    elif kind == "files":
        require(report == "network.json 6 1", "wrong file selection")
    else:
        name, space, body = report.partition(" ")
        require(space and name == kind + ".json", "wrong view")
        view = json.loads(body)
        if kind == "network":
            require(view == {"interfaces": 1, "non_loopback": 0}, "expected only loopback")
        else:
            field = "processes" if kind == "process" else "block_devices"
            require(set(view) == {field} and type(view[field]) is int and view[field] > 0,
                    "unexpected count")


def exercise(bundle, session, probes):
    sys.path.insert(0, str(bundle / "sdk"))
    from live import Console

    session.mkdir(mode=0o700)
    catalog = []
    reports = {}
    with Console(bundle, session) as vm:
        require(ok(vm, "tools") == [], "expected empty catalog")
        for kind in KINDS:
            path = probes / (kind + ".paos")
            pin = digest(path)
            ok(vm, "install", str(path), pin)
            catalog.append(dict(id="org.example." + kind, tool="probe." + kind,
                                cap=kind + ".read", pin=pin))
        require(ok(vm, "tools") == catalog, "wrong tool metadata")
        denied(vm, "call", "probe.missing")
        for name, text in (("other.txt", "not selected"), ("network.json", "示例")):
            path = session / name
            path.write_bytes(text.encode())
            for _ in range(2):
                ok(vm, "put", "review", name, str(path))

        for row in catalog:
            kind = row["cap"].split(".")[0]
            app, tool = row["id"], row["tool"]
            scope = "review/network.json" if kind == "files" else "-"
            denied(vm, "run", app)
            grant(vm, app, scope)
            denied(vm, "call", tool)
            grant(vm, app, scope, "ai")
            report = ok(vm, "call", tool)
            validate(kind, report)
            reports[app] = report
            ok(vm, "revoke", app, "owner")
            denied(vm, "call", tool)
            grant(vm, app, scope)
            grant(vm, app, scope, "ai")

    with Console(bundle, session) as vm:
        require(ok(vm, "tools") == catalog, "catalog changed on reboot")
        for row in catalog:
            app = row["id"]
            denied(vm, "run", app)
            denied(vm, "call", row["tool"])
            require(ok(vm, "logs", app) == [reports[app]], "unexpected history")
        grant(vm, "org.example.files", "review/network.json")
        validate("files", ok(vm, "run", "org.example.files"))
        grant(vm, "org.example.events", "-")
        require(ok(vm, "run", "org.example.events") == "events.txt 0 0", "stale event stream")
    return dict(schema="paos.dp430.joint.v1", boots=2, tools=catalog, reports=reports,
                boot_sha256=digest(bundle / "boot.img"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("new_session", type=Path)
    parser.add_argument("probes", type=Path)
    args = parser.parse_args()
    print(json.dumps(exercise(args.bundle.resolve(strict=True), args.new_session.absolute(),
                              args.probes.resolve(strict=True)), sort_keys=True))
