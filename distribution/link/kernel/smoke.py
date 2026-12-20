"""Boot unconnected QEMU NICs on both kernels. No network backend or host disk.
两套内核均启用无后端的仿真网卡，不接网络或宿主磁盘。
"""

import argparse
from contextlib import ExitStack
import gzip
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, MIB, local, read, reap, require, sha
from distribution.pc.state_pack import write_newc
from distribution.triad.run import Serial, snapshot


HERE = Path(__file__).resolve().parent
TARGETS = {
    "x86": ("bzImage", "x86_64", "q35", "max", "ttyS0", "pci", "gcc"),
    "arm64": ("Image", "aarch64", "virt,secure=off", "cortex-a57", "ttyAMA0", "device",
              "aarch64-linux-gnu-gcc"),
}


def check_config(data, arch):
    configured = set()
    keys = set()
    for line in data.splitlines():
        match = re.match(rb"(?:# )?(CONFIG_\w+)(?:=| is not set$)", line)
        if match:
            key = match.group(1)
            require(key not in keys, "duplicate kernel option")
            keys.add(key)
            configured.add(line)
    for folder in (HERE.parents[1] / "triad/kernel", HERE):
        for part in ("common", arch):
            fragment = (folder / f"{part}.config").read_bytes()
            require(set(fragment.splitlines()) <= configured, "missing kernel option")


def probe(root, cc):
    binary = root / "init"
    subprocess.run([cc, "-static", "-O2", "-s", "-Wall", "-Wextra", "-Werror",
                    "-D_FORTIFY_SOURCE=2", HERE / "probe.c", "-o", binary],
                   check=True, timeout=90)
    archive = root / "probe.gz"
    with archive.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as stream:
            write_newc(stream, {"dev": (stat.S_IFDIR | 0o755, b""),
                                "init": (stat.S_IFREG | 0o755, read(binary, 2 * MIB))})
    return archive


def command(arch, kernel, initrd, disk, with_nic):
    _, target, board, cpu, console, bus, _ = TARGETS[arch]
    cmd = [f"qemu-system-{target}", "-machine", board, "-cpu", cpu, "-accel", "tcg",
           "-no-user-config", "-nodefaults", "-no-reboot", "-smp", "1", "-m", "256",
           "-nic", "none", "-monitor", "none", "-display", "none", "-serial", "stdio",
           "-serial", "null", "-rtc", "base=utc",
           "-kernel", f"/proc/self/fd/{kernel}", "-initrd", initrd,
           "-append", f"console={console},115200 quiet rdinit=/init",
           "-device", f"virtio-rng-{bus}",
           "-drive", f"if=none,id=scratch,format=raw,file=/proc/self/fd/{disk}",
           "-device", f"virtio-blk-{bus},drive=scratch"]
    if with_nic:
        model = "virtio-net-pci,romfile=" if bus == "pci" else "virtio-net-device"
        cmd.extend(["-device", model])
    return cmd


def check_target(out, arch):
    name, *_, cc = TARGETS[arch]
    check_config(read(out / f"{arch}.config", MIB), arch)
    digest = sha(read(out / name, 64 * MIB))
    trace = []
    with TemporaryDirectory() as scratch, ExitStack() as stack:
        initrd = probe(Path(scratch), cc)
        kernel = snapshot(stack, out / name, local(out / name), digest)
        disk = stack.enter_context(os.fdopen(os.memfd_create("paos-link-disk"), "w+b"))
        disk.truncate(MIB)
        for with_nic in (False, True):
            with ExitStack() as guest:
                cmd = command(arch, kernel, initrd, disk.fileno(), with_nic)
                proc = subprocess.Popen(cmd, cwd="/", stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        env={"PATH": os.defpath, "LC_ALL": "C"},
                                        pass_fds=(kernel, disk.fileno()), bufsize=0)
                guest.callback(proc.stdout.close)
                guest.callback(reap, proc)
                uart = Serial(arch, proc, trace)
                uart.expect("LINK READY", boot=True)
                uart.expect("LINK eth0 RTC RNG vda UART2" if with_nic else "LINK NO NIC")
                uart.quiet()
    return {"kernel_sha256": digest, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    try:
        require(sys.platform == "linux" and os.geteuid() != 0, "requires non-root Linux")
        results = {arch: check_target(args.out.absolute(), arch) for arch in TARGETS}
    except Failure as error:
        print(f"FAIL kernel probe ({error})", file=sys.stderr)
        return 1
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"FAIL kernel probe ({type(error).__name__})", file=sys.stderr)
        return 1
    print(json.dumps(dict(boots=4, elapsed_ms=int(1000 * (time.monotonic() - start)),
                          targets=results), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
