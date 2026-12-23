"""Two cold boots on a new disposable QEMU disk. No host disk argument.
新建可丢弃的 QEMU 仿真盘并冷启动两次，不接受宿主磁盘参数。
"""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import local, reap, remaining, require
from distribution.unified.workspace import render
from . import disk, run


SAVE = ("f8", "n", *"demo", "f6", "q", "f6", "esc", "esc")
OPEN = ("f8", "o", "esc", "esc")


def command(usb, state, work):
    return run.command(usb, work, True) + [
        "-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{state}",
        "-device", f"virtio-blk-pci,drive=local,serial={disk.SERIAL}"]


def _trace(raw, steps):
    # Reuse the existing USB firmware handoff and keyboard READY checks.
    # 复用 USB 固件交接与键盘就绪检查。
    pos = raw.find(run.INIT)
    if pos < 0:
        return run.trace(raw, True)
    parts = raw[pos:].split(b"\n", 2)
    if len(parts) < 3:
        return run.trace(raw, True)
    head = run.trace(raw[:len(raw)-len(parts[2])], True)
    body = parts[2].replace(b"\r\n", b"\n").split(b"\n")
    expected = [b"STANDALONE DESK documents"] * (len(steps) - 2) + [
        b"STANDALONE DESK home", b"STANDALONE DESK closed",
        b"STANDALONE STOP", b"PAOS EXIT standalone 0"]
    require(body.pop() == b"" and body == expected[:len(body)], "unexpected disk session")
    return head + body


def _expect(vm, end, steps, previous, count):
    while True:
        remaining(end)
        require(vm.process.poll() is None, "emulator stopped")
        raw = vm.raw_serial()
        if raw.endswith(b"\n"):
            lines = _trace(raw, steps)
            require(lines[:len(previous)] == previous and len(lines) <= count, "unexpected events")
            if len(lines) == count:
                return lines
        time.sleep(.1)


def _frame(frame, mode, status, text=""):
    doc = dict(mode=mode, status=status, names=["demo"], index=0, name="",
               text=text, cursor=len(text))
    _compare_frame(frame, doc)


def _compare_frame(frame, doc):
    width, height = frame.size
    require(width >= 800 and height >= 600, "workspace resolution")
    side = 1200 if width >= 1200 and height >= 900 else 800
    left, top = (width-side)//2, (height-side*3//4)//2
    actual = frame.crop((left, top, left+side, top+side*3//4)).tobytes()
    snapshot = dict(app="documents", documents=doc, local_disk=True)
    expected = render(side, snapshot, dict(ram_only=False, local_disk=True), [])
    require(all(actual[i::3] == expected[2-i::4] for i in range(3)), "document frame mismatch")


def _io(vm, saving):
    usb = run.check_usb(vm)
    drives = [d["inserted"] for d in vm.qmp("query-block") if d.get("device") == "local"]
    require(len(drives) == 1 and drives[0].get("ro") is False and drives[0].get("drv") == "raw",
            "unexpected local disk")
    stats = [d["stats"] for d in vm.qmp("query-blockstats") if d.get("device") == "local"]
    require(len(stats) == 1, "missing disk counters")
    read, written = stats[0]["rd_bytes"], stats[0]["wr_bytes"]
    require(type(read) is int and read > 0 and type(written) is int
            and (written > 0 if saving else written == 0), "unexpected disk I/O")
    return dict(usb_read_bytes=usb["rd_bytes"], usb_write_bytes=usb["wr_bytes"],
                disk_read_bytes=read, disk_write_bytes=written)


def exercise(usb, state, folder, saving):
    steps = SAVE if saving else OPEN
    views = ({8: ("edit", "dirty", "q"), 9: ("list", "saved")} if saving
             else {1: ("list", "ready"), 2: ("edit", "ready", "q")})
    return _boot(usb, state, folder, saving, steps, views, _frame)


def _boot(usb, state, folder, saving, steps, views, check_frame):
    folder.mkdir(mode=0o700)
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory())).resolve()
        (work / "vars.fd").write_bytes(run.boot.VARS.read_bytes())
        vm = run.boot.VM(None, folder)
        vm.tmp = work
        log = stack.enter_context((folder / "guest.log").open("xb"))
        vm.process = subprocess.Popen(
            command(usb, state, work), cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
            pass_fds=(usb, state), stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stack.callback(reap, vm.process)
        end = time.monotonic() + 240
        lines = _expect(vm, end, steps, [], 2)
        log.write(b"\n".join(lines) + b"\n")
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        vm.shot("000-ready")
        for i, key in enumerate(steps, 1):
            vm.qmp("send-key", keys=[{"type": "qcode", "data": key}], **{"hold-time": 70})
            lines = _expect(vm, end, steps, lines, i + 2)
            log.write(lines[-1] + b"\n")
            frame = vm.shot(f"{i:03d}-desk")
            if i in views:
                check_frame(frame, *views[i])
        vm.key("q")
        lines = _expect(vm, end, steps, lines, len(steps) + 4)
        log.write(b"\n".join(lines[-2:]) + b"\n")
        run.check_power(vm, end)
        io = _io(vm, saving)
        vm.qmp("quit")
        require(vm.process.wait(timeout=20) == 0 and _trace(vm.raw_serial(), steps) == lines,
                "unclean disk session")
        return dict(action="save" if saving else "open", keys_sent=len(steps)+1,
                    guest_poweroff=True, frames_checked=len(views), **io)


def _read(fd, path, expected, decode):
    os.fsync(fd)
    info = os.fstat(fd)
    require(info.st_size == disk.SIZE and info.st_mode == stat.S_IFREG | 0o600
            and info.st_uid == os.geteuid() and info.st_nlink == 1
            and os.path.samestat(info, path.lstat()), "changed local file")
    data = os.pread(fd, disk.SIZE, 0)
    require(len(data) == disk.SIZE and decode(data) == expected, "disk state mismatch")
    return sha256(data).hexdigest()


def _sessions(usb, evidence):
    return _pair(usb, evidence, exercise, disk.decode, {"demo": "q"})


def _pair(usb, evidence, launch, decode, expected):
    path = evidence / "local.img"
    with open(path, "x+b", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)) as stream:
        fd = stream.fileno()
        require(stream.write(disk.seed()) == disk.SIZE, "bad disk seed")
        stream.flush()
        initial = _read(fd, path, {}, disk.decode)
        results = []
        previous = initial
        for name, saving in (("save", True), ("open", False)):
            result = launch(usb, fd, evidence / name, saving)
            digest = _read(fd, path, expected, decode)
            require((digest != previous) == saving, "unexpected disk change")
            result.update(disk_sha256=digest)
            _write(evidence / name / "io.json", result)
            results.append(result)
            previous = digest
        return initial, results


def _write(path, obj):
    with path.open("x", encoding="ascii") as output:
        output.write(json.dumps(obj, sort_keys=True) + "\n")
        output.flush()
        os.fsync(output.fileno())


def verify(image, pin, evidence):
    return _verify(image, pin, evidence, _sessions, "paos.standalone.persistent.v1")


def _verify(image, pin, evidence, sessions, schema):
    from distribution.unified import pc_preflight as pc

    parent = pc._root(evidence.parent)
    require(parent.stat().st_uid == os.geteuid() and parent.stat().st_mode == stat.S_IFDIR | 0o700
            and evidence.name not in ("", ".", "..") and not evidence.is_relative_to(pc.build.ROOT)
            and not any(os.path.lexists(p / name) for p in evidence.parents for name in
                        (".git", "manifest.json", "volumes", "checkpoint.json", pc.build.IMAGE))
            and re.fullmatch("[0-9a-f]{64}", pin), "private new evidence directory required")
    with ExitStack() as stack:
        usb = run.snapshot(stack, image, 192 * run.boot.LIMIT, pin)
        with mmap.mmap(usb, 0, access=mmap.ACCESS_READ) as data:
            run.check_mode(data, unified=True)
        with os.fdopen(os.dup(usb), "rb") as stream:
            run.disk.verify_gpt(stream)
        os.lseek(usb, 0, os.SEEK_SET)
        evidence.mkdir(mode=0o700)
        local(evidence, directory=True)
        try:
            initial, results = sessions(usb, evidence)
        except Exception as exc:
            # Only fixed diagnostics. Leave the disk, accepted events and captures in place.
            # 仅输出固定诊断，保留磁盘、已核验事件与画面。
            phase = "open" if (evidence / "open").exists() else "save"
            _write(evidence / "failure.json", dict(phase=phase, error=type(exc).__name__,
                                                  automatic_retry=False))
            raise
        report = dict(schema=schema, environment="qemu", sha256=pin,
                      initial_sha256=initial, boots=results, physical_evidence="not_run",
                      activation_allowed=False)
        _write(evidence / "report.json", report)
        return report


def main():
    _main(verify, __doc__)


def _main(probe, description):
    parser = argparse.ArgumentParser(description=description, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        result = probe(args.image, args.sha256, args.evidence)
    except Exception as exc:
        fault = exc.__traceback__
        while fault.tb_next:
            fault = fault.tb_next
        raise SystemExit(f"STOP {type(exc).__name__} {fault.tb_lineno} preserve evidence / 保留证据") from None
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
