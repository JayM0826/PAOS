"""Exercise the candidate without attached hardware. / 在隔离虚拟机内验证候选镜像。"""
import argparse
from contextlib import ExitStack
import json
import mmap
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import time

from distribution.constellation.machines import Failure, local, reap, remaining, require
from distribution.pc import boot_test as boot, disk
from distribution.triad.run import snapshot


def screen(frame, keyboard):
    # The EFI console uses 8 x 16 cells in this QEMU fixture.
    # 本仿真固定使用 8 x 16 字符单元。
    w, h = frame.size
    require(w >= 480 and h >= 320, "undersized console")
    badge = frame.crop((172, 16, 310, 32))
    require(sum(r > 150 and g > 150 and b < 115 for r, g, b in badge.getdata()) > 80,
            "candidate badge missing")
    rows = []
    for i in range(9):
        status = frame.crop((280, 80 + i * 16, 320, 96 + i * 16))
        rows.append(sum(g > 100 and b < 100 and r < 100
                        for r, g, b in status.getdata()) > 15)
    require(rows == [True] * 5 + [False, True, keyboard, keyboard],
            "screen and UART disagree")


def check_mode(data):
    marker = b"set paos_mode=PAOS_BENCH_CANDIDATE\n"
    first = data.find(marker)
    second = data.find(marker, first + 1)
    require(first >= 0 and second >= 0 and data.find(marker, second + 1) < 0
            and data.find(b"PAOS_LAB") < 0, "wrong image mode")


def record(page):
    line = f"\nPAOS_BENCH_1 page={page} tty=1"
    if page in ("summary", "no_keys"):
        keys = int(page == "summary")
        line += (" efi64=1 fb=1 display=1 xhci=1 ahci=1 nvme=0"
                 f" storage=1 keyboard={keys} input={keys}")
    if page == "no_keys":
        line += " controls=0"
    return (line + "\n").encode("ascii")


def mismatch(pages, observed):
    # Never echo guest bytes. Return only known categories and a bounded page index.
    # 禁止回显来宾字节。仅返回预设类别和有界页号。
    step = len(pages)
    prefix = b"".join(map(record, pages[:-1]))
    if not observed.startswith(prefix):
        return f"observer history changed at step {step}"
    tail = observed[len(prefix):]
    for page in ("summary", "guide", "confirm", "stopped", "no_keys"):
        if tail.startswith(f"\nPAOS_BENCH_1 page={page} tty=".encode()):
            fields = tail.partition(b"tty=")[2]
            if fields.startswith(b"0"):
                return f"observer display failure at step {step}"
            if page == "no_keys" and pages[-1] == "summary":
                for stage in range(5):
                    if tail.endswith(f" controls={stage}\n".encode()):
                        return f"observer missing controls after stage {stage}"
            expected = record(page)
            for i, (a, b) in enumerate(zip(tail, expected)):
                if a != b:
                    return f"observer {page} field mismatch at step {step}, byte {i}"
            return f"unexpected observer page {page} at step {step}"
    return f"unexpected observer frame at step {step}"


def expect(vm, process, deadline, pages):
    target = b"".join(map(record, pages))
    while True:
        require(process.poll() is None, "emulator stopped")
        serial = vm.raw_serial()
        pos = serial.find(b"PAOS_")
        if pos >= 0:
            require(pos > 0 and serial[pos - 1] == 10, "bad record boundary")
            observed = serial[pos - 1:]
            if not target.startswith(observed):
                raise Failure(mismatch(pages, observed))
            if observed == target:
                return
        time.sleep(min(.1, remaining(deadline)))


def late_keyboard(vm, process, deadline):
    # Anchor to firmware progress, including builds with silent OVMF.
    # 以固件实际进度为准，兼容无启动串口输出的 OVMF。
    deadline = min(deadline, time.monotonic() + 45)
    while True:
        require(process.poll() is None, "emulator stopped before USB handoff")
        serial = vm.raw_serial()
        require(b"PAOS_" not in serial, "missed keyboard attach window")
        if b"BdsDxe: starting Boot" in serial:
            trigger = "after_ovmf_handoff"
            break
        stats = [s["stats"] for s in vm.qmp("query-blockstats") if s.get("device") == "usb"]
        require(len(stats) == 1 and stats[0]["wr_bytes"] == 0, "unexpected virtual media I/O")
        if stats[0]["rd_bytes"] >= 2 * boot.LIMIT:
            trigger = "after_usb_2mib"
            break
        time.sleep(min(.05, remaining(deadline)))
    time.sleep(2)
    require(b"PAOS_" not in vm.raw_serial(), "keyboard arrived after observation")
    vm.qmp("device_add", driver="usb-kbd", bus="xhci.0", id="keyboard")
    return trigger


def exercise(image, pin, evidence, keyboard, *, late=False):
    with ExitStack() as stack:
        work = Path(stack.enter_context(TemporaryDirectory())).resolve()
        fd = snapshot(stack, image, 192 * boot.LIMIT, pin)
        with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as data:
            check_mode(data)
        with os.fdopen(os.dup(fd), "rb") as stream:
            disk.verify_gpt(stream)
        os.lseek(fd, 0, os.SEEK_SET)
        (work / "vars.fd").write_bytes(boot.VARS.read_bytes())
        vm = boot.VM(None, evidence)
        vm.tmp = work
        args = boot.command(None, None, work)
        if not keyboard or late:
            index = args.index("usb-kbd,bus=xhci.0,id=keyboard")
            require(args[index - 1] == "-device", "keyboard command changed")
            del args[index - 1:index + 1]
        args += ["-no-user-config", "-cpu", "max",
                 "-drive", f"if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/{fd}",
                 "-device", "usb-storage,bus=xhci.0,id=live,drive=usb,removable=on,bootindex=1"]
        process = subprocess.Popen(args, cwd=work, env={"PATH": os.defpath, "LC_ALL": "C"},
                                   pass_fds=(fd,), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stack.callback(reap, process)
        deadline = time.monotonic() + 180
        pages = ["summary" if keyboard else "no_keys"]
        if late:
            while not (work / "qmp").exists():
                require(process.poll() is None, "emulator stopped before QMP")
                time.sleep(min(.05, remaining(deadline)))
        else:
            expect(vm, process, deadline, pages)
        vm.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        vm.sock.settimeout(10)
        vm.sock.connect(str(work / "qmp"))
        vm.channel = stack.enter_context(vm.sock.makefile("rb"))
        require("QMP" in vm._read(), "missing QMP greeting")
        vm.qmp("qmp_capabilities")
        if late:
            trigger = late_keyboard(vm, process, deadline)
            expect(vm, process, deadline, pages)
        previous = vm.shot(pages[0])
        screen(previous, keyboard)
        if keyboard:
            for key, page in (("h", "guide"), ("r", "summary"), ("q", "confirm"),
                              ("n", "summary"), ("q", "confirm"), ("y", "stopped")):
                vm.key(key)
                pages.append(page)
                expect(vm, process, deadline, pages)
                current = vm.shot(f"{len(pages)}-{page}")
                boot.changed(previous, current)
                if page == "summary":
                    screen(current, True)
                previous = current
            vm.key("r")
            time.sleep(.5)
        expect(vm, process, deadline, pages)
        stats = [s["stats"] for s in vm.qmp("query-blockstats") if s.get("device") == "usb"]
        require(len(stats) == 1 and stats[0]["rd_bytes"] > 0 and stats[0]["wr_bytes"] == 0,
                "unexpected virtual media I/O")
        result = dict(pages=pages, usb_write_bytes=stats[0]["wr_bytes"])
        if late:
            result["keyboard"] = trigger
        return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    ap.add_argument("evidence", type=Path)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--late-keyboard", action="store_true", help="also attach a keyboard during boot")
    args = ap.parse_args()
    try:
        require(os.geteuid() != 0, "use an ordinary account")
        evidence = args.evidence.absolute()
        local(evidence.parent, directory=True)
        evidence.mkdir(mode=0o700)
        boots = [exercise(args.image.absolute(), args.sha256, evidence, k) for k in (True, False)]
        if args.late_keyboard:
            late = evidence / "late"
            late.mkdir(mode=0o700)
            result = exercise(args.image.absolute(), args.sha256, late, True, late=True)
            boots.append(result)
        print(json.dumps(dict(schema="paos.bench.pc.v1", environment="qemu", boots=boots,
                              sha256=args.sha256, physical_evidence="not_run",
                              activation_allowed=False), sort_keys=True))
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, Failure) else "bench test failed") from None


if __name__ == "__main__":
    main()
