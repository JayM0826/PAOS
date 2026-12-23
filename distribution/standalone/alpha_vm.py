"""One isolated Unified Full USB boot with two private Unix relays.
仅通过两个私有 Unix 中继进行一次隔离的统一 Full USB 启动。
"""
from contextlib import ExitStack
import json
import mmap
import os
from pathlib import Path
import re
import select
import socket
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, local, reap, remaining, require
from . import run as usb


_LIMIT = 8192
_INIT = b"PAOS INIT alpha 10.0.2.15"
_RESULT = b"PAOS_ALPHA "
_EXIT = b"PAOS EXIT alpha 0"


def _private(path):
    local(path, directory=True)
    info = path.lstat()
    require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFDIR | 0o700,
            "private directory required")


def _endpoint(path):
    require(isinstance(path, Path) and re.fullmatch(r"/[a-zA-Z0-9_./-]{1,106}", str(path))
            and path.anchor == "/" and ".." not in path.parts, "invalid relay path")
    _private(path.parent)
    info = path.lstat()
    require(stat.S_ISSOCK(info.st_mode) and info.st_uid == os.geteuid() and info.st_nlink == 1,
            "private socket required")
    return info


def command(fd, work, tls_path, control_path):
    require(not os.path.samestat(_endpoint(tls_path), _endpoint(control_path)), "duplicate relay")
    args = usb.command(fd, work, False)
    nic = args.index("-nic")
    require(args[nic+1] == "none" and "-netdev" not in args, "unexpected network configuration")
    args[nic:nic+2] = [
        "-netdev", f"user,id=n,restrict=on,guestfwd=tcp:10.0.2.100:443-unix:{tls_path},"
                   f"guestfwd=tcp:10.0.2.101:444-unix:{control_path}",
        "-device", "virtio-net-pci,netdev=n,mac=52:54:00:08:01:71"]
    # Keep even malformed guest output off the filesystem.
    # 即使来宾输出异常，也不落盘。
    args[args.index("-serial")+1] = "stdio"
    return args


def trace(raw):
    require(type(raw) is bytes and 0 < len(raw) <= _LIMIT, "serial limit")
    prefix, sep, body = raw.partition(_INIT)
    handoff = usb.USB.search(prefix)
    require(sep and handoff and handoff.end() == len(prefix)
            and (handoff.start() == 0 or prefix[handoff.start()-1] == 10)
            and prefix.count(b"starting Boot") == 1 and b"PAOS" not in prefix
            and not re.search(rb"panic|traceback|oops:|fatal error", prefix, re.I),
            "missing USB handoff")
    before = re.sub(rb"^(?:\x1b\[[0-9;=]*[JhH])*", b"", prefix[:handoff.start()])
    require(before in (b"", handoff.group().replace(b": starting ", b": loading ", 1)),
            "unexpected firmware output")
    lines = body.replace(b"\r\n", b"\n").split(b"\n")
    require(len(lines) == 4 and lines[0] == b"" and lines[1].startswith(_RESULT)
            and lines[2:] == [_EXIT, b""], "unexpected serial sequence")
    payload = lines[1][len(_RESULT):]
    try:
        obj = json.loads(payload.decode("ascii"))
    except (ValueError, RecursionError):
        raise Failure("invalid guest result") from None
    require(type(obj) is dict and obj.keys() == {
        "action", "state", "storage", "prompt_tokens", "completion_tokens"}
        and obj["action"] == "system" and obj["state"] == "DONE"
        and obj["storage"] in ("low", "ready")
        and type(obj["prompt_tokens"]) is int and 1 <= obj["prompt_tokens"] <= 1_000_000
        and type(obj["completion_tokens"]) is int and 1 <= obj["completion_tokens"] <= 32
        and payload == json.dumps(obj, sort_keys=True).encode("ascii"), "invalid guest result")
    return obj


def _wait(vm, deadline):
    # A rejected guest may remain powered on. Do not wait for a poweroff then.
    # 失败的来宾可能不会关机，发现异常应立即停止。
    raw = b""
    pipe = vm.process.stdout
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
            require(lines[0] == _INIT, "alpha initialization failed")
        if len(lines) >= 2:
            require(lines[1].startswith(_RESULT), "alpha result unavailable")
        if len(lines) >= 3:
            return trace(raw)


def _launch(stack, fd, evidence, tls_path, control_path):
    work = Path(stack.enter_context(TemporaryDirectory(dir="/tmp")))
    (work / "vars.fd").write_bytes(usb.boot.VARS.read_bytes())
    vm = usb.boot.VM(None, evidence)
    vm.tmp = work
    vm.process = subprocess.Popen(
        command(fd, work, tls_path, control_path), cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
        pass_fds=(fd,), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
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
    result = _wait(vm, deadline)
    usb.check_power(vm, deadline)
    stats = usb.check_usb(vm)
    vm.qmp("quit")
    require(vm.process.wait(timeout=20) == 0, "emulator failed")
    require(not vm.process.stdout.read(1), "unexpected trailing serial output")
    return result, stats


def run(image: Path, sha: str, evidence: Path, tls_path: Path, control_path: Path):
    """Caller owns both listening sockets and authorizes the trial separately.
    调用方持有两个监听套接字，联验授权另行核实。
    """
    require(sys.platform == "linux" and os.geteuid() != 0 and type(sha) is str
            and re.fullmatch("[a-f0-9]{64}", sha), "ordinary Linux user and image digest required")
    if not os.path.lexists(evidence):
        _private(evidence.parent)
        evidence.mkdir(mode=0o700)
    _private(evidence)
    path = evidence / "alpha_vm.json"
    with ExitStack() as stack:
        fd = usb.snapshot(stack, image, 192 * usb.boot.LIMIT, sha)
        with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as data:
            usb.check_mode(data, unified=True)
        with os.fdopen(os.dup(fd), "rb") as stream:
            usb.disk.verify_gpt(stream)
        os.lseek(fd, 0, os.SEEK_SET)
        # Reserve evidence before starting. Empty means interrupted, never retry automatically.
        # 启动前独占证据路径。空文件视为未决，禁止自动重试。
        out = stack.enter_context(open(path, "x", encoding="ascii",
                                       opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)))
        result, stats = _launch(stack, fd, evidence, tls_path, control_path)
        report = dict(schema="paos.standalone.alpha_vm.v1", environment="qemu", sha256=sha,
                      usb_read_bytes=stats["rd_bytes"], usb_write_bytes=stats["wr_bytes"],
                      guest_poweroff=True, result=result, physical_evidence="not_run",
                      activation_allowed=False)
        out.write(json.dumps(report, sort_keys=True) + "\n")
        out.flush()
        os.fsync(out.fileno())
    return result
