"""One QEMU guest from a complete private build. / 从完整私有构建单独启动一台虚拟机。

Non-root Linux, stable absolute bundle path, independently retained manifest pin.
Linux 普通用户，使用静止构建目录的绝对路径和独立留存的清单摘要。

python3 -B -m distribution.unified.profile_smoke "$bundle" "$pin" edge --approve
python3 -B -m distribution.unified.profile_smoke "$bundle" "$pin" micro --approve

Edge stops at the UART wait after fresh Core startup. It needs Micro for peer service.
Micro negotiates v3 over an isolated socket and stops without a display action.
Edge 在新卷启动 Core 后到达串口等待点即停止，提供协作服务仍需 Micro。
Micro 通过隔离套接字协商 v3，核验初始健康状态后停止，不执行显示动作。
"""
import argparse
from contextlib import ExitStack, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile
import time

from ..fabric.evidence import _USB
from . import pc_preflight

ARTIFACTS = {"edge": "edge/paos-live-x86_64.img", "micro": "micro/indicator.elf"}


def _check(condition):
    if not condition:
        raise ValueError("invalid profile evidence")


def _stage(stage, line):
    if "BdsDxe: starting Boot" in line:
        _check(stage == 0 and _USB.fullmatch(line))
    elif line.startswith("PAOS INIT"):
        _check(stage == 1 and line == "PAOS INIT edge 10.77.0.13")
    elif line.startswith("RESIDENT EDGE"):
        _check(stage == 2 and re.fullmatch(r"RESIDENT EDGE 1 [0-9a-f]{16} 1 0", line))
    elif line == "FABRIC UART ready":
        _check(stage == 3)
    else:
        _check(not line.startswith(("RESIDENT ", "UNIFIED ", "PAOS ", "FABRIC ")))
        return stage
    return stage + 1


def _observe(proc, deadline):
    stage = size = 0
    buffer = b""
    while stage < 4:
        left = deadline - time.monotonic()
        _check(left > 0 and select.select([proc.stdout], [], [], left)[0])
        chunk = os.read(proc.stdout.fileno(), 8192)
        size += len(chunk)
        _check(chunk and size <= 1 << 20)
        *lines, buffer = (buffer + chunk).split(b"\n")
        for line in lines:
            stage = _stage(stage, line.rstrip(b"\r").decode("ascii", "replace"))
    _check(proc.poll() is None and time.monotonic() < deadline)


def _edge(image, digest):
    from . import run, provision, lifetime
    lab = run.lab
    fabric = lab.fabric
    with ExitStack() as stack:
        usb = lab.snapshot(stack, image, 192 * run.MIB, digest)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=Path("/dev/shm").resolve(strict=True))))
        window = provision.LaunchWindow("once")
        disks = root / "volumes"
        pins = provision.create(disks, window=window)
        volumes = stack.enter_context(provision.open_pair(disks, pins, fresh=True, window=window))
        state = volumes["edge"]
        (root / "vars.fd").write_bytes((fabric.OVMF / "OVMF_VARS_4M.fd").read_bytes())
        _, wire = fabric.pair(stack)
        _, uart = fabric.pair(stack)
        host, qmp = fabric.pair(stack)
        args = fabric.command("edge", usb, [wire.fileno()], qmp.fileno(), uart.fileno())
        fds = [usb, wire.fileno(), qmp.fileno(), uart.fileno(), state]
        window.recheck()
        deadline = time.monotonic() + lifetime.STARTUP_SECONDS
        proc = fabric.launch(stack, run.native_args(args, "edge") + lab.storage(state), root, fds)
        for guest in (wire, uart, qmp):
            guest.close()
        fabric.Control(stack, host, deadline=deadline)
        _observe(proc, deadline)
    return "uefi-usb-core-uart-wait"


def _micro(image, digest):
    from ..fabric import run as fabric
    from .indicator import Indicator
    data = fabric.firmware(image)
    _check(sha256(data).hexdigest() == digest)
    with ExitStack() as stack:
        elf = stack.enter_context(os.fdopen(os.memfd_create("indicator"), "w+b"))
        elf.write(data)
        elf.seek(0)
        host, guest = fabric.pair(stack)
        args = ["qemu-system-arm", *fabric.COMMON, "-machine", "mps2-an385", "-cpu", "cortex-m3",
                "-nic", "none", "-semihosting-config", "enable=off", *fabric.uart(guest.fileno()),
                "-kernel", f"/proc/self/fd/{elf.fileno()}"]
        fabric.launch(stack, args, "/", [guest.fileno(), elf.fileno()])
        guest.close()
        node = Indicator()
        # Only the private socket, never a device. / 仅接入私有套接字，不打开设备。
        node._fd = host.detach()
        with redirect_stdout(StringIO()), node:
            _check(node.usable)
    return "v3-caps-blank-health-bye"


def probe(bundle, pin, profile, *, approve=False):
    _check(approve is True and profile in ARTIFACTS and sys.platform == "linux" and os.geteuid() != 0)
    _check(bundle.is_absolute() and bundle.resolve() == bundle)
    _check(pc_preflight.verify_complete(bundle, pin) == pin)
    raw = (bundle / "manifest.json").read_bytes()
    _check(sha256(raw).hexdigest() == pin)
    key = ARTIFACTS[profile]
    digest = json.loads(raw)["artifacts"][key]["sha256"]
    checkpoint = (_edge if profile == "edge" else _micro)(bundle / key, digest)
    return dict(profile=profile, manifest_sha256=pin, artifact_sha256=digest, checkpoint=checkpoint,
                qemu_guests=1, physical_evidence="not_run", peer_service="not_tested")


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("pin")
    parser.add_argument("profile", choices=ARTIFACTS)
    parser.add_argument("--approve", action="store_true", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(probe(**vars(args)), sort_keys=True))
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, subprocess.SubprocessError):
        parser.exit(1, "Profile startup not verified / 未核实规格启动\n")


if __name__ == "__main__":
    main()
