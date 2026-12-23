"""Offline Full F9 boots on one new synthetic journal, including a hard VM stop.
同一块新建合成日志盘上离线冷启动 Full，包含一次强制终止虚拟机。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import re
import select
import signal
import socket
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, local, reap, remaining, require
from distribution.unified import app_manifest, journal, meter_store, pc_preflight as pc, recovery_guest
from . import core_vm, panel, persistent, run as usb

# Fixed expectations independent of guest key handling. / 按固定预期验收，不复用来宾按键处理。
_PLAN = {
    "grant": (("f9", "absent", 0, False), ("i", "installed", 1, False),
              ("r", "installed", 1, True), ("g", "granted", 2, False)),
    "run": (("f9", "granted", 2, False), ("r", "done", 4, False), ("v", "revoked", 5, False),
            ("r", "revoked", 5, True)),
    "remove": (("f9", "revoked", 5, False), ("r", "revoked", 5, True), ("x", "removed", 6, False)),
    "check": (("f9", "removed", 6, False), ("r", "removed", 6, True)),
}
_REVOKE = {
    "grant": _PLAN["grant"],
    "revoke": (("f9", "granted", 2, False), ("v", "revoked", 3, False), ("r", "revoked", 3, True)),
    "denied": (("f9", "revoked", 3, False), ("r", "revoked", 3, True)),
}
_READ_ONLY = ("check", "denied")
_PREFIX = b"PAOS_METER "


def command(fd, disk, work):
    args = core_vm.command(fd, work)
    args[args.index("-smbios")+1] = "type=1,serial=PAOS-METER-245"
    return args + ["-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{disk}",
                   "-device", "virtio-blk-pci,drive=local,serial=paos-meter-245"]


def _read(vm, deadline, count, *, boot=False):
    raw = b""
    pipe = vm.process.stdout
    while True:
        require(vm.process.poll() is None, "emulator stopped")
        if not select.select([pipe], [], [], min(.25, remaining(deadline)))[0]:
            continue
        part = os.read(pipe.fileno(), 8193 - len(raw))
        raw += part
        require(part and len(raw) <= 8192, "invalid serial stream")
        body = raw[raw.index(b"PAOS"):] if boot and b"PAOS" in raw else raw
        if boot and b"PAOS" not in raw:
            continue
        if body.count(b"\n") >= count:
            require(body.count(b"\n") == count and body.endswith(b"\n"), "extra serial data")
            if boot:
                lines = usb.trace(raw, True)
                require(len(lines) == 2, "missing desktop")
                return lines
            return body.replace(b"\r\n", b"\n").split(b"\n")[:-1]


def _meter(lines, step, value, total):
    _, status, generation, denied = step
    require(len(lines) == 2 and lines[0].startswith(_PREFIX)
            and lines[1] == b"STANDALONE DESK apps", "missing F9 receipt")
    payload = lines[0][len(_PREFIX):]
    if status == "done":
        value = json.loads(payload.decode("ascii"))["result"]
    if status == "done" or (status, generation) in (("revoked", 5), ("removed", 6)):
        require(type(value) is int and 0 <= value <= total, "bad memory sample")
    else:
        require(value is None, "premature sample")
    expected = dict(status=status, generation=generation, denied=denied, result=value)
    require(payload == json.dumps(expected, sort_keys=True).encode("ascii"), "unexpected F9 receipt")
    return expected


def _frame(frame, state, meter):
    width, height = frame.size
    require(width >= 800 and height >= 600, "workspace resolution")
    side = 1200 if width >= 1200 and height >= 900 else 800
    left, top = (width-side)//2, (height-side*3//4)//2
    actual = frame.crop((left, top, left+side, top+side*3//4)).tobytes()
    desk = dict(app="apps", offset=0, notes=dict(slot=1, text="", cursor=0, counts=[0, 0, 0]),
                apps=dict(index=0, states=["enabled"] * 5, confirm=False), meter=meter)
    expected = panel.pixels(state, side, desk=desk)
    require(all(actual[i::3] == expected[2-i::4] for i in range(3)), "meter frame mismatch")


def _exercise(vm, deadline, phase, value, log, lines):
    log.write(b"\n".join(lines) + b"\n")
    total, available, _ = map(int, usb.READY.fullmatch(lines[1]).groups())
    # usb.READY requires one CPU. / 启动回执限定单核。
    state = dict(page=1, total=total, available=available, cpus=1, tasks=0,
                 core=True, keyboard=True, status="ready")
    vm.shot("000-ready")
    keys, snapshots = [], []

    def send(key, count):
        vm.qmp("send-key", keys=[dict(type="qcode", data=key)], **{"hold-time": 70})
        keys.append(key)
        time.sleep(.15)
        return _read(vm, deadline, count)

    steps = _PLAN[phase] if phase in _PLAN else _REVOKE[phase]
    for index, step in enumerate(steps, 1):
        lines = send(step[0], 2)
        snapshot = _meter(lines, step, value, total)
        log.write(b"\n".join(lines) + b"\n")
        value = snapshot["result"]
        snapshots.append(snapshot)
        _frame(vm.shot(f"{index:03d}-{step[0]}"), state, snapshot)

    cut = phase in ("run", "revoke")
    if not cut:
        for key, expected in (("esc", [b"STANDALONE DESK home"]), ("esc", [b"STANDALONE DESK closed"]),
                              ("q", [b"STANDALONE STOP", b"PAOS EXIT standalone 0"])):
            require(send(key, len(expected)) == expected, "unexpected desktop exit")
            log.write(b"\n".join(expected) + b"\n")
        usb.check_power(vm, deadline)
    stats = persistent._io(vm, phase not in _READ_ONLY)
    if cut:
        status = vm.qmp("query-status")
        interrupted = ("SHUTDOWN", "RESET", "STOP", "SUSPEND", "GUEST_PANICKED", "BLOCK_IO_ERROR")
        require(status.get("status") == "running" and status.get("running") is True
                and all(e["event"] not in interrupted for e in vm.events), "guest not at revoke")
        vm.process.kill()
        require(vm.process.wait(timeout=20) == -signal.SIGKILL, "missing hard stop")
    else:
        vm.qmp("quit")
        require(vm.process.wait(timeout=20) == 0, "unclean exit")
    core_vm._closed(vm.process.stdout)
    return dict(phase=phase, keys=keys, frames_checked=len(snapshots), meter=snapshots,
                forced_kill=cut, guest_poweroff=not cut, **stats)


def _boot(fd, disk, folder, phase, value, raw, pin):
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory(dir="/tmp")))
        (work / "vars.fd").write_bytes(usb.boot.VARS.read_bytes())
        (work / "app").write_bytes(raw)
        (work / "pin").write_bytes(pin.encode("ascii"))
        log = stack.enter_context((folder / "guest.log").open("xb"))
        vm = usb.boot.VM(None, folder)
        vm.tmp = work
        vm.process = subprocess.Popen(
            command(fd, disk, work), cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
            pass_fds=(fd, disk), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        stack.callback(vm.process.stdin.close)
        stack.callback(vm.process.stdout.close)
        stack.callback(reap, vm.process)
        deadline = time.monotonic() + 240
        lines = _read(vm, deadline, 2, boot=True)
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        return _exercise(vm, deadline, phase, value, log, lines)


def _disk(fd, path):
    os.fsync(fd)
    info = os.fstat(fd)
    require(info.st_size == journal.SIZE and info.st_mode == stat.S_IFREG | 0o600
            and info.st_uid == os.geteuid() and info.st_nlink == 1
            and os.path.samestat(info, path.lstat()), "changed journal")
    data = os.pread(fd, journal.SIZE, 0)
    require(len(data) == journal.SIZE, "short journal")
    return data


def _sessions(fd, evidence, raw, pin, *, plan=_PLAN):
    path = evidence / "meter.img"
    before = journal.blank()
    initial = sha256(before).hexdigest()
    boots = []
    value = identity = None
    with open(path, "x+b", buffering=0, opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)) as disk:
        require(disk.write(before) == journal.SIZE, "short seed")
        state = disk.fileno()
        for phase, steps in plan.items():
            folder = evidence / phase
            folder.mkdir(mode=0o700)
            require(_disk(state, path) == before, "disk replaced")
            result = _boot(fd, state, folder, phase, value, raw, pin)
            value = result["meter"][-1]["result"]
            after = _disk(state, path)
            saved = meter_store._restore(state, raw, pin)
            if phase == "grant":
                identity = saved["identity"]
            _, status, generation, _ = steps[-1]
            require(saved == dict(generation=generation, status=status, result=value, identity=identity,
                                  app=raw.decode("ascii"), pin=pin)
                    and (after == before) == (phase in _READ_ONLY), "unexpected journal state")
            result.update(disk_sha256=sha256(after).hexdigest())
            persistent._write(folder / "io.json", result)
            boots.append(result)
            before = after
    return initial, boots


def run(image, sha, evidence, raw, pin, *, revoke_before_run=False):
    require(type(revoke_before_run) is bool, "invalid profile")
    plan = _REVOKE if revoke_before_run else _PLAN
    app_manifest.parse(raw, pin)
    require(raw == recovery_guest._METER and pin == recovery_guest._PIN
            and type(sha) is str and re.fullmatch("[0-9a-f]{64}", sha), "unexpected pins")
    core_vm._private(pc._root(evidence.parent))
    require(evidence.name not in ("", ".", "..") and not evidence.is_relative_to(pc.build.ROOT)
            and not any(os.path.lexists(p / name) for p in evidence.parents for name in
                        (".git", "manifest.json", "volumes", "checkpoint.json", pc.build.IMAGE)),
            "private evidence directory required")
    with ExitStack() as stack:
        fd = usb.snapshot(stack, image, 192 * usb.boot.LIMIT, sha)
        with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as data:
            usb.check_mode(data, unified=True)
        with os.fdopen(os.dup(fd), "rb") as stream:
            usb.disk.verify_gpt(stream)
        os.lseek(fd, 0, os.SEEK_SET)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        try:
            initial, boots = _sessions(fd, evidence, raw, pin, plan=plan)
        except Exception as exc:
            phase = next((p for p in reversed(plan) if (evidence / p).exists()), "seed")
            persistent._write(evidence / "failure.json", dict(phase=phase, error=type(exc).__name__,
                                                               automatic_retry=False))
            raise
        report = dict(schema="paos.standalone.meter_vm.v1", environment="qemu", sha256=sha,
                      app_sha256=pin, initial_sha256=initial, boots=boots,
                      physical_evidence="not_run", activation_allowed=False)
        if revoke_before_run:
            report["profile"] = "revoke_before_run"
        persistent._write(evidence / "report.json", report)
        return report


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--revoke-before-run", action="store_true",
                        help="Three boots, revoke unused grant / 三次启动，撤销未使用的授权")
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--app", type=Path, action="append", required=True)
    parser.add_argument("--pin", action="append", required=True)
    parser.add_argument("--sha256", action="append", required=True)
    try:
        args = parser.parse_args(argv)
        app, = args.app
        pin, = args.pin
        sha, = args.sha256
        path = app.absolute()
        require(sys.platform == "linux" and os.geteuid() != 0
                and local(path) <= app_manifest.MAX_BYTES, "ordinary local manifest required")
        report = run(args.image.absolute(), sha, args.evidence.absolute(),
                     pc._read(path, app_manifest.MAX_BYTES), pin, revoke_before_run=args.revoke_before_run)
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError):
        print("Meter stopped. Inspect evidence. / 应用验收停止，请核查证据。", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
