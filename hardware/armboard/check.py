"""Boot the Pi 3B probe and the existing Edge runtime separately, QEMU only.
仅在 QEMU 上分别启动 Pi 3B 诊断程序和现有 Edge 运行时。
"""

import argparse
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

from distribution.constellation.inventory import archive
from distribution.constellation.machines import Failure, MIB, local, read, reap, require, sha
from distribution.triad.run import Serial, snapshot


HERE = Path(__file__).resolve().parent
FILES = {
    "boot/cmdline.txt": 256, "boot/config.txt": 1024,
    "boot/kernel8.img": 64 * MIB, "boot/paos-pi3b.dtb": MIB,
    "boot/probe.gz": 2 * MIB, "kernel.config": MIB, "lab/edge.cpio.gz": 2 * MIB,
}


def verify(out, pin):
    """Validate the exact offline handoff before boot. / 启动前核对离线交付物。"""
    for folder in ("", "boot", "lab"):
        path = out / folder
        local(path, directory=True)
        expected = ({"boot", "lab", "kernel.config", "SHA256SUMS"} if not folder else
                    {Path(name).name for name in FILES if name.startswith(folder + "/")})
        with os.scandir(path) as items:
            for item in items:
                require(item.name in expected, "extra file")
                expected.remove(item.name)
        require(not expected, "missing file")
    record = read(out / "SHA256SUMS", 1024)
    require(sha(record) == pin, "wrong manifest digest")
    hashes = {name: sha(read(out / name, limit)) for name, limit in FILES.items()}
    require(record == "".join(f"{digest}  {name}\n" for name, digest in hashes.items()).encode(),
            "board files changed")
    for name in ("cmdline.txt", "config.txt"):
        require(hashes["boot/" + name] == sha((HERE / name).read_bytes()), "boot settings changed")
    kernel = read(out / "boot/kernel8.img", 64 * MIB)
    require(kernel[56:60] == b"ARM\x64", "not an ARM64 kernel")
    dtb = read(out / "boot/paos-pi3b.dtb", MIB)
    require(dtb[:4] == bytes.fromhex("d00dfeed") and int.from_bytes(dtb[4:8], "big") == len(dtb)
            and b"raspberrypi,3-model-b\0brcm,bcm2837\0" in dtb, "wrong device tree")
    for name, dirs in (("boot/probe.gz", {"dev", "sys"}), ("lab/edge.cpio.gz", {"dev"})):
        files = archive(read(out / name, 2 * MIB))
        require(set(files) == dirs | {"init"} and all(
            files[key] == (stat.S_IFDIR | 0o755, b"") for key in dirs), "wrong initramfs layout")
        mode, binary = files["init"]
        require(mode == stat.S_IFREG | 0o755 and binary[:7] == b"\x7fELF\x02\x01\x01"
                and binary[18:20] == b"\xb7\0", "wrong PID 1")
    config = set(read(out / "kernel.config", MIB).splitlines())
    require(set((HERE / "pi3b.config").read_bytes().splitlines()) <= config, "board options missing")
    return hashes


@contextmanager
def guest(out, hashes, probe, trace):
    with ExitStack() as stack:
        descriptors = []

        def image(name):
            path = out / name
            fd = snapshot(stack, path, local(path), hashes[name])
            descriptors.append(fd)
            return f"/proc/self/fd/{fd}"

        # Ephemeral, zero-filled card with no backing device. / 无后备设备的临时空卡。
        card = stack.enter_context(os.fdopen(os.memfd_create("pi3b-sd"), "w+b"))
        card.truncate(64 * MIB)
        descriptors.append(card.fileno())
        args = ["qemu-system-aarch64", "-machine", "raspi3b", "-accel", "tcg",
                "-no-user-config", "-nodefaults", "-no-reboot", "-nic", "none",
                "-display", "none", "-monitor", "none", "-serial", "stdio",
                "-drive", f"if=sd,format=raw,file=/proc/self/fd/{card.fileno()}",
                "-kernel", image("boot/kernel8.img"), "-dtb", image("boot/paos-pi3b.dtb"),
                "-initrd", image("boot/probe.gz" if probe else "lab/edge.cpio.gz"),
                "-append", (HERE / "cmdline.txt").read_text(encoding="ascii").strip()]
        proc = subprocess.Popen(args, cwd="/", pass_fds=tuple(descriptors),
                                env={"PATH": os.defpath, "LC_ALL": "C"},
                                bufsize=0, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
        stack.callback(proc.stdin.close)
        stack.callback(proc.stdout.close)
        stack.callback(reap, proc)
        yield Serial("probe" if probe else "edge", proc, trace)


def exercise(out, pin):
    require(sys.platform == "linux" and os.geteuid() != 0, "requires non-root Linux")
    start = time.monotonic()
    hashes = verify(out, pin)
    trace = []
    with guest(out, hashes, True, trace) as uart:
        uart.expect("PAOS BOARD pi3b ttyAMA0", boot=True)
        uart.expect("PAOS MMC seen")
        uart.expect("PAOS PROBE DONE")
        uart.quiet()
    with guest(out, hashes, False, trace) as uart:
        uart.expect("EDGE READY", boot=True)
        uart.send(b"FETCH 1\n")
        uart.expect("DENY")
        uart.send(b"DELEGATE 1 30\n")
        uart.expect("ACCEPT 1")
        uart.expect("POLL 1")
        uart.send(b"LUX 1 29\n")
        uart.expect("SET 1 ON")
        uart.send(b"ACK 2 ON\n")
        uart.expect("DENY")
        uart.send(b"ACK 1 ON\n")
        uart.expect("STORED 1")
        for _ in range(2):
            uart.send(b"FETCH 1\n")
            uart.expect("RESULT 1 29 ON")
        uart.quiet()
    return dict(schema="paos.pi3b.v1", board="qemu-raspi3b", boots=2, trace=trace,
                sha256=hashes, manifest_sha256=pin, physical_evidence="not_run",
                activation_allowed=False, elapsed_ms=int((time.monotonic() - start) * 1000))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        report = exercise(args.out.absolute(), args.sha256)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print("FAIL pi3b", exc if isinstance(exc, Failure) else type(exc).__name__, file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
