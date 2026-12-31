"""Offline Full volume stress check using a reviewed preview bundle.
仅使用已核验的预览包，在新的私有会话内对 Full 卷进行离线压力测试。
"""
import argparse
import json
from pathlib import Path
import sys
import time


DOC = "org.example.inspector"
MONITOR = "org.example.monitor"
FIRST = "files=1 bytes=4 paragraphs=1 duplicates=0 todo=0"
SECOND = "files=1 bytes=9 paragraphs=2 duplicates=0 todo=1"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def ok(vm, *args):
    reply = vm.call(*args)
    require(reply["ok"], f"{args[0]} failed")
    return reply["data"]


def denied(vm, *args):
    require(vm.call(*args) == {"ok": False, "error": "denied"}, f"{args[0]} must be denied")


def finish(vm, number, name):
    # Poll only task status. Never retry an operation after an uncertain reply.
    # 只轮询状态，结果不明时不重新提交任务。
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        row = ok(vm, "task", str(number))
        require(row["id"] == name and row["n"] == number and "output" not in row, "wrong task")
        if row["status"] == "done":
            return
        require(row["status"] == "running", "job failed")
        time.sleep(0.1)
    raise TimeoutError("task did not finish")


def rgb_table(path):
    # 24-bit RGB index to 8-bit luma. The preview stores the asset and checks
    # its digest. No access to asset contents from Wasm is implied.
    # RGB24 到亮度的逐项查找表。这里只验收传输、存储与摘要，Wasm 不读取该资源。
    blue = [114 * b for b in range(256)]
    with path.open("xb") as output:
        for red in range(256):
            for green in range(256):
                base = 299 * red + 587 * green + 500
                output.write(bytes((base + b) // 1000 for b in blue))
    require(path.stat().st_size == 1 << 24, "missing lookup entries")


def fixture(sdk, session, source, tag, version, *, corrupt=False, large=False):
    # Reuse the monitor under multiple fixture IDs to test registry capacity.
    # 压力测试复用同一监控程序，仅为核验标识与工具注册容量。
    folder = session / tag
    folder.mkdir()
    name = MONITOR if version > 1 else "org.fixture." + tag
    tool = "resource.monitor" if version > 1 else "fixture." + tag
    manifest = dict(id=name, version=version, cap="resources.read", tool=tool)
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    module = folder / "app.wasm"
    body = source.read_bytes().split(b"\n", 2)[2]
    module.write_bytes(body[:sdk.inspect(source)["wasm"]])
    if corrupt:
        # Preserve a correct manifest, pin and Wasm magic but truncate a section.
        # 保持清单、摘要和模块头正确，构造不完整的段。
        module.write_bytes(sdk.WASM + b"\x01\x04\x00")
    if large:
        rgb_table(folder / "asset.bin")
    destination = session / (tag + ".paos")
    info = sdk.package(folder, module, destination, sdk.DEFAULT_QUOTA)
    return destination, info


def stress(bundle, session):
    sys.path.insert(0, str(bundle / "sdk"))
    from live import Console
    import paos

    session.mkdir(mode=0o700)
    monitor = bundle / "examples" / "monitor.paos"
    inspector = bundle / "examples" / "inspector.paos"
    candidate = fixture(paos, session, monitor, "candidate", 2)
    corrupt = fixture(paos, session, monitor, "corrupt", 3, corrupt=True)
    extras = [fixture(paos, session, monitor, tag, 1, large=tag == "g") for tag in "abcdefg"]
    pins = {}
    with Console(bundle, session) as vm:
        require(ok(vm, "list") == [], "expected a fresh volume")
        for path in (inspector, monitor):
            info = paos.inspect(path)
            pins[info["id"]] = info["sha256"]
            ok(vm, "install", str(path), info["sha256"])
        ok(vm, "update", str(candidate[0]), candidate[1]["sha256"])
        denied(vm, "update", str(corrupt[0]), corrupt[1]["sha256"])
        versions = {r["id"]: r["pin"] for r in ok(vm, "list")}
        require(versions == {DOC: pins[DOC], MONITOR: candidate[1]["sha256"]}, "bad update published")
        require(ok(vm, "rollback", MONITOR)["pin"] == pins[MONITOR], "wrong rollback")

        doc = session / "note.txt"

        def edit(body):
            doc.write_bytes(body)
            return ok(vm, "put", "docs", "note.txt", str(doc))

        require(edit(b"note") == [], "unexpected watch")
        denied(vm, "grant", DOC, "owner", "missing", "600")
        denied(vm, "start", DOC)
        ok(vm, "grant", DOC, "owner", "docs", "600")
        ok(vm, "grant", MONITOR, "owner", "-", "600")
        first = ok(vm, "start", DOC)
        second = ok(vm, "start", MONITOR)
        require(type(first) is int and type(second) is int and first < second, "wrong job IDs")
        finish(vm, first, DOC)
        finish(vm, second, MONITOR)
        require(ok(vm, "logs", DOC) == [FIRST], "missing initial report")
        require(len(ok(vm, "logs", MONITOR)) == 1, "missing resource report")
        ok(vm, "watch", DOC)
        changed = b"TODO\n\nnew"
        events = edit(changed)
        require(len(events) == 1 and type(events[0]) is int and events[0] > second, "missing event")
        finish(vm, events[0], DOC)
        require(edit(changed) == [], "duplicate event")
        ok(vm, "revoke", DOC, "owner")
        require(edit(b"changed again") == [], "event after revoke")
        denied(vm, "run", DOC)
        require(ok(vm, "logs", DOC) == [FIRST, SECOND], "incorrect watch reports")

        for path, info in extras:
            installed = ok(vm, "install", str(path), info["sha256"])
            require(installed["asset"] == info["asset"] and installed["tool"] == info["tool"],
                    "fixture manifest mismatch")
            pins[info["id"]] = info["sha256"]
        rows = ok(vm, "list")
        require(len(rows) == len({r["tool"] for r in rows}) == 9 and
                {r["id"]: r["pin"] for r in rows} == pins, "wrong registry after imports")
    large = extras[-1][1]
    return dict(schema="paos.dp420.stress.v1", registrations=len(rows),
                installed_bytes=large["size"], asset_bytes=large["asset"], pin=large["sha256"],
                tasks=[first, second], watch=events[0], corrupt_update_rejected=True,
                rollback_pin=pins[MONITOR])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("new_session", type=Path)
    args = parser.parse_args()
    print(json.dumps(stress(args.bundle.resolve(strict=True), args.new_session.absolute()), sort_keys=True))
