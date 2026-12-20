"""Two isolated QEMU boots. / 两次隔离仿真启动，只记录类别。"""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, local, reap, remaining, require
from distribution.pc import boot_test as boot
from distribution.triad.run import snapshot


def expected(with_nvme):
    return dict(efi64=1, fb=1, display=1, xhci=1, ahci=1, nvme=int(with_nvme),
                storage=1, keyboard=1, input=1, tty=1)


def check(data, with_nvme):
    fields = expected(with_nvme)
    record = ("PAOS_PROBE_1 " + " ".join(f"{k}={v}" for k, v in fields.items())).encode()
    prior, sep, tail = data.partition(b"PAOS_PROBE_")
    require(sep and (not prior or prior.endswith(b"\n")), "bad report boundary")
    require(sep + tail == record + b"\n", "unexpected hardware report")
    return fields


def screen(frame, with_nvme):
    # Check a cyan heading plus exactly one green band per detected category.
    # 青色标题和每个已确认类别的绿色标记应与串口报告对应。
    w, h = frame.size
    require(w >= 480 and h >= 240, "undersized console")
    green = []
    cyan = 0
    for y in range(min(450, h)):
        row = list(frame.crop((0, y, min(640, w), y + 1)).getdata())
        if y < 40:
            cyan += sum(g > 150 and b > 150 and r < 115 for r, g, b in row)
        green.append(sum(g > 100 and b < 100 and r < 100 for r, g, b in row) >= 2)
    count = sum(cur and not prev for prev, cur in zip([False] + green, green))
    require(cyan >= 40 and count == 8 + int(with_nvme), "screen and UART counts disagree")


def exercise(image, pin, evidence, with_nvme):
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory())).resolve()
        disk = snapshot(stack, image, 192 * boot.LIMIT, pin)
        (work / "vars.fd").write_bytes(boot.VARS.read_bytes())
        vm = boot.VM(None, evidence)
        vm.tmp = work
        args = boot.command(None, None, work)
        args += ["-no-user-config", "-cpu", "max",
                 "-drive", f"if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/{disk}",
                 "-device", "usb-storage,bus=xhci.0,id=live,drive=usb,removable=on,bootindex=1"]
        if with_nvme:
            # Only a controller, no namespace. / 仅模拟控制器，不挂命名空间。
            args += ["-device", "nvme,serial=PAOSLAB"]
        p = subprocess.Popen(args, cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
                             pass_fds=(disk,), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stack.callback(reap, p)
        deadline = time.monotonic() + 180
        while True:
            require(p.poll() is None, "emulator stopped")
            data = vm.raw_serial()
            if b"PAOS_PROBE_" in data and data.endswith(b"\n"):
                break
            time.sleep(min(remaining(deadline), .15))
        fields = check(data, with_nvme)
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        shot = vm.shot("nvme" if with_nvme else "standard")
        screen(shot, with_nvme)
        check(vm.raw_serial(), with_nvme)
        return fields


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    ap.add_argument("evidence", type=Path)
    ap.add_argument("--sha256", required=True)
    args = ap.parse_args()
    try:
        require(os.geteuid() != 0, "use an ordinary account")
        image = args.image.absolute()
        evidence = args.evidence.absolute()
        local(evidence.parent, directory=True)
        evidence.mkdir(mode=0o700)
        boots = [exercise(image, args.sha256, evidence, n) for n in (False, True)]
        report = dict(schema="paos.probe.v1", boots=boots, sha256=args.sha256,
                      physical_evidence="not_run", activation_allowed=False)
        print(json.dumps(report, sort_keys=True))
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, Failure) else "probe failed") from None


if __name__ == "__main__":
    main()
