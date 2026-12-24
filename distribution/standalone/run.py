"""OVMF cold boots with and without USB input. / 有、无 USB 输入的独立冷启动。"""
import argparse
from contextlib import ExitStack
import json
import mmap
import os
from pathlib import Path
import re
import socket
import subprocess
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, local, reap, remaining, require
from distribution.pc import boot_test as boot, disk
from distribution.triad.run import snapshot


INIT = b"PAOS INIT standalone"
READY = re.compile(rb"STANDALONE READY ([1-9][0-9]{0,3}) (0|[1-9][0-9]{0,3}) 1 ([01])")
STEPS = (("2", "page"), ("ret", "done"), ("1", "page"), ("ret", "done"))
WORKSPACE = tuple((key, "documents") for key in ("f8", "n", *"demo", "f6", "q", "f6")) + (
    ("f9", "apps"), ("esc", "home"), ("esc", "closed"))
# F9 reports the empty RAM journal before the desk event. / F9 先报告空白内存日志。
WORKSPACE_LINES = ((b"STANDALONE DESK documents",) * 9 + (
    b'PAOS_METER {"denied": false, "generation": 0, "result": null, "status": "absent"}',
    b"STANDALONE DESK apps", b"STANDALONE DESK home", b"STANDALONE DESK closed"))
USB = re.compile(rb'BdsDxe: starting Boot[0-9A-Fa-f]{4} "[ -!#-~]{1,256}" from '
                 rb'PciRoot\([0-9a-fA-Fx]{1,12}\)(?:/Pci\([0-9a-fA-Fx,]{1,25}\)){1,8}'
                 rb'/USB\([0-9a-fA-Fx,]{1,25}\)\r?\n')


def check_mode(data, *, unified=False):
    marker = (b"set paos_mode=PAOS_UNIFIED\n" if unified
              else b"set paos_mode=PAOS_STANDALONE\n")
    other = b"PAOS_STANDALONE" if unified else b"PAOS_UNIFIED"
    first = data.find(marker)
    second = data.find(marker, first + 1)
    require(data.find(other) < 0 and data.find(b"PAOS_UNIFIED_EDGE") < 0
            and first >= 0 and second >= 0 and data.find(marker, second + 1) < 0
            and data.find(b"PAOS_LAB") < 0 and data.find(b"PAOS_BENCH_CANDIDATE") < 0,
            "wrong standalone image mode")


def command(fd, work, keyboard):
    args = boot.command(None, None, work)
    if not keyboard:
        index = args.index("usb-kbd,bus=xhci.0,id=keyboard")
        require(args[index - 1] == "-device", "unexpected keyboard option")
        del args[index - 1:index + 1]
    return args + ["-no-user-config", "-no-shutdown",
                   "-drive", f"if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/{fd}",
                   "-device", "usb-storage,bus=xhci.0,id=live,drive=usb,removable=on,bootindex=1"]


def trace(serial, keyboard, *, workspace=False):
    """Only release a bounded, validated guest transcript. / 仅导出有界且通过检查的来宾日志。"""
    require(not re.search(rb"panic|traceback|oops:|fatal error", serial, re.I),
            "guest boot failure")
    pos = serial.find(INIT)
    prefix = serial if pos < 0 else serial[:pos]
    require(b"PAOS" not in prefix and b"STANDALONE" not in prefix, "unexpected boot message")
    if pos < 0:
        return []
    handoff = USB.search(prefix)
    require(prefix.count(b"starting Boot") == 1 and handoff and handoff.end() == pos
            and (handoff.start() == 0 or prefix[handoff.start() - 1] == 10),
            "missing or ambiguous UEFI USB handoff")
    lines = serial[pos:].replace(b"\r\n", b"\n").split(b"\n")
    desk = WORKSPACE_LINES if workspace and keyboard else ()
    require(lines.pop() == b"" and lines[0] == INIT and len(lines) <= (8 + len(desk) if keyboard else 2),
            "unexpected transcript length")
    if len(lines) >= 2:
        match = READY.fullmatch(lines[1])
        require(match, "invalid READY")
        total, available, observed = map(int, match.groups())
        require(available <= total <= boot.MEMORY and observed == int(keyboard), "bad READY fields")
        expected = (b"STANDALONE PAGE 2", None, b"STANDALONE PAGE 1", None,
                    b"STANDALONE STOP", b"PAOS EXIT standalone 0")
        for line, wanted in zip(lines[2:], desk):
            require(line == wanted, "unexpected workspace step")
        for i, line in enumerate(lines[2 + len(desk):]):
            if expected[i] is not None:
                require(line == expected[i], "unexpected desktop step")
            else:
                match = re.fullmatch(rb"STANDALONE DONE ([12]) (0|[1-9][0-9]{0,3})", line)
                require(match and int(match[1]) == (i + 1) // 2 and int(match[2]) <= total,
                        "unexpected sample")
    return lines


def expect(vm, deadline, keyboard, previous, count, *, workspace=False):
    while True:
        remaining(deadline)
        require(vm.process.poll() is None, "emulator stopped")
        raw = vm.raw_serial()
        if raw.endswith(b"\n"):
            lines = trace(raw, keyboard, workspace=workspace)
            require(lines[:len(previous)] == previous and len(lines) <= count, "guest history changed")
            if len(lines) == count:
                return lines
        time.sleep(.1)


def check_power(vm, deadline):
    while True:
        state = vm.qmp("query-status")
        if state.get("status") == "shutdown" and state.get("running") is False:
            events = [e["data"] for e in vm.events if e["event"] == "SHUTDOWN"]
            require(len(events) == 1 and events[0].get("guest") is True
                    and events[0].get("reason") == "guest-shutdown", "missing guest poweroff")
            return
        time.sleep(min(.1, remaining(deadline)))


def check_usb(vm):
    drives = [d["inserted"] for d in vm.qmp("query-block") if d.get("device") == "usb"]
    require(len(drives) == 1 and drives[0].get("ro") is True, "USB is not read-only")
    stats = [s["stats"] for s in vm.qmp("query-blockstats") if s.get("device") == "usb"]
    require(len(stats) == 1 and stats[0]["rd_bytes"] > 0 and stats[0]["wr_bytes"] == 0,
            "unexpected virtual media I/O")
    return stats[0]


def check_workspace(frame, step):
    """Check fixed RAM views independently of the guest key handler.
    按固定预期核对内存桌面画面，不复用来宾按键处理。
    """
    from distribution.unified.workspace import render

    app = WORKSPACE[step - 1][1]
    snapshot = dict(app=app, home_ram=True, events=True)
    if app == "documents":
        snapshot.update(home=True, resident=True, asynchronous=True, task_count=0)
        mode = "list" if step in (1, 9) else "new" if step < 7 else "edit"
        snapshot["documents"] = dict(
            mode=mode, names=["demo"] if step >= 7 else [], index=0,
            name="demo"[:step-2] if mode == "new" else "",
            text="q" if step == 8 else "", cursor=int(step == 8),
            status={8: "dirty", 9: "saved"}.get(step, "ready"))
    elif app == "apps":
        snapshot["apps"] = dict(index=0, states=["enabled"] * 5, confirm=False)
        snapshot["meter"] = dict(status="absent", generation=0, denied=False, result=None)
    width, height = frame.size
    require(width >= 800 and height >= 600, "workspace resolution")
    side = 1200 if width >= 1200 and height >= 900 else 800
    left, top = (width - side) // 2, (height - side * 3 // 4) // 2
    actual = frame.crop((left, top, left + side, top + side * 3 // 4)).tobytes()
    expected = render(side, snapshot, {"ram_only": True}, [])
    require(all(actual[i::3] == expected[2-i::4] for i in range(3)),
            f"unexpected RAM workspace frame at step {step}")


def exercise(fd, evidence, keyboard, *, workspace=False):
    evidence.mkdir(mode=0o700)
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory())).resolve()
        (work / "vars.fd").write_bytes(boot.VARS.read_bytes())
        vm = boot.VM(None, evidence)
        vm.tmp = work
        vm.process = subprocess.Popen(
            command(fd, work, keyboard), cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
            pass_fds=(fd,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stack.callback(reap, vm.process)
        deadline = time.monotonic() + 240
        lines = expect(vm, deadline, keyboard, [], 2, workspace=workspace)
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        before = vm.shot("000-ready")
        desk = WORKSPACE if workspace and keyboard else ()
        sent = 0
        if keyboard:
            for i, (key, label) in enumerate(desk + STEPS, start=1):
                vm.qmp("send-key", keys=[{"type": "qcode", "data": key}], **{"hold-time": 70})
                sent += 1
                count = len(lines) + (2 if key == "f9" else 1)
                lines = expect(vm, deadline, True, lines, count, workspace=workspace)
                after = vm.shot(f"{i:03d}-{label}")
                if i <= len(desk) and label != "closed":
                    check_workspace(after, i)
                else:
                    boot.changed(before, after)
                before = after
            vm.key("q")
            sent += 1
            lines = expect(vm, deadline, True, lines, len(lines) + 2, workspace=workspace)
            check_power(vm, deadline)
        else:
            # Host ends the idle VM. No synthetic key or shutdown claim.
            # 由宿主终止等待中的仿真机，不注入按键，不认定来宾已关机。
            time.sleep(2)
            require(vm.qmp("query-status").get("running") is True, "read-only guest stopped")
        stats = check_usb(vm)
        vm.qmp("quit")
        require(vm.process.wait(timeout=20) == 0, "abnormal emulator exit")
        require(trace(vm.raw_serial(), keyboard, workspace=workspace) == lines, "unexpected final transcript")
        (evidence / "guest.log").write_bytes(b"\n".join(lines) + b"\n")
        result = dict(keyboard=keyboard, guest_poweroff=keyboard, samples=2 if keyboard else 0,
                      usb_read_bytes=stats["rd_bytes"], usb_write_bytes=stats["wr_bytes"])
        if workspace:
            result.update(keys_sent=sent, desk_events=sum(line.startswith(b"STANDALONE DESK ") for line in lines))
        return result


def verify(image, pin, evidence, *, unified=False, workspace=False):
    require(not workspace or unified is True, "workspace requires --unified")
    require(os.geteuid() != 0, "use an ordinary account")
    local(evidence, directory=True)
    require(not any(evidence.iterdir()), "expected empty results directory")
    require(re.fullmatch("[0-9a-f]{64}", pin), "invalid image pin")
    with ExitStack() as stack:
        fd = snapshot(stack, image, 192 * boot.LIMIT, pin)
        with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as data:
            check_mode(data, unified=unified)
        with os.fdopen(os.dup(fd), "rb") as stream:
            disk.verify_gpt(stream)
        os.lseek(fd, 0, os.SEEK_SET)
        boots = [exercise(fd, evidence / name, flag, workspace=workspace) for name, flag in
                 (("desktop", True), ("readonly", False))]
        result = dict(schema="paos.standalone.v1", environment="qemu", boots=boots,
                      sha256=pin, physical_evidence="not_run", activation_allowed=False)
        if unified:
            result["image_mode"] = "unified_full_ram"
        report = json.dumps(result, sort_keys=True)
        with (evidence / "report.json").open("x", encoding="ascii") as output:
            output.write(report + "\n")
        return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    ap.add_argument("evidence", type=Path)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--unified", action="store_true", help="test the Unified Full RAM boot path")
    ap.add_argument("--workspace", action="store_true", help="probe Unified Full RAM documents and apps")
    args = ap.parse_args()
    try:
        print(verify(args.image.absolute(), args.sha256, args.evidence.absolute(),
                     unified=args.unified, workspace=args.workspace))
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, Failure) else "standalone test failed") from None


if __name__ == "__main__":
    main()
