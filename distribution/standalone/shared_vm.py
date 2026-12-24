"""Four offline Full boots sharing a disposable F8/F9 journal.
离线启动四次 Full，文件和应用使用同一块可丢弃的合成日志盘。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, local, reap, require
from distribution.unified import app_manifest, journal, pc_preflight as pc, recovery_guest, shared_codec
from . import core_vm, meter_vm, panel, persistent, run as usb

_PHASES = ("grant", "cut", "remove", "check")
_METER = {
    "grant": meter_vm._PLAN["grant"],
    "remove": (*meter_vm._PLAN["run"], ("x", "removed", 6, False)),
    "check": meter_vm._PLAN["check"],
}


def command(fd, disk, work, *, cut=False):
    args = core_vm.command(fd, work)
    args[args.index("-smbios")+1] = "type=1,serial=PAOS-SHARED-250" + ("-cut" if cut else "")
    return args + ["-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{disk}",
                   "-device", "virtio-blk-pci,drive=local,serial=paos-shared-250"]


def _frame(frame, state, *, meter=None, document=None):
    width, height = frame.size
    require(width >= 800 and height >= 600, "workspace resolution")
    side = 1200 if width >= 1200 and height >= 900 else 800
    left, top = (width-side)//2, (height-side*3//4)//2
    actual = frame.crop((left, top, left+side, top+side*3//4)).tobytes()
    desk = dict(local_disk=True, offset=0, notes=dict(slot=1, text="", cursor=0, counts=[0, 0, 0]))
    if meter is not None:
        desk.update(app="apps", apps=dict(index=0, states=["enabled"] * 5, confirm=False), meter=meter)
    else:
        mode, status, text = document
        desk.update(app="documents", documents=dict(mode=mode, status=status, text=text, cursor=len(text),
                                                     names=["demo"], name="", index=0))
    expected = panel.pixels(state, side, desk=desk)
    require(all(actual[i::3] == expected[2-i::4] for i in range(3)), "shared frame mismatch")


def _exercise(vm, deadline, phase, value, log, lines):
    log.write(b"\n".join(lines) + b"\n")
    total, available, _ = map(int, usb.READY.fullmatch(lines[1]).groups())
    state = dict(page=1, total=total, available=available, cpus=1, tasks=0,
                 core=True, keyboard=True, status="ready", local_disk=True, shared=True)
    vm.shot("000-ready")
    keys, snapshots, documents = [], [], []

    def send(key, expected=None):
        vm.qmp("send-key", keys=[dict(type="qcode", data=key)], **{"hold-time": 70})
        keys.append(key)
        time.sleep(.15)
        reply = meter_vm._read(vm, deadline, len(expected) if expected else 2)
        if expected:
            require(reply == expected, "unexpected shared receipt")
            log.write(b"\n".join(reply) + b"\n")
        return reply

    def files():
        if phase == "grant":
            steps = persistent.SAVE[:-2]
            views = {8: ("edit", "dirty", "q"), 9: ("list", "saved", "")}
        else:
            steps = ("f8", "o", "x") if phase == "cut" else ("f8", "o")
            views = {1: ("list", "ready", ""), 2: ("edit", "ready", "q"), 3: ("edit", "dirty", "qx")}
        for index, key in enumerate(steps, 1):
            send(key, [b"STANDALONE DESK documents"])
            if index in views:
                _frame(vm.shot(f"{len(keys):03d}-files"), state, document=views[index])
                documents.append(list(views[index]))

    cut = phase == "cut"
    if phase != "check":
        files()
    if cut:
        send("f6", [b"PAOS_SHARED_CUT prepared"])
    else:
        for step in _METER[phase]:
            reply = send(step[0])
            snapshot = meter_vm._meter(reply, step, value, total)
            log.write(b"\n".join(reply) + b"\n")
            value = snapshot["result"]
            snapshots.append(snapshot)
            _frame(vm.shot(f"{len(keys):03d}-apps"), state, meter=snapshot)
        if phase == "check":
            files()
        send("esc", [b"STANDALONE DESK home"])
        send("esc", [b"STANDALONE DESK closed"])
        send("q", [b"STANDALONE STOP", b"PAOS EXIT standalone 0"])
        usb.check_power(vm, deadline)
    stats = persistent._io(vm, phase != "check")
    if cut:
        status = vm.qmp("query-status")
        interrupted = ("SHUTDOWN", "RESET", "STOP", "SUSPEND", "GUEST_PANICKED", "BLOCK_IO_ERROR")
        require(status.get("status") == "running" and status.get("running") is True
                and all(e["event"] not in interrupted for e in vm.events), "guest not at prepared")
        vm.process.kill()
        require(vm.process.wait(timeout=20) == -signal.SIGKILL, "missing hard stop")
    else:
        vm.qmp("quit")
        require(vm.process.wait(timeout=20) == 0, "unclean exit")
    core_vm._closed(vm.process.stdout)
    return dict(phase=phase, keys=keys, frames_checked=len(snapshots)+len(documents),
                meter=snapshots, documents=documents,
                forced_kill=cut, guest_poweroff=not cut, **stats)


def _boot(fd, disk, folder, phase, value, raw, pin, *, machine=command, exercise=_exercise):
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory(dir="/tmp")))
        (work / "vars.fd").write_bytes(usb.boot.VARS.read_bytes())
        (work / "app").write_bytes(raw)
        (work / "pin").write_bytes(pin.encode("ascii"))
        log = stack.enter_context((folder / "guest.log").open("xb"))
        vm = usb.boot.VM(None, folder)
        vm.tmp = work
        vm.process = subprocess.Popen(
            machine(fd, disk, work, cut=phase == "cut"), cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
            pass_fds=(fd, disk), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        stack.callback(vm.process.stdin.close)
        stack.callback(vm.process.stdout.close)
        stack.callback(reap, vm.process)
        deadline = time.monotonic() + 240
        lines = meter_vm._read(vm, deadline, 2, boot=True)
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        return exercise(vm, deadline, phase, value, log, lines)


def _prepared(before, after, saved):
    # Compare the entire disk, including the cleared marker and the unpublished edit.
    # 核对整盘，包括已清零的提交标记与尚未发布的新正文。
    generation = saved["generation"] + 1
    payload = shared_codec.encode(dict(saved, generation=generation, root={"demo": "qx"}))
    start = journal._PAGE + (generation % 2) * journal._SLOT
    slot = bytes(journal._PAGE) + payload.ljust(journal.MAX_BYTES, b"\0")
    require(after == before[:start] + slot + before[start+journal._SLOT:], "unexpected interrupted slot")


def _sessions(fd, evidence, raw, pin):
    path = evidence / "shared.img"
    before = journal.blank()
    initial = sha256(before).hexdigest()
    boots = []
    value = identity = None
    with open(path, "x+b", buffering=0, opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)) as disk:
        require(disk.write(before) == journal.SIZE, "short seed")
        state = disk.fileno()
        for phase in _PHASES:
            folder = evidence / phase
            folder.mkdir(mode=0o700)
            require(meter_vm._disk(state, path) == before, "disk replaced")
            result = _boot(fd, state, folder, phase, value, raw, pin)
            if result["meter"]:
                value = result["meter"][-1]["result"]
            after = meter_vm._disk(state, path)
            generation, data = journal.read(state)
            saved = shared_codec.decode(data, generation)
            if phase == "grant":
                identity = saved["identity"]
            early = phase in ("grant", "cut")
            meter = dict(generation=2 if early else 6, status="granted" if early else "removed",
                         result=value, identity=identity, app=raw.decode("ascii"), pin=pin)
            require(saved == dict(generation=4 if early else 8, identity=identity, root={"demo": "q"},
                                  work={}, meter=meter) and (after == before) == (phase == "check"),
                    "unexpected shared journal")
            if phase == "cut":
                _prepared(before, after, saved)
            result.update(disk_sha256=sha256(after).hexdigest(), generation=generation)
            persistent._write(folder / "io.json", result)
            boots.append(result)
            before = after
    return initial, boots


def _image(stack, image, sha, evidence, raw, pin):
    app_manifest.parse(raw, pin)
    require(raw == recovery_guest._METER and pin == recovery_guest._PIN
            and type(sha) is str and re.fullmatch("[0-9a-f]{64}", sha), "unexpected pins")
    core_vm._private(pc._root(evidence.parent))
    require(evidence.name not in ("", ".", "..") and not evidence.is_relative_to(pc.build.ROOT)
            and not any(os.path.lexists(p / name) for p in evidence.parents for name in
                        (".git", "manifest.json", "volumes", "checkpoint.json", pc.build.IMAGE)),
            "private evidence directory required")
    fd = usb.snapshot(stack, image, 192 * usb.boot.LIMIT, sha)
    with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as data:
        usb.check_mode(data, unified=True)
    with os.fdopen(os.dup(fd), "rb") as stream:
        usb.disk.verify_gpt(stream)
    os.lseek(fd, 0, os.SEEK_SET)
    return fd


def run(image, sha, evidence, raw, pin):
    with ExitStack() as stack:
        fd = _image(stack, image, sha, evidence, raw, pin)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        try:
            initial, boots = _sessions(fd, evidence, raw, pin)
        except Exception as exc:
            phase = next((p for p in reversed(_PHASES) if (evidence / p).exists()), "seed")
            persistent._write(evidence / "failure.json", dict(phase=phase, error=type(exc).__name__,
                                                               automatic_retry=False))
            raise
        report = dict(schema="paos.standalone.shared_vm.v1", environment="qemu", sha256=sha,
                      app_sha256=pin, initial_sha256=initial, boots=boots,
                      physical_evidence="not_run", activation_allowed=False)
        persistent._write(evidence / "report.json", report)
        return report


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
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
                     pc._read(path, app_manifest.MAX_BYTES), pin)
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError):
        print("Shared probe stopped. Inspect evidence. / 共卷验收停止，请核查证据。", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
