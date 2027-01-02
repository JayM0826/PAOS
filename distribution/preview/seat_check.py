"""Offline native planning acceptance. / 原生桌面离线规划验收。"""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time


def exercise(vm, proc, scratch, chinese=False):
    require = vm.live._require
    cursor = 0
    serial = scratch / "guest.log"

    def marker(event, history=None, timeout=60):
        nonlocal cursor
        until = time.monotonic() + timeout
        while True:
            data = serial.read_bytes() if serial.exists() else b""
            row = re.search(rb"(?m)^PAOS450 ([A-Z]+) history=([0-9]+)\r?\n", data[cursor:])
            if row:
                cursor += row.end()
                require(row[1].decode() == event, f"expected {event}, received {row[1]!r}")
                require(history is None or int(row[2]) == history, f"wrong history at {event}")
                return
            require(proc.poll() is None and time.monotonic() < until, "missing " + event)
            time.sleep(.05)

    marker("READY", 0, 300)
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(10)
        client.connect(str(scratch / "check.sock"))
        with client.makefile("rwb") as stream:
            require("QMP" in json.loads(stream.readline(65536)), "missing QMP")
            vm.command(stream, "qmp_capabilities")

            def press(key, event, history=None):
                vm.command(stream, "send-key", keys=[dict(type="qcode", data=key)])
                marker(event, history)
                time.sleep(.18)

            def request(text, expected):
                press("t", "EDIT")
                for key in text:
                    press("spc" if key == " " else key, "EDIT")
                press("ret", expected)

            def capture(name):
                time.sleep(.35)
                vm.command(stream, "screendump", filename=name)
                return vm.frame(scratch / name)

            # An unsupported goal and a canceled plan must leave zero reports.
            # 不支持的目标和取消的计划均不得产生报告。
            request("delete", "INVALID")
            press("esc", "BACK", 0)
            request("memory", "PLAN")
            press("esc", "BACK", 0)
            press("r", "DENIED", 0)
            request("neicun he jincheng" if chinese else "memory and processes", "PLAN")
            plan = capture("plan.ppm")
            press("y", "RESULT")
            result = capture("result.ppm")
            require(plan != result, "unchanged plan screen")
            press("esc", "BACK", 1)
            press("1", "SELECTED", 1)
            press("r", "DENIED", 1)
            press("2", "SELECTED", 1)
            press("r", "DENIED", 1)
            press("q", "EXIT", 1)
            return dict(plan=plan, result=result, monitor_reports=1, process_reports=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("session", type=Path)
    parser.add_argument("--chinese", action="store_true")
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() == 0:
        parser.error("use an ordinary Linux account")
    bundle = args.bundle.resolve(strict=True)
    sys.path.insert(0, str(bundle / "sdk"))
    import native_vm as vm

    vm.live.verify(bundle)
    session = args.session.absolute()
    with ExitStack() as stack:
        vm.live._private(session, stack)
        scratch = Path(tempfile.mkdtemp(prefix="seat-", dir=session))
        print(scratch, file=sys.stderr, flush=True)
        command = vm.machine(bundle, session, scratch, persistent=False, check=True)
        stack.callback((scratch / "vars.fd").unlink, missing_ok=True)
        log = stack.enter_context((scratch / "qemu.log").open("wb"))
        with subprocess.Popen(command, cwd=scratch, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=log) as proc:
            try:
                evidence = exercise(vm, proc, scratch, args.chinese)
                vm.live._require(proc.wait(timeout=60) == 0, "QEMU failed")
                vm.clean_exit(scratch)
            finally:
                if proc.poll() is None:
                    proc.kill()
        print(json.dumps(dict(evidence, path=str(scratch), boot_sha256=vm.live._sha(bundle / "boot.img"))))


if __name__ == "__main__":
    main()
