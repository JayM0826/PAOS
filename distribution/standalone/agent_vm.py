"""Two isolated Full USB boots, controlled only through the serial console.
两次隔离启动 Full USB，仅通过串口控制台交互，核对持久回执。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, reap, remaining, require
from distribution.unified import agent_store, recovery_guest
from . import core_vm, meter_vm, persistent, run as usb, shared_vm


_INIT = b"PAOS INIT agent"
_READY = b"PAOS CONSOLE READY"
_DENIED = {"ok": False, "error": "denied"}


def command(fd, disk, work, *, keyboard=False):
    args = usb.command(fd, work, keyboard)
    require(args[args.index("-nic")+1] == args[args.index("-display")+1] == "none"
            and not set(args) & {"-smbios", "-fw_cfg", "-netdev", "-kernel", "-append"}
            and any("usb-kbd" in arg for arg in args) is keyboard, "unexpected console configuration")
    args[args.index("-serial")+1] = "stdio"
    return args + ["-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{disk}",
                   "-device", "virtio-blk-pci,drive=local,serial=paos-agent"]


def _line(process, deadline):
    # Read exactly one bounded line, including when quit and exit arrive together.
    # 按行限长读取，兼容退出回执和关机标记同时到达。
    line = bytearray()
    while len(line) < 16384:  # 128 task summaries / 128 条任务摘要
        require(process.poll() is None, "emulator stopped")
        if not select.select([process.stdout], [], [], min(.25, remaining(deadline)))[0]:
            continue
        char = os.read(process.stdout.fileno(), 1)
        require(char, "serial stream closed")
        if char == b"\n":
            return bytes(line).removesuffix(b"\r")
        line.extend(char)
    raise Failure("oversized serial line")


def _ready(process, deadline):
    prefix = b""
    while True:
        line = _line(process, deadline)
        if line == _INIT:
            break
        prefix += line + b"\n"
        require(len(prefix) <= 8192, "oversized firmware output")
    handoff = usb.USB.search(prefix)
    require(handoff and handoff.end() == len(prefix)
            and (not handoff.start() or prefix[handoff.start()-1] == 10)
            and prefix.count(b"starting Boot") == 1
            and not re.search(rb"panic|traceback|oops:|fatal error|PAOS", prefix, re.I),
            "missing USB handoff")
    require(_line(process, deadline) == _READY, "console not ready")


def _request(process, deadline, text, *, interact=None):
    data = text.encode("ascii")
    require(process.stdin.write(data + b"\n") == len(data)+1, "short serial command")
    process.stdin.flush()
    if interact is not None:
        interact()
    line = _line(process, deadline)
    if line == data:
        line = _line(process, deadline)
    try:
        reply = json.loads(line.decode("ascii"))
        # Require exactly one compact CLI object, without duplicate keys or ignored output.
        # 仅接受一条紧凑的 CLI 对象，拒绝重复字段与额外输出。
        encoded = json.dumps(reply, separators=(",", ":"), allow_nan=False).encode("ascii")
        require(type(reply) is dict and encoded == line, "invalid console response")
    except (ValueError, RecursionError):
        raise Failure("invalid console response") from None
    return reply


def _equal(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def _saved_tasks(state):
    if state.get("schema") == "domain.1":
        from distribution.unified import domain_service
        domain_service.validate(state)
        state = state["base"]
    return state.get("tasks")


def _exercise(process, deadline, previous):
    checked = []

    def ask(text, expected=None, *, denied=False):
        reply = _request(process, deadline, text)
        if denied:
            require(_equal(reply, _DENIED), "expected denied command")
        else:
            require(reply.keys() == {"ok", "data"} and reply["ok"] is True
                    and (expected is None or _equal(reply["data"], expected)),
                    f"unexpected console response at command {len(checked)+1}")
        checked.append(text)
        return reply.get("data")

    restore = previous is not None
    tasks = list(previous) if restore else []
    ask("system status", dict(core="ready", tasks=len(tasks)))
    services = ask("service list")
    require(type(services) is list and len(services) == 3
            and all(type(s) is dict and type(s.get("cap")) is str for s in services)
            and sorted(s["cap"] for s in services) == ["file.inspect", "file.protect", "memory.read"],
            "unexpected service catalog")
    if not restore:
        ask("file list", [])
        ask("file put demo hello world", dict(name="demo", version=1))
    ask("file list", ["demo"])
    ask("task list", tasks)
    if not restore:
        for number, cap, name in ((1, "file.inspect", "demo"), (2, "memory.read", "")):
            draft = dict(id=number, cap=cap, name=name, status="draft", result=None)
            ask(("task create " + cap + " " + name).rstrip(), draft)
            ask(f"task run {number}", denied=True)
            ask(f"task show {number}", draft)
            ask(f"task approve {number}", dict(draft, status="approved"))
            done = ask(f"task run {number}")
            value = done.get("result") if type(done) is dict else None
            require(type(value) is int and (value == 11 if name else 0 <= value <= usb.boot.MEMORY)
                    and _equal(done, dict(draft, status="done", result=value)), "invalid task result")
            tasks.append(done)
            ask(f"task run {number}", denied=True)
            ask(f"task receipt {number}", done)
        draft = dict(id=3, cap="file.inspect", name="demo", status="draft", result=None)
        ask("task create file.inspect demo", draft)
        tasks.append(ask("task approve 3", dict(draft, status="approved")))
        # Track the write lock separately from the single-use authorization.
        # 文件写保护与单次执行授权分别核验。
        lock = dict(id=4, cap="file.protect", name="demo", status="draft", result=None)
        ask("task create file.protect demo", lock)
        ask("task run 4", denied=True)
        ask("file protected", [])
        ask("task approve 4", dict(lock, status="approved"))
        tasks.append(ask("task run 4", dict(lock, status="done", result=1)))
        ask("task run 4", denied=True)
        ask("task receipt 4", tasks[3])
        ask("file put demo other", denied=True)
        ask("file protected", ["demo"])
    else:
        for number in (1, 2, 4):
            ask(f"task receipt {number}", tasks[number-1])
            ask(f"task run {number}", denied=True)
        ask("file protected", ["demo"])
        ask("file put demo other", denied=True)
        ask("task show 3", tasks[2])
        revoked = dict(tasks[2], status="revoked")
        ask("task revoke 3", revoked)
        ask("task run 3", denied=True)
        ask("task show 3", revoked)
        tasks[2] = revoked
        ask("file protected", ["demo"])
        ask("file unprotect demo", True)
        ask("task run 4", denied=True)
        ask("file protected", [])
    ask("task list", tasks)
    ask("system status", dict(core="ready", tasks=len(tasks)))
    ask("quit", dict(quit=True))
    require(_line(process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=checked, tasks=tasks, repeat_denied=True, protected_write_denied=True,
                protection_restored=restore, operator_unprotected=restore,
                receipts_restored=restore, revoked_run_denied=restore)


def _boot(fd, disk, folder, previous):
    return _launch(fd, disk, folder, lambda vm, deadline: _exercise(vm.process, deadline, previous))


def _launch(fd, disk, folder, exercise, *, keyboard=False, interactive=False):
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory(dir="/tmp")))
        (work / "vars.fd").write_bytes(usb.boot.VARS.read_bytes())
        vm = usb.boot.VM(None, folder)
        vm.tmp = work
        vm.process = subprocess.Popen(command(fd, disk, work, keyboard=keyboard),
                                      cwd=work, pass_fds=(fd, disk),
                                      env={"PATH": os.defpath, "LC_ALL": "C"},
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL)
        stack.callback(vm.process.stdin.close)
        stack.callback(vm.process.stdout.close)
        stack.callback(reap, vm.process)
        deadline = time.monotonic() + 300
        _ready(vm.process, deadline)
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        result = exercise(vm, deadline)
        # The interactive user may spend minutes reading or make no edits.
        # 交互用户可以长时间阅读，或全程只读。自动验收仍要求写盘。
        usb.check_power(vm, time.monotonic() + 30 if interactive else deadline)
        if interactive:
            usb.check_usb(vm)
            stats = {}
        else:
            stats = persistent._io(vm, True)
        vm.qmp("quit")
        require(vm.process.wait(timeout=20) == 0, "unclean console shutdown")
        core_vm._closed(vm.process.stdout)
        return dict(result, guest_poweroff=True, **stats)


def _sessions(image, sha, evidence, launch, schema, verify):
    require(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user required")
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, evidence, recovery_guest._METER, recovery_guest._PIN)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        path = evidence / "agent.img"
        disk = stack.enter_context(open(path, "x+b", buffering=0,
                                       opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)))
        before = agent_store.blank()
        require(disk.write(before) == agent_store.SIZE, "short journal seed")
        state = disk.fileno()
        boots = []
        previous = None
        for phase in ("create", "restore"):
            folder = evidence / phase
            folder.mkdir(mode=0o700)
            require(meter_vm._disk(state, path) == before, "changed disk")
            boot = launch(fd, state, folder, previous)
            before = meter_vm._disk(state, path)
            with agent_store.Store(path) as store:
                saved = store.load()
            require(_equal(_saved_tasks(saved), boot["tasks"]), "task journal mismatch")
            previous = verify(saved, boot)
            boot.update(phase=phase, disk_sha256=sha256(before).hexdigest())
            persistent._write(folder / "io.json", boot)
            boots.append(boot)
        report = dict(schema=schema, sha256=sha, boots=boots,
                      environment="qemu", activation_allowed=False, physical_evidence="not_run")
        persistent._write(evidence / "report.json", report)
        return report


def run(image, sha, evidence):
    return _sessions(image, sha, evidence, _boot, "paos.standalone.agent_vm.v1",
                     lambda saved, boot: boot["tasks"])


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
