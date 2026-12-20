"""Relay a single local UART exercise. / 只转发一次隔离串口演示。"""
import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import time

from ..constellation.machines import Failure, MIB, local, reap, remaining, require
from ..indicator.link import _boot, firmware


READY = {"full": "FULL READY", "edge": "EDGE READY", "micro": "MICRO READY lux.read lamp.set"}
LIMIT = {"full.img": 192 * MIB, "Image": 128 * MIB, "edge.cpio.gz": 64 * MIB, "micro.elf": MIB}
OVMF = Path("/usr/share/OVMF")
DONE = "FULL DONE 1 12 ON"


def snapshot(stack, source, size, expected=None):
    """Pass only private copies to QEMU. / 仿真只使用私有副本。"""
    require(0 < size <= 192 * MIB and local(source) == size, "invalid artifact size")
    image = stack.enter_context(os.fdopen(os.memfd_create("paos-triad"), "w+b"))
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        left = size
        while left:
            part = stream.read(min(MIB, left))
            require(part, "short artifact")
            digest.update(part)
            image.write(part)
            left -= len(part)
        require(not stream.read(1), "oversized artifact")
    require(expected is None or digest.hexdigest() == expected, "artifact changed")
    image.seek(0)
    return image.fileno()


def inputs(stack, out, pin):
    from .build import verify

    digest = verify(out, profile="all", expected_sha256=pin)
    with (out / "manifest.json").open("rb") as stream:
        raw = stream.read(MIB + 1)
    require(len(raw) <= MIB and hashlib.sha256(raw).hexdigest() == digest, "manifest changed")
    entries = json.loads(raw)["artifacts"]
    images, hashes = {}, {}
    for name, limit in LIMIT.items():
        entry = entries[name]
        require(entry["bytes"] <= limit, "excessive artifact")
        path = out / name
        hashes[name] = entry["sha256"]
        if name == "micro.elf":
            images[name] = firmware(path)
            require(hashlib.sha256(images[name]).hexdigest() == hashes[name], "ELF changed")
        else:
            images[name] = snapshot(stack, path, entry["bytes"], hashes[name])
    return images, {"manifest_sha256": digest, "sha256": hashes}


def firmware_pair():
    """Only matching distribution firmware pairs. / 仅使用发行包的配套固件。"""
    for suffix in ("_4M", ""):
        code = OVMF / f"OVMF_CODE{suffix}.fd"
        seed = OVMF / f"OVMF_VARS{suffix}.fd"
        if code.is_file() and seed.is_file():
            return code, seed.resolve(strict=True)
    raise Failure("missing OVMF code and variables")


def launch(stack, role, images):
    if role == "micro":
        return _boot(images["micro.elf"])
    flags = ["-no-user-config", "-nodefaults", "-no-reboot", "-accel", "tcg", "-smp", "1",
             "-nic", "none", "-display", "none", "-monitor", "none", "-serial", "stdio"]
    if role == "full":
        code, seed = firmware_pair()
        variables = snapshot(stack, seed, local(seed))
        disk = images["full.img"]
        fds = (disk, variables)
        cmd = ["qemu-system-x86_64", "-machine", "q35", "-cpu", "max", "-m", "512", *flags,
               "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={code}",
               "-drive", f"if=pflash,unit=1,format=raw,file=/proc/self/fd/{variables}",
               "-device", "qemu-xhci,id=usb",
               "-drive", f"if=none,id=live,format=raw,readonly=on,file=/proc/self/fd/{disk}",
               "-device", "usb-storage,bus=usb.0,drive=live,bootindex=1,removable=on"]
    else:
        kernel, initrd = images["Image"], images["edge.cpio.gz"]
        fds = (kernel, initrd)
        cmd = ["qemu-system-aarch64", "-machine", "virt", "-cpu", "cortex-a57", "-m", "256",
               *flags, "-kernel", f"/proc/self/fd/{kernel}", "-initrd", f"/proc/self/fd/{initrd}",
               "-append", "console=ttyAMA0,115200 quiet rdinit=/init"]
    return subprocess.Popen(cmd, cwd="/", env={"PATH": os.defpath, "LC_ALL": "C"}, pass_fds=fds,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            bufsize=0)


class Serial:
    """One pipe pair per process. / 每个进程一对独立管道。"""
    def __init__(self, role, proc, trace):
        self.role, self.proc, self.trace = role, proc, trace
        self.pending = b""

    def read(self, deadline):
        if not select.select([self.proc.stdout], [], [], remaining(deadline))[0]:
            raise Failure(self.role + " timeout")
        return os.read(self.proc.stdout.fileno(), 4096)

    def expect(self, expected, *, boot=False):
        deadline = time.monotonic() + (180 if boot else 30)
        budget = MIB if boot else 128
        while True:
            while b"\n" not in self.pending:
                require(len(self.pending) < min(budget, 16384), self.role + " excessive output")
                part = self.read(deadline)
                require(part, self.role + " early exit")
                self.pending += part
            frame, self.pending = self.pending.split(b"\n", 1)
            budget -= len(frame) + 1
            require(budget >= 0, self.role + " excessive output")
            if frame == expected.encode("ascii"):
                self.trace.append(f"{self.role}> {expected}")
                return frame + b"\n"
            # Firmware and Linux may write before READY only.
            # 仅在就绪前允许引导器和内核的非协议输出。
            if (not boot or self.role == "micro"
                    or frame.startswith((b"FULL", b"EDGE", b"MICRO", b"DENY", b"DELEGATE",
                                         b"ACCEPT", b"POLL", b"LUX", b"SET", b"ACK",
                                         b"STORED", b"FETCH", b"RESULT"))):
                raise Failure(self.role + " expected " + expected)

    def quiet(self):
        require(not self.pending and self.proc.poll() is None
                and not select.select([self.proc.stdout], [], [], 0)[0],
                self.role + " unexpected output or exit")

    def send(self, data):
        require(re.fullmatch(rb"[ -~]{1,63}\n", data), "invalid UART delivery")
        self.quiet()
        require(select.select([], [self.proc.stdin], [], 5)[1]
                and os.write(self.proc.stdin.fileno(), data) == len(data), "UART write failed")
        self.trace.append(f"{self.role}< {data[:-1].decode('ascii')}")

    def exited(self):
        # A marker alone cannot begin the offline leg.
        # 仅收到标记不足以证明 Full 已退出。
        deadline = time.monotonic() + 30
        tail = self.pending
        while part := self.read(deadline):
            tail += part
            require(len(tail) <= 256, "excessive shutdown output")
        require(re.fullmatch(rb"(?:\[[ 0-9.]+\] )?reboot: Power down\r?\n", tail),
                "unexpected shutdown output")
        require(self.proc.wait(timeout=remaining(deadline)) == 0, "Full failed to exit cleanly")
        self.trace.append("full exited 0")


def exercise(images, report):
    trace = report["trace"] = []
    boots = report["boots"] = dict.fromkeys(READY, 0)

    @contextmanager
    def boot(role):
        with ExitStack() as stack:
            proc = launch(stack, role, images)
            stack.callback(proc.stdin.close)
            stack.callback(proc.stdout.close)
            stack.callback(reap, proc)
            uart = Serial(role, proc, trace)
            uart.expect(READY[role], boot=True)
            boots[role] += 1
            yield uart

    # Reject out-of-scope requests on separate cold boots.
    # 使用单独冷启动的三个来宾执行拒绝测试。
    for role, bad in (("full", b"START 2\n"), ("edge", b"FETCH 1\n"), ("micro", b"SET 1 ON\n")):
        with boot(role) as guest:
            guest.send(bad)
            guest.expect("DENY")
            if role == "full":
                guest.exited()
            else:
                guest.quiet()

    with boot("edge") as edge, boot("micro") as micro:
        with boot("full") as full:
            full.send(b"START\n")
            edge.send(full.expect("DELEGATE 1 30"))
            full.send(edge.expect("ACCEPT 1"))
            full.expect("FULL OFFLINE")
            full.exited()

        micro.send(edge.expect("POLL 1"))
        edge.send(micro.expect("LUX 1 12"))
        micro.send(edge.expect("SET 1 ON"))
        edge.send(micro.expect("ACK 1 ON"))
        edge.expect("STORED 1")
        edge.quiet()
        micro.quiet()
        report["offline"] = True

        with boot("full") as full:
            full.send(b"RESUME\n")
            edge.send(full.expect("FETCH 1"))
            full.send(edge.expect("RESULT 1 12 ON"))
            full.expect(DONE)
            full.exited()
            edge.quiet()
            micro.quiet()
    report["result"] = DONE


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--sha256", help="Expected manifest digest / 预期清单摘要")
    args = parser.parse_args()
    start = time.monotonic()
    try:
        require(sys.platform == "linux" and os.geteuid() != 0, "use a non-root Linux account")
        with ExitStack() as stack:
            images, report = inputs(stack, args.out.absolute(), args.sha256)
            exercise(images, report)
        report.update(schema="paos.triad.v1", elapsed_ms=int((time.monotonic() - start) * 1000))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("FAIL triad", exc if isinstance(exc, Failure) else type(exc).__name__, file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
