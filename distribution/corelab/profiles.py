"""Compare recorded assistant behavior with scoped Core and Micro contracts.
对照验证助手实验记录、Core 行为及 Micro 串口约定。
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ..assistant import evidence
from ..indicator.test_firmware import HARNESS, HERE
from .check import Session


def _require(condition):
    if not condition:
        raise RuntimeError("profile behavior mismatch")


def _compile(folder):
    binary = folder / "indicator"
    subprocess.run(["/usr/bin/clang", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-DOMIT_DIAGNOSTICS", "-I", HERE, "-x", "c", "-", "-o", binary],
                   cwd=folder, input=HARNESS.encode("ascii"), capture_output=True, check=True,
                   env={"PATH": os.defpath, "LC_ALL": "C"}, timeout=60)
    return binary


def _micro(binary, status):
    """Drive the same C state machine as UART0. / 运行 UART0 使用的 C 状态机。"""
    _require(status in ("NORMAL", "LOW"))
    opposite = "LOW" if status == "NORMAL" else "NORMAL"
    # Trimmed diagnostics, wrong task, approved task, duplicate and attempted overwrite.
    # 已裁剪的诊断命令、错误任务、获准任务、重复请求和覆盖尝试。
    commands = f"VERSION\nSHOW 2 {status}\nSHOW 1 {status}\nSHOW 1 {status}\nSHOW 1 {opposite}\nSTOP\n"
    proc = subprocess.run([binary], input=commands.encode("ascii"), cwd=binary.parent, env={},
                          capture_output=True, check=True, timeout=10)
    ack = f"ACK 1 {status}"
    replies = f"READY MICRO\nDENIED\nDENIED\n{ack}\nDENIED\nDENIED\nBYE MICRO\n"
    _require(proc.stdout == replies.encode("ascii") and proc.stderr == status.encode("ascii"))
    return ack


def _replay(cli, db, row, binary):
    """A new isolated task uses observations only. Never contact the guests.
    仅使用已核验的观测值创建隔离任务，不连接来宾。
    """
    owner = "lab." + row["enrollment"]
    bindings = [("local", "desktop"), ("server", "server"), ("edge", "edge"),
                ("classify", "server"), ("display", "edge")]
    steps = [dict(service=name, grant="permit." + name) for name, _ in bindings]
    status = row["status"]
    results = [f"{name} {row[name]} KiB" for name in ("desktop", "server", "edge")]
    results.extend([f"RESULT 1 {status}", f"ACK 1 {status}"])
    expected = [dict(index=i, service=step["service"], result=results[i])
                for i, step in enumerate(steps)]
    with Session(cli, db, owner=owner) as api:
        api.call("enroll", id="operator", kind="user")
        for device in ("desktop", "server", "edge"):
            api.call("enroll", id=device, kind="device")
        for step, (name, device) in zip(steps, bindings):
            api.call("register", id=name, device=device, capability="memory." + name)
            api.call("start_service", id=name)
            api.call("grant", id=step["grant"], actor="operator", service=name, task="comparison")
        task = dict(id="comparison", actor="operator", priority=1)
        # An Edge grant must not authorize the Server. / 边缘端授权不能用于服务端。
        swapped = [dict(step) for step in steps]
        swapped[1]["grant"], swapped[2]["grant"] = swapped[2]["grant"], swapped[1]["grant"]
        _require(api.reject("submit", steps=swapped, **task) == "denied")
        api.call("submit", steps=steps, **task)
        for i, step in enumerate(steps):
            claim = api.call("claim", id="comparison")
            _require(claim == dict(index=i, service=step["service"]) and type(claim["index"]) is int)
            _require(api.call("check", id="comparison", index=i) == {})
            result = _micro(binary, status) if step["service"] == "display" else results[i]
            api.call("finish", id="comparison", index=i, result=result)
    with Session(cli, db, mode="system-read", owner=owner) as reader:
        receipt = reader.call("inspect", id="comparison", receipts=True)
        _require(receipt == dict(state="DONE", next=len(steps), result=results[-1], steps=expected))
        _require(reader.reject("check", id="comparison", index=len(steps) - 1) == "denied")
    return dict(cut=row["cut"], winner=row["winner"], steps=len(steps), ack=results[-1])


def check(cli, normal, cut):
    runs = [evidence.check(normal, cut=False), evidence.check(cut, cut=True)]
    _require(runs[0]["enrollment"] != runs[1]["enrollment"])
    with TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        binary = _compile(folder)
        reports = [_replay(cli, folder / f"{i}.db", row, binary) for i, row in enumerate(runs)]
    return dict(scope="offline-profile-comparison", conformance="unverified",
                full=["desktop", "server"], edge="edge", micro="native-session", runs=reports)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("cli", type=Path)
    parser.add_argument("normal", type=Path)
    parser.add_argument("cut", type=Path)
    args = parser.parse_args()
    try:
        report = check(args.cli, args.normal, args.cut)
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        parser.exit(1, "Profile comparison failed / 运行规格行为比对失败\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
