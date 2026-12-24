"""Offline Full RAM-only Home keyboard and Chinese composition probe.
离线验收无持久盘的 Full 主界面、键盘组句与中文任务。
"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import reap, require
from distribution.unified import recovery_guest
from . import core_vm, meter_vm, panel, persistent, run as usb, shared_vm


_FILES = b"STANDALONE DESK documents"


def command(fd, work):
    args = usb.command(fd, work, True)
    drives = [args[i+1] for i, arg in enumerate(args) if arg == "-drive"]
    require(args[args.index("-nic")+1] == "none" and len(drives) == 3
            and all(arg.startswith("if=pflash,") for arg in drives[:2])
            and drives[2] == f"if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/{fd}"
            and not set(args) & {"-smbios", "-fw_cfg", "-netdev", "-kernel", "-append", "-blockdev"},
            "unexpected RAM boot configuration")
    args[args.index("-serial")+1] = "stdio"
    return args


def _frame(frame, state, app, **fields):
    width, height = frame.size
    require(width >= 800 and height >= 600, "workspace resolution")
    side = 1200 if width >= 1200 and height >= 900 else 800
    left, top = (width-side)//2, (height-side*3//4)//2
    actual = frame.crop((left, top, left+side, top+side*3//4)).tobytes()
    desk = dict(app=app, offset=0, events=True, home_ram=True,
                notes=dict(slot=1, text="", cursor=0, counts=[0, 0, 0]), **fields)
    expected = panel.pixels(state, side, desk=desk)
    require(all(actual[i::3] == expected[2-i::4] for i in range(3)), "RAM Home frame mismatch")


def _exercise(vm, deadline, log, lines):
    log.write(b"\n".join(lines) + b"\n")
    total, available, _ = map(int, usb.READY.fullmatch(lines[1]).groups())
    state = dict(page=1, total=total, available=available, cpus=1, tasks=0,
                 core=True, keyboard=True, status="ready")
    keys = []

    def send(key, *expected):
        vm.qmp("send-key", keys=[dict(type="qcode", data=key)], **{"hold-time": 70})
        keys.append(key)
        time.sleep(.15)
        reply = meter_vm._read(vm, deadline, len(expected))
        require(reply == list(expected), f"unexpected RAM receipt at key {len(keys)}")
        log.write(b"\n".join(reply) + b"\n")

    def receipt(prefix, data):
        return prefix + json.dumps(data, sort_keys=True).encode("ascii")

    meter = dict(status="absent", generation=0, denied=False, result=None)
    send("f9", receipt(b"PAOS_METER ", meter), b"STANDALONE DESK apps")
    _frame(vm.shot("001-meter"), state, "apps", meter=meter,
           apps=dict(index=0, states=["enabled"] * 5, confirm=False))
    for key in ("f8", "n", *"demo", "f6", *"cha", "spc", *"wenjian", "tab"):
        send(key, _FILES)
    doc = dict(mode="edit", names=["demo"], name="", text="查文件", cursor=3, index=0, status="dirty")
    _frame(vm.shot("002-composed"), state, "documents", documents=doc, home=True,
           resident=True, asynchronous=True, task_count=0)
    send("f6", _FILES)
    for key, status, number in (("a", "absent", 0), ("g", "approved", 1), ("r", "done", 1)):
        history = dict(id=number, count=number, folder="root", name="demo")
        ai = dict(status=status, denied=False, input_tokens=0, output_tokens=0,
                  result=1 if status == "done" else None)
        send(key, receipt(b"PAOS_HISTORY ", dict(id=number, count=number)), receipt(b"PAOS_AI ", ai), _FILES)
    _frame(vm.shot("003-done"), state, "documents", home=True, resident=True,
           documents=dict(doc, mode="list", text="", cursor=0, status="saved"),
           action="files", ai=ai, history=history)
    send("f7", _FILES)
    send("esc", b"STANDALONE DESK home")
    send("esc", b"STANDALONE DESK closed")
    send("q", b"STANDALONE STOP", b"PAOS EXIT standalone 0")
    usb.check_power(vm, deadline)
    stats = usb.check_usb(vm)
    vm.qmp("quit")
    require(vm.process.wait(timeout=20) == 0, "unclean RAM shutdown")
    core_vm._closed(vm.process.stdout)
    return dict(keys=keys, frames_checked=3, composition=doc["text"], action="files",
                ai=ai, history=history, guest_poweroff=True, storage="ram",
                usb_read_bytes=stats["rd_bytes"], usb_write_bytes=stats["wr_bytes"])


def _boot(fd, evidence):
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory(dir="/tmp")))
        (work / "vars.fd").write_bytes(usb.boot.VARS.read_bytes())
        log = stack.enter_context((evidence / "guest.log").open("xb"))
        vm = usb.boot.VM(None, evidence)
        vm.tmp = work
        vm.process = subprocess.Popen(command(fd, work), cwd=work, pass_fds=(fd,),
                                      env={"PATH": os.defpath, "LC_ALL": "C"},
                                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL)
        stack.callback(vm.process.stdout.close)
        stack.callback(reap, vm.process)
        deadline = time.monotonic() + 300
        lines = meter_vm._read(vm, deadline, 2, boot=True)
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        return _exercise(vm, deadline, log, lines)


def run(image, sha, evidence):
    require(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user required")
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, evidence, recovery_guest._METER, recovery_guest._PIN)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        report = dict(schema="paos.standalone.ram_home_vm.v1", sha256=sha, environment="qemu",
                      activation_allowed=False, physical_evidence="not_run", **_boot(fd, evidence))
        persistent._write(evidence / "report.json", report)
        return report


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    args = parser.parse_args(argv)
    digest, = args.sha256
    print(json.dumps(run(args.image.absolute(), digest, args.evidence.absolute()), sort_keys=True))


if __name__ == "__main__":
    main()
