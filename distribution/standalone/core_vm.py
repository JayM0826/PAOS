"""One offline Unified Full boot with a pinned declarative app.
单次离线启动统一 Full，传入已固定摘要的声明式应用。
"""
import argparse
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
from distribution.unified import app_manifest, pc_preflight as pc
from . import run as usb


_LIMIT = 8192
_INIT = b"PAOS INIT core"
_RESULT = b"PAOS_CORE "
_EXIT = b"PAOS EXIT core 0"


def _private(path):
    local(path, directory=True)
    info = path.lstat()
    require(info.st_uid == os.geteuid() and info.st_mode == stat.S_IFDIR | 0o700,
            "private directory required")


def command(fd, work):
    args = usb.command(fd, work, True)
    require(args[args.index("-nic")+1] == "none" and "-netdev" not in args and "-fw_cfg" not in args,
            "expected isolated USB boot")
    args[args.index("-serial")+1] = "stdio"
    # File names are fixed within the private working directory. No shell or app-supplied paths.
    # 私有工作目录内使用固定文件名，不经过命令解释器，不接收应用提供的路径。
    return args + ["-smbios", "type=1,serial=PAOS-CORE-220",
                   "-fw_cfg", "name=opt/paos/app,file=app",
                   "-fw_cfg", "name=opt/paos/pin,file=pin"]


def trace(raw, manifest):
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
    require(type(obj) is dict and obj.keys() == {"id", "view", "value", "task"}
            and obj["id"] == manifest["id"] and obj["view"] == manifest["view"]
            and type(obj["value"]) is int and 0 <= obj["value"] <= 65536
            and (obj["view"] != "total_mib" or obj["value"] > 0)
            and obj["task"] == "app.1"
            and payload == json.dumps(obj, sort_keys=True).encode("ascii"), "invalid core receipt")
    return obj


def _wait(vm, deadline, manifest):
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
            require(lines[0] == _INIT, "core initialization failed")
        if len(lines) >= 2:
            require(lines[1].startswith(_RESULT), "core result unavailable")
        if len(lines) >= 3:
            return trace(raw, manifest)


def _closed(pipe):
    # A writer inherited by another process must not extend the deadline.
    # 拒绝残留写端，不让继承管道的进程延长等待。
    os.set_blocking(pipe.fileno(), False)
    require(pipe.read(1) == b"", "open or trailing serial output")


def _launch(stack, fd, evidence, raw, pin, manifest):
    work = Path(stack.enter_context(TemporaryDirectory(dir="/tmp")))
    (work / "vars.fd").write_bytes(usb.boot.VARS.read_bytes())
    for name, data in (("app", raw), ("pin", pin.encode("ascii"))):
        with open(work / name, "xb", opener=lambda p, f: os.open(p, f, 0o600)) as stream:
            require(stream.write(data) == len(data), "incomplete firmware input")
    vm = usb.boot.VM(None, evidence)
    vm.tmp = work
    vm.process = subprocess.Popen(
        command(fd, work), cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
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
    result = _wait(vm, deadline, manifest)
    usb.check_power(vm, deadline)
    stats = usb.check_usb(vm)
    vm.qmp("quit")
    require(vm.process.wait(timeout=20) == 0, "emulator failed")
    _closed(vm.process.stdout)
    return result, stats


def run(image: Path, sha: str, evidence: Path, raw: bytes, pin: str):
    """Use independently retained image and application pins.
    使用独立留存的镜像与应用摘要。
    """
    manifest = app_manifest.parse(raw, pin)
    require(sys.platform == "linux" and os.geteuid() != 0 and type(sha) is str
            and re.fullmatch("[a-f0-9]{64}", sha), "ordinary Linux user and image digest required")
    if not os.path.lexists(evidence):
        _private(evidence.parent)
        evidence.mkdir(mode=0o700)
    _private(evidence)
    path = evidence / "core_vm.json"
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
        result, stats = _launch(stack, fd, evidence, raw, pin, manifest)
        report = dict(schema="paos.standalone.core_vm.v1", environment="qemu", sha256=sha,
                      app_sha256=pin, usb_read_bytes=stats["rd_bytes"], usb_write_bytes=stats["wr_bytes"],
                      guest_poweroff=True, result=result, physical_evidence="not_run",
                      activation_allowed=False)
        out.write(json.dumps(report, sort_keys=True) + "\n")
        out.flush()
        os.fsync(out.fileno())
    return result


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("invalid arguments")


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--app", type=Path, action="append", required=True)
    parser.add_argument("--pin", action="append", required=True)
    parser.add_argument("--sha256", action="append", required=True)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    try:
        args = parser.parse_args(argv)
        app, = args.app
        pin, = args.pin
        sha, = args.sha256
        path = app.absolute()
        require(sys.platform == "linux" and os.geteuid() != 0
                and local(path) <= app_manifest.MAX_BYTES, "ordinary local manifest required")
        result = run(args.image.absolute(), sha, args.evidence.absolute(),
                     pc._read(path, app_manifest.MAX_BYTES), pin)
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError):
        print("Core boot stopped. Inspect evidence. / 核心启动停止，请核查证据。", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
