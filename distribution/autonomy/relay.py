"""Isolated UART crash lab. Never log signed payloads.
隔离串口断电实验。禁止记录签名载荷。
"""
import argparse
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
from tempfile import TemporaryFile
import time

from ..triad import run


def inputs(stack, folder):
    """Only fresh, private lab builds. / 仅供本地私有临时构建。"""
    run.local(folder, directory=True)
    info = folder.stat()
    run.require(info.st_uid == os.getuid() and not info.st_mode & 0o077, "expected private build")
    images = {}
    for name, limit in run.LIMIT.items():
        path = folder / name
        size = run.local(path)
        run.require(size <= limit, "oversized image")
        if name == "micro.elf":
            images[name] = run.firmware(path)
        else:
            images[name] = run.snapshot(stack, path, size)
    path = folder / "state.raw"
    run.require(run.local(path) == run.MIB, "invalid state disk size")
    return images, run.snapshot(stack, path, run.MIB)


@contextmanager
def branch(source, *, corrupt=False):
    """Clone only a stopped guest's disk. / 只复制来宾停机后的磁盘。"""
    with TemporaryFile() as disk:
        data = os.pread(source, run.MIB, 0)
        run.require(len(data) == run.MIB, "incomplete disk")
        if corrupt:
            data = bytes([data[0] ^ 1]) + data[1:]
        run.require(disk.write(data) == run.MIB, "disk copy failed")
        disk.flush()
        os.fsync(disk.fileno())
        yield disk.fileno()


def edge_guest(images, disk, expired):
    kernel, initrd = images["Image"], images["edge.cpio.gz"]
    epoch = int(time.time()) + (86400 if expired else 0)
    cmd = [
        "qemu-system-aarch64", "-machine", "virt", "-cpu", "cortex-a57", "-m", "256",
        "-no-user-config", "-nodefaults", "-no-reboot", "-accel", "tcg", "-smp", "1",
        "-nic", "none", "-display", "none", "-monitor", "none", "-serial", "stdio",
        "-device", "virtio-rng-device",
        "-drive", f"if=none,format=raw,cache=writethrough,file=/proc/self/fd/{disk},id=state",
        "-device", "virtio-blk-device,drive=state,serial=PAOS-LAB-80",
        "-kernel", f"/proc/self/fd/{kernel}", "-initrd", f"/proc/self/fd/{initrd}",
        "-append", f"console=ttyAMA0,115200 quiet rdinit=/init paos.epoch={epoch}",
    ]
    return subprocess.Popen(cmd, cwd="/", env={"PATH": os.defpath, "LC_ALL": "C"},
                            pass_fds=(kernel, initrd, disk), stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)


class Port(run.Serial):
    """Forward signed frames as opaque bytes. / 只原样转发签名帧。"""
    def envelope(self, op):
        deadline = time.monotonic() + 30
        while b"\n" not in self.pending:
            run.require(len(self.pending) < 512, self.role + " oversized envelope")
            chunk = self.read(deadline)
            run.require(chunk, self.role + " truncated envelope")
            self.pending += chunk
        frame, self.pending = self.pending.split(b"\n", 1)
        run.require(re.fullmatch(op.encode("ascii") + rb" [ -~]{1,500}", frame),
                    self.role + " expected " + op)
        self.trace.append(f"{self.role}> {op}")
        return frame + b"\n"

    def forward(self, frame, *, tamper=False):
        op = frame.partition(b" ")[0].decode("ascii")
        run.require(op in ("DELEGATE", "ACCEPT", "RESULT", "FETCH")
                    and re.fullmatch(rb"[ -~]{1,511}\n", frame), "invalid envelope")
        self.quiet()
        if tamper:
            frame = frame[:-2] + (b"1\n" if frame[-2:-1] == b"0" else b"0\n")
        run.require(select.select([], [self.proc.stdin], [], 5)[1]
                    and os.write(self.proc.stdin.fileno(), frame) == len(frame), "UART write failed")
        self.trace.append(f"{self.role}< {op}" + (" altered" if tamper else ""))

    def cut(self):
        self.quiet()
        self.proc.kill()
        run.require(self.proc.wait(timeout=10) == -signal.SIGKILL, "missed cut")
        run.require(not self.read(time.monotonic() + 5), "unexpected output during cut")
        self.trace.append("edge killed")


def exercise(images, initial):
    trace = []
    boots = dict.fromkeys(run.READY, 0)

    @contextmanager
    def boot(role, disk=None, expected=None, *, expired=False):
        with ExitStack() as stack:
            proc = (edge_guest(images, disk, expired) if role == "edge"
                    else run.launch(stack, role, images))
            stack.callback(proc.stdin.close)
            stack.callback(proc.stdout.close)
            stack.callback(run.reap, proc)
            uart = Port(role, proc, trace)
            uart.expect(expected or run.READY[role], boot=True)
            boots[role] += 1
            yield uart

    def blocked(disk, reason, *, expired=False):
        trace.append(reason)
        with boot("edge", disk, "EDGE BLOCKED", expired=expired) as edge:
            run.require(not select.select([edge.proc.stdout], [], [], .25)[0],
                        "activity after block")
            edge.quiet()

    def actuate(disk, *, lose_ack):
        with boot("edge", disk, "EDGE RESUMED") as edge, boot("micro") as micro:
            micro.send(edge.expect("POLL 1"))
            edge.send(micro.expect("LUX 1 12"))
            micro.send(edge.expect("SET 1 ON"))
            ack = micro.expect("ACK 1 ON")
            if lose_ack:
                trace.append("ACK withheld")
            else:
                edge.send(ack)
                edge.expect("STORED 1")
            edge.cut()
            micro.quiet()

    with branch(initial) as state:
        with boot("edge", state) as edge, boot("full") as full:
            full.send(b"START\n")
            grant = full.envelope("DELEGATE")
            edge.forward(grant, tamper=True)
            edge.expect("DENY")
            edge.forward(grant)
            full.forward(edge.envelope("ACCEPT"))
            full.expect("FULL OFFLINE")
            full.exited()
            edge.expect("POLL 1")  # Never delivered before this cut. / 断电前不交付。
            edge.cut()

        # Independent fault branches, each from the same stopped ACCEPTED checkpoint.
        # 独立故障分支均取自同一个已停机的 ACCEPTED 检查点。
        with branch(state, corrupt=True) as corrupt:
            blocked(corrupt, "corrupt journal")
        with branch(state) as expired:
            blocked(expired, "expired delegation", expired=True)
        with branch(state) as uncertain:
            trace.append("lost acknowledgment branch")
            actuate(uncertain, lose_ack=True)
            blocked(uncertain, "uncertain action")

        trace.append("completion branch")
        actuate(state, lose_ack=False)
        # Verify that Full checks signed results, using a separate copy and cold boot.
        # 另启独立副本，核实 Full 拒收损坏的签名回执。
        with branch(state) as clone, boot("edge", clone, "EDGE STORED") as edge:
            with boot("full") as full:
                full.send(b"RESUME\n")
                edge.forward(full.envelope("FETCH"))
                full.forward(edge.envelope("RESULT"), tamper=True)
                full.expect("DENY")
                full.exited()
                edge.quiet()
        with boot("edge", state, "EDGE STORED") as edge:
            edge.forward(grant)
            edge.expect("DENY")
            with boot("full") as full:
                full.send(b"RESUME\n")
                query = full.envelope("FETCH")
                edge.forward(query, tamper=True)
                edge.expect("DENY")
                edge.forward(query)
                full.forward(edge.envelope("RESULT"))
                full.expect(run.DONE)
                full.exited()
                edge.quiet()

    return {"schema": "paos.autonomy.v1", "boots": boots, "trace": trace, "result": run.DONE}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    try:
        run.require(sys.platform == "linux" and os.geteuid() != 0, "use non-root Linux")
        with ExitStack() as stack:
            report = exercise(*inputs(stack, args.out.absolute()))
        report["elapsed_ms"] = int((time.monotonic() - start) * 1000)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("FAIL autonomy", exc if isinstance(exc, run.Failure) else type(exc).__name__,
              file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
