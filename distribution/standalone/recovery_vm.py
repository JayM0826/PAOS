"""Eight isolated Unified Full boots with two synthetic journals and two VM kills.
两块合成日志盘，八次隔离启动统一 Full，两次强制终止虚拟机。
"""
import argparse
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

from distribution.constellation.machines import Failure, reap, remaining, require
from distribution.unified import checkpoint, journal
from . import recovery_oracle, core_vm, persistent, run as usb


_PIN = "aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635"
_CUT = {"prepare": "prepared", "commit": "committed"}
_PLAN = (("recovery.img", ("seed", "prepare", "check", "commit", "check")),
         ("execute.img", ("seed", "execute", "check")))
_INIT = b"PAOS INIT recovery"
_LIMIT = 8192


def command(fd, disk, work, mode):
    require(mode in ("seed", "prepare", "commit", "execute", "check"), "invalid mode")
    args = usb.command(fd, work, True)
    require(args[args.index("-nic")+1] == "none" and "-netdev" not in args, "network enabled")
    args[args.index("-serial")+1] = "stdio"
    return args + ["-smbios", "type=1,serial=PAOS-RECOVERY-" + mode,
                   "-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{disk}",
                   "-device", "virtio-blk-pci,drive=local,serial=paos-recover-240"]


def trace(raw, mode):
    require(type(raw) is bytes and 0 < len(raw) <= _LIMIT, "serial limit")
    prefix, sep, body = raw.partition(_INIT)
    handoff = usb.USB.search(prefix)
    require(sep and handoff and handoff.end() == len(prefix)
            and (handoff.start() == 0 or prefix[handoff.start()-1] == 10)
            and b"PAOS" not in prefix, "missing USB handoff")
    before = re.sub(rb"^(?:\x1b\[[0-9;=]*[JhH])*", b"", prefix[:handoff.start()])
    require(before in (b"", handoff.group().replace(b": starting ", b": loading ", 1)),
            "unknown firmware output")
    lines = body.replace(b"\r\n", b"\n").split(b"\n")
    if mode in _CUT:
        require(lines == [b"", b"PAOS_CUT " + _CUT[mode].encode("ascii"), b""], "missing cut")
        return None
    require(len(lines) == 4 and not lines[0] and lines[1].startswith(b"PAOS_RECOVERY ")
            and lines[2:] == [b"PAOS EXIT recovery 0", b""], "unexpected recovery sequence")
    return lines[1][len(b"PAOS_RECOVERY "):]


def _wait(vm, deadline, mode):
    pipe = vm.process.stdout
    raw = b""
    while True:
        require(vm.process.poll() is None, "emulator stopped")
        if not select.select([pipe], [], [], min(.25, remaining(deadline)))[0]:
            continue
        part = os.read(pipe.fileno(), _LIMIT + 1 - len(raw))
        raw += part
        require(part and len(raw) <= _LIMIT, "invalid serial stream")
        start = raw.find(b"PAOS")
        if start < 0:
            continue
        lines = raw[start:].replace(b"\r\n", b"\n").split(b"\n")[:-1]
        if lines:
            require(lines[0] == _INIT, "recovery initialization failed")
        if len(lines) >= 2:
            if mode in _CUT or len(lines) >= 3:
                return trace(raw, mode)
            require(lines[1].startswith(b"PAOS_RECOVERY "), "missing recovery result")


def _boot(fd, disk, evidence, mode):
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory(dir="/tmp")))
        (work / "vars.fd").write_bytes(usb.boot.VARS.read_bytes())
        vm = usb.boot.VM(None, evidence)
        vm.tmp = work
        vm.process = subprocess.Popen(
            command(fd, disk, work, mode), cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
            pass_fds=(fd, disk), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        stack.callback(vm.process.stdin.close)
        stack.callback(vm.process.stdout.close)
        stack.callback(reap, vm.process)
        deadline = time.monotonic() + 240
        while not (work / "qmp").exists():
            require(vm.process.poll() is None, "emulator stopped")
            time.sleep(min(.05, remaining(deadline)))
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        payload = _wait(vm, deadline, mode)
        if mode not in _CUT:
            usb.check_power(vm, deadline)
        stats = persistent._io(vm, mode != "check")
        if mode in _CUT:
            status = vm.qmp("query-status")
            # Examine events through this reply, including those queued during the cut.
            # 核对截至此次应答的事件，包括断点期间已排队的事件。
            interrupted = ("SHUTDOWN", "RESET", "STOP", "SUSPEND", "GUEST_PANICKED", "BLOCK_IO_ERROR")
            require(type(status) is dict and status.get("status") == "running"
                    and status.get("running") is True
                    and all(event["event"] not in interrupted for event in vm.events),
                    "guest not at cut")
            vm.process.kill()
            require(vm.process.wait(timeout=20) == -signal.SIGKILL, "missing hard stop")
        else:
            vm.qmp("quit")
            require(vm.process.wait(timeout=20) == 0, "unclean shutdown")
        core_vm._closed(vm.process.stdout)
        return payload, stats


def _read(fd, path):
    os.fsync(fd)
    info = os.fstat(fd)
    require(info.st_size == journal.SIZE and info.st_mode == stat.S_IFREG | 0o600
            and info.st_uid == os.geteuid() and info.st_nlink == 1
            and os.path.samestat(info, path.lstat()), "changed journal file")
    generation, data = journal.read(fd)
    state = checkpoint.decode(data) if generation else None
    require(not generation or state["generation"] == generation, "generation mismatch")
    raw = os.pread(fd, journal.SIZE, 0)
    require(len(raw) == journal.SIZE, "short disk")
    return raw, state


def _receipt(state):
    return dict(generation=state["generation"], identity_hash=sha256(state["identity"].encode()).hexdigest(),
                pin=state["pin"], allowed=state["allowed"], task=state["task"], result=state["result"],
                file_hash=sha256(state["files"]["demo"].encode("ascii")).hexdigest())


def _expected(mode, previous, state, before):
    # Rebuild every byte in memory, including the uncommitted slot and the consumed intent.
    # 在内存重建整盘，包括未发布槽和执行前已消耗权限的意图记录。
    require(state and state["pin"] == _PIN, "wrong app")
    if mode == "check":
        return before, previous
    if mode == "seed":
        target = dict(state, generation=1, task="pending", allowed=True, result=None, files={"demo": "before"})
    elif mode in _CUT:
        target = dict(previous, generation=2, task="cancelled", allowed=False, files={"demo": "after"})
    else:
        require(type(state["result"]) is int and 0 <= state["result"] <= usb.boot.MEMORY, "invalid meter result")
        target = dict(previous, generation=3, task="done", allowed=False, result=state["result"])
    with os.fdopen(os.memfd_create("expected"), "w+b", buffering=0) as mirror:
        require(mirror.write(before) == journal.SIZE, "short reference disk")
        fd = mirror.fileno()
        if mode == "execute":
            intent = dict(previous, generation=2, task="uncertain", allowed=False)
            journal.commit(fd, 1, checkpoint.encode(intent))
        prepared = []

        def capture(stage):
            if mode == "prepare" and stage == "prepared":
                prepared.append(os.pread(fd, journal.SIZE, 0))

        journal.commit(fd, target["generation"]-1, checkpoint.encode(target), capture)
        if mode == "prepare":
            return prepared[0], previous
        return os.pread(fd, journal.SIZE, 0), target


def _sessions(fd, evidence):
    boots = []
    identities = set()
    for name, modes in _PLAN:
        path = evidence / name
        with open(path, "x+b", buffering=0, opener=lambda p, f: os.open(p, f, 0o600)) as disk:
            before, previous = journal.blank(), None
            require(disk.write(before) == journal.SIZE, "short seed disk")
            for mode in modes:
                require(_read(disk.fileno(), path) == (before, previous), "replaced or rolled back disk")
                payload, stats = _boot(fd, disk.fileno(), evidence, mode)
                after, state = _read(disk.fileno(), path)
                if mode != "check":
                    phase = {"seed": "seed", "prepare": "prepared", "commit": "committed", "execute": "done"}[mode]
                    try:
                        recovery_oracle.verify(after, phase)
                    except ValueError:
                        raise Failure("invalid independent disk evidence") from None
                require(_expected(mode, previous, state, before) == (after, state), "unexpected disk state")
                receipt = _receipt(state)
                if mode == "seed":
                    require(receipt["identity_hash"] not in identities, "repeated disk identity")
                    identities.add(receipt["identity_hash"])
                expected = None if mode in _CUT else json.dumps(receipt, sort_keys=True).encode("ascii")
                require(payload == expected, "serial and disk disagree")
                boots.append(dict(disk=name, mode=mode, guest_poweroff=mode not in _CUT,
                                  cut=_CUT.get(mode), receipt=receipt, disk_sha256=sha256(after).hexdigest(),
                                  **stats))
                before, previous = after, state
    return boots


def run(image: Path, sha: str, evidence: Path):
    require(sys.platform == "linux" and os.geteuid() != 0 and type(sha) is str
            and re.fullmatch("[a-f0-9]{64}", sha), "ordinary Linux user and image digest required")
    if not os.path.lexists(evidence):
        core_vm._private(evidence.parent)
        evidence.mkdir(mode=0o700)
    core_vm._private(evidence)
    require(not any(evidence.iterdir()), "fresh evidence required")
    with ExitStack() as stack:
        fd = usb.snapshot(stack, image, 192 * usb.boot.LIMIT, sha)
        with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as data:
            usb.check_mode(data, unified=True)
        with os.fdopen(os.dup(fd), "rb") as stream:
            usb.disk.verify_gpt(stream)
        os.lseek(fd, 0, os.SEEK_SET)
        out = stack.enter_context(open(evidence / "recovery_vm.json", "x", encoding="ascii",
                                       opener=lambda p, f: os.open(p, f, 0o600)))
        report = dict(schema="paos.standalone.recovery_vm.v1", environment="qemu", sha256=sha,
                      boots=_sessions(fd, evidence), physical_evidence="not_run", activation_allowed=False)
        out.write(json.dumps(report, sort_keys=True) + "\n")
        out.flush()
        os.fsync(out.fileno())
    return report


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", action="append", required=True)
    try:
        args = parser.parse_args(argv)
        sha, = args.sha256
        report = run(args.image.absolute(), sha, args.evidence.absolute())
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError):
        print("Recovery stopped. Inspect evidence. / 恢复停止，请核查证据。", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
