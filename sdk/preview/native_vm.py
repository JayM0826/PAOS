"""Boot Full directly from a read-only USB image. / 只读 USB 镜像直接启动 Full。"""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

if __package__:
    from . import live
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import live


def machine(bundle, session, scratch, persistent, check):
    def image(name):
        return str(bundle / name).replace(",", ",,")

    shutil.copyfile(bundle / "OVMF_VARS_4M.fd", scratch / "vars.fd")
    args = ["qemu-system-x86_64", "-no-user-config", "-machine", "q35,accel=tcg",
            "-cpu", "max", "-m", "1536", "-smp", "2", "-nic", "none",
            "-no-reboot", "-monitor", "none", "-serial", "file:guest.log", "-vga", "std",
            "-drive", f"if=pflash,format=raw,readonly=on,file={image('OVMF_CODE_4M.fd')}",
            "-drive", "if=pflash,format=raw,file=vars.fd",
            "-device", "qemu-xhci,id=xhci", "-device", "usb-kbd,bus=xhci.0",
            "-drive", f"if=none,id=boot,format=raw,readonly=on,file={image('boot.img')}",
            "-device", "usb-storage,bus=xhci.0,drive=boot,bootindex=1"]
    if persistent:
        disk = session / "native.img"
        if not disk.is_symlink() and not disk.exists():
            temp = scratch / "initial.img"
            shutil.copyfile(bundle / "blank.img", temp)
            live._require(live._sha(temp) == live._sha(bundle / "blank.img"), "incomplete copy")
            temp.rename(disk)
        live._require(live._file(disk) == live._DISK_SIZE, "unexpected native volume")
        args += ["-smbios", "type=1,manufacturer=QEMU,serial=PAOS-DP450",
                 "-drive", "if=none,id=data,format=raw,file=../native.img",
                 "-device", "virtio-blk-pci,drive=data,serial=paos-dp420"]
    if check:
        # Private Unix socket for test inputs only. / 测试键盘与截屏专用私有套接字。
        args += ["-display", "none", "-qmp", "unix:check.sock,server=on,wait=off"]
    return args


def frame(path):
    raw = path.read_bytes()
    header = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\n", raw)
    live._require(header, "missing screenshot")
    width, height = map(int, header.groups())
    pixels = raw[header.end():]
    live._require(width >= 640 and height >= 400 and len(pixels) == width * height * 3,
                  "invalid frame size")
    live._require(len(set(pixels)) > 3, "blank framebuffer")
    return sha256(pixels).hexdigest()


def command(stream, name, **arguments):
    stream.write(json.dumps(dict(execute=name, arguments=arguments)).encode() + b"\n")
    stream.flush()
    while True:
        response = json.loads(stream.readline(65536))
        if "event" not in response:
            live._require("return" in response, f"QMP failed: {name}")
            break


def exercise(proc, scratch, history):
    # Never satisfy a second step from the first occurrence. / 各步骤严格消耗新日志。
    cursor = 0

    def marker(label, seconds=30):
        nonlocal cursor
        deadline = time.monotonic() + seconds
        while True:
            log = scratch / "guest.log"
            raw = log.read_bytes() if log.exists() else b""
            match = re.search(rb"(?m)^PAOS450 ([A-Z]+)([^\n]*)\n", raw[cursor:])
            if match:
                cursor += match.end()
                live._require(match[1].decode() == label, "unexpected event before " + label)
                return match[2]
            live._require(proc.poll() is None and time.monotonic() < deadline, "missing " + label)
            time.sleep(0.1)

    line = marker("READY", 300)
    live._require(re.search(rb"\bhistory=" + str(history).encode() + rb"\b", line),
                  "wrong history count")
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(10)
        client.connect(str(scratch / "check.sock"))
        with client.makefile("rwb") as stream:
            live._require("QMP" in json.loads(stream.readline(65536)), "missing QMP")
            command(stream, "qmp_capabilities")

            def capture(name):
                time.sleep(0.5)
                command(stream, "screendump", filename=name)
                return frame(scratch / name)

            ready = capture("ready.ppm")
            for key, event in (("r", "DENIED"), ("g", "GRANTED"), ("r", "DONE"),
                               ("v", "REVOKED"), ("q", "EXIT")):
                command(stream, "send-key", keys=[dict(type="qcode", data=key)])
                marker(event)
                time.sleep(0.2)
                if event == "DONE":
                    done = capture("done.ppm")
                    live._require(done != ready, "unchanged desktop")
            return dict(history=history, ready=ready, done=done, path=str(scratch))


def clean_exit(scratch):
    lines = (scratch / "guest.log").read_bytes().splitlines()
    live._require(bool(lines) and lines[-1] == b"PAOS EXIT native 0",
                  "guest did not confirm clean shutdown")


def boot(bundle, session, persistent, check, history):
    scratch = Path(tempfile.mkdtemp(prefix="native-", dir=session))
    print(scratch, file=sys.stderr, flush=True)
    args = machine(bundle, session, scratch, persistent, check)
    with (scratch / "qemu.log").open("wb") as log:
        proc = subprocess.Popen(args, cwd=scratch, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=log)
        try:
            evidence = exercise(proc, scratch, history) if check else None
            live._require(proc.wait(timeout=60 if check else None) == 0, "QEMU failed")
            if check:
                clean_exit(scratch)
            return evidence
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            (scratch / "vars.fd").unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("session", type=Path)
    parser.add_argument("--persistent", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    live._require(os.name == "posix" and os.geteuid() != 0, "use an ordinary Linux account")
    bundle, session = args.bundle.resolve(strict=True), args.session.absolute()
    live.verify(bundle)
    with ExitStack() as stack:
        live._private(session, stack)
        if args.check and args.persistent:
            disk = session / "native.img"
            live._require(not disk.exists() and not disk.is_symlink(), "check requires fresh state")
        boots = [boot(bundle, session, args.persistent, args.check, 0)]
        if args.check:
            if args.persistent:
                boots.append(boot(bundle, session, True, True, 1))
            print(json.dumps(dict(boots=boots, boot_sha256=live._sha(bundle / "boot.img"))))


if __name__ == "__main__":
    main()
