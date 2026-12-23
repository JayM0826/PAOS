"""Two persistent guest roles on one read-only USB image.
两台来宾共用只读 USB 镜像，分别保有独立状态。
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile
import time

from ..assistant.run import fresh_volume, press, storage
from ..constellation.machines import MIB, local, require
from ..fabric import enroll, run as fabric
from ..fabric.evidence import _USB
from ..indicator.link import firmware
from ..triad.run import snapshot


MODES = ("smoke", "reboot", "burst", "soak", "manual", "reconnect")
ROLES = {"desktop": "10.77.0.11", "edge": "10.77.0.13"}
SOAK_TASKS, SOAK_SECONDS = 100, 1800
FRAME = re.compile(rb"P6\n([1-9][0-9]{2,3}) ([1-9][0-9]{2,3})\n255\n")


def script(mode, epoch):
    if mode == "smoke":
        return ("ret", "a", "y", "ret", "w", "p", "ret", *"12345678", "r", "ret", "t", "q")
    if mode == "reconnect":
        return ("a", "y", "ret", "ret", "ret", "q")
    if mode in ("burst", "soak"):
        return ("a", "y") + ("ret",) * SOAK_TASKS + ("q",)
    if mode == "reboot":
        return (() if epoch else ("a", "y")) + ("ret", "q")
    require(mode == "manual", "unknown mode")
    return ()


def desktop_command(usb, wire, qmp):
    # One point-to-point connection, with neither a LAN uplink nor a Server.
    # 仅一条点对点连接，无外部网络和 Server。
    args = fabric.usb_command("desktop", usb, qmp)
    for name in ("peer.crt", "peer.key", "ca.crt", "pins.json"):
        args += ["-fw_cfg", f"name=opt/paos/{name},file={name}"]
    return [*args, "-netdev", f"socket,id=port,fd={wire}",
            "-device", "virtio-net-pci,id=lan,romfile=,netdev=port,mac=52:54:00:46:50:11"]


class Trial(fabric.Lab):
    def __init__(self, stack, root, output, volumes, mode, epoch, devices):
        super().__init__(stack, root, output, False)
        self.volumes, self.devices = volumes, devices
        self.mode, self.epoch = mode, epoch
        self.keys = script(mode, epoch)
        self.COLLECT_SECONDS = 3600 if mode in ("soak", "manual", "burst") else 600
        self.stage = dict.fromkeys(ROLES, "boot")
        self.completed, self.allowed = epoch, epoch > 0
        self.generation = 1
        self.index = self.denied = self.span_ms = 0
        self.first = self.pending = None
        self.stamps = []
        self.offline_errors = 0

    def open_control(self, host):
        return fabric.Control(self.stack, host)

    def boot(self, usb, elf):
        self.elf = elf
        desktop, edge = fabric.pair(self.stack)
        uart, self.micro_wire = fabric.pair(self.stack)
        for role, wire in (("edge", edge), ("desktop", desktop)):
            root = self.folder / role
            (root / "vars.fd").write_bytes((fabric.OVMF / "OVMF_VARS_4M.fd").read_bytes())
            host, guest = fabric.pair(self.stack)
            state = self.volumes[role]
            fds = [usb, wire.fileno(), guest.fileno(), state]
            if role == "edge":
                args = fabric.command(role, usb, [wire.fileno()], guest.fileno(), uart.fileno())
                fds.append(uart.fileno())
            else:
                args = desktop_command(usb, wire.fileno(), guest.fileno())
            self.guests[role] = self.launch_guest(role, args + storage(state), root, fds)
            guest.close()
            wire.close()
            if role == "edge":
                uart.close()
            self.control[role] = self.open_control(host)

    def check_exit(self, role, code, done):
        require(code == 0 and self.stage[role] in ("exit", "poweroff"), role + " stopped before success")
        # Lab.collect dispatches only complete lines. Reject a partial final event.
        # Lab.collect 仅派发整行，额外检查最后一条记录没有被截断。
        path = self.output / (role + ".log")
        require(0 < local(path) <= MIB, "invalid recording size")
        with path.open("rb") as log:
            log.seek(-1, os.SEEK_END)
            require(log.read(1) == b"\n", role + " truncated recording")

    def screen(self, event):
        # Capture a sample, never repeat an action to get another frame.
        # 只采集画面，不为截图重复执行操作。
        name = f"{self.index:03d}-{event.lower()}.ppm"
        path = self.folder / "desktop" / "screen.ppm"
        time.sleep(.20)
        self.control["desktop"].execute("screendump", filename=path.name)
        require(0 < local(path) <= 1920 * 1080 * 3 + 128, "frame size")
        data = path.read_bytes()
        header = FRAME.match(data)
        require(header is not None, "frame header")
        w, h = map(int, header.groups())
        require(800 <= w <= 1920 and 600 <= h <= 1080
                and len(data) == header.end() + w*h*3, "frame dimensions")
        with (self.output / name).open("xb") as target:
            target.write(data)
        if self.mode == "manual":
            print("QMP", name, flush=True)

    def manual_key(self):
        require(self.index < 100, "manual key limit")
        confirming = self.pending == "CONFIRM"
        print("Y confirm · N cancel · 25 s" if confirming else
              "1..8 pages · A request · Enter compare · R revoke · W/P restart · T rotate · Q quit",
              file=sys.stderr, flush=True)
        if not select.select([sys.stdin], [], [], 25 if confirming else 120)[0]:
            if confirming:
                return "n"
            raise RuntimeError("manual timeout")
        line = sys.stdin.readline(4)
        require(line.endswith("\n"), "manual input ended")
        key = line[:-1].lower() or "ret"
        keys = (("y", "n") if confirming else
                ("ret", "a", "r", "w", "p", "t", "q", *"12345678"))
        require(key in keys, "invalid manual key")
        return key

    def advance(self, event):
        if self.mode not in ("burst", "soak") or event != "DONE" or self.completed in (1, SOAK_TASKS):
            self.screen(event)
        if self.mode == "manual":
            key = self.manual_key()
        else:
            require(self.index < len(self.keys), "unexpected extra action")
            key = self.keys[self.index]
        if self.mode == "soak" and key == "ret" and self.completed:
            # Space requests across a real monotonic interval measured from DONE 1.
            # 以首次完成为起点，用单调时钟安排后续请求。
            due = self.first + SOAK_SECONDS * self.completed / (SOAK_TASKS - 1)
            time.sleep(max(0, due - time.monotonic()))
        self.pending = {"a": "ALLOWED" if self.allowed else "CONFIRM",
                        "y": "ALLOWED", "n": "DENIED",
                        "r": "REVOKED", "t": "ROTATED", **{n: "PAGE " + n for n in "12345678"},
                        "w": "WORKER", "p": "PANEL", "q": "STOP",
                        "ret": "DONE" if self.allowed else "DENIED"}[key]
        if self.mode == "reconnect" and self.completed == 1:
            # Expire the candidate on the disconnected link before the second
            # request. A new third request is allowed only after an explicit error.
            # 第二次请求前等待离线候选过期。只有收到明确错误后才发起第三次请求。
            require(event in ("DONE", "ERROR") and key == "ret", "unexpected reconnect action")
            restore = event == "ERROR"
            self.control["edge"].execute("set_link", name="lan", up=restore)
            time.sleep(4 if restore else 8)
            if not restore:
                self.pending = "ERROR"
        self.index += 1
        press(self.control["desktop"], key)

    def ready(self, role, event):
        tag = "READY" if role == "desktop" else "EDGE"
        match = re.fullmatch(fr"{tag} {self.epoch+1} ([0-9a-f]{{16}}) 1 {self.epoch}", event)
        require(match is not None, role + " invalid restored counters")
        device = match[1]
        if not self.epoch:
            require(device not in self.devices.values(), "device collision")
            self.devices[role] = device
        require(self.devices.get(role) == device, role + " device changed")
        if role == "edge":
            self.stage[role] = "identified"
        else:
            self.start(role)

    def start(self, role):
        self.stage[role] = "ready"
        if all(stage == "ready" for stage in self.stage.values()):
            require(self.micro is not None, "no Micro attached")
            self.advance("READY")

    def result(self, event):
        name = event.split(" ", 1)[0]
        if name == "PAGE":
            require(self.pending == event, "wrong page")
            self.advance("PAGE-" + event[-1])
            return
        require(name == self.pending, "missing or out-of-order outcome")
        if name == "DONE":
            require(re.fullmatch(fr"DONE {self.completed+1} (desktop|edge|equal)", event),
                    "wrong task result")
            self.completed += 1
            now = time.monotonic()
            if self.first is None:
                self.first = now
            self.span_ms = int((now - self.first) * 1000)
            self.stamps.append(self.span_ms)
        elif name == "ROTATED":
            self.generation += 1
            self.allowed = False
            require(event == f"ROTATED {self.generation}", "wrong generation")
        else:
            require(name == event, "malformed outcome")
            if name == "ALLOWED":
                self.allowed = True
            elif name == "REVOKED":
                self.allowed = False
            elif name == "DENIED":
                self.denied += 1
            elif name == "ERROR":
                self.offline_errors += 1
        self.advance(name)

    def react(self, role, line):
        stage = self.stage[role]
        if "BdsDxe: starting Boot" in line:
            require(stage == "boot" and _USB.fullmatch(line), "expected UEFI USB boot")
            self.stage[role] = "usb"
        elif line == f"PAOS INIT {role} {ROLES[role]}":
            require(stage == "usb", "unexpected guest init")
            self.stage[role] = "init"
        elif line == "FABRIC UART ready":
            require(role == "edge" and stage == "identified", "unexpected Micro attach")
            super().react(role, line)
            self.stage[role] = "uart"
        elif line == "RESIDENT PEER READY":
            require(role == "edge" and stage == "uart", "peer not attached")
            self.start(role)
        elif line == f"RESIDENT PEER DONE {self.completed-self.epoch}":
            require(role == "edge" and self.pending == "STOP" and stage == "ready",
                    "unexpected peer count")
            self.stage[role] = "peer-done"
        elif line == "RESIDENT STOP":
            require(self.pending == "STOP" and stage == ("ready" if role == "desktop" else "peer-done"),
                    "unexpected stop")
            self.stage[role] = "stop"
        elif line == f"PAOS EXIT {role} 0":
            require(stage == "stop", "unexpected guest exit")
            self.stage[role] = "exit"
        elif line.startswith("RESIDENT ") and not line.startswith("RESIDENT FAIL"):
            if stage == "init":
                self.ready(role, line[9:])
            else:
                require(role == "desktop" and stage == "ready", "unexpected protocol event")
                self.result(line[9:])
        elif stage == "exit":
            require(re.fullmatch(r"(?:\[[ 0-9.]+\] )?reboot: Power down", line),
                    role + " unexpected shutdown output")
            self.stage[role] = "poweroff"
        elif stage not in ("boot", "usb") or any(token in line for token in
                ("PAOS ", "RESIDENT", "FABRIC", "Traceback", "Kernel panic")):
            raise RuntimeError(role + " guest error")

    def observe(self):
        self.collect(self.guests)
        require(self.micro is not None and self.micro.poll() is None, "Micro exited")
        require(all(s in ("exit", "poweroff") for s in self.stage.values()), "missing clean exits")
        require(self.mode == "manual" or self.index == len(self.keys), "incomplete script")
        if self.mode == "reconnect":
            require(self.offline_errors == 1 and self.completed == 2, "missing disconnect test")
        if self.mode in ("burst", "soak"):
            require(self.completed == SOAK_TASKS, "insufficient tasks")
        if self.mode == "soak":
            require(self.span_ms >= SOAK_SECONDS * 1000, "insufficient soak")
        return {"boot": self.epoch+1, "completed": self.completed, "denied": self.denied,
                "generation": self.generation, "offline_errors": self.offline_errors,
                "completion_offsets_ms": self.stamps,
                "span_ms": self.span_ms}


def run(image, micro, output, *, approve, mode="smoke"):
    require(approve is True and type(mode) is str and mode in MODES, "explicit approval and mode")
    require(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account required")
    require(mode != "manual" or sys.stdin.isatty(), "manual requires a terminal")
    local(output, directory=True)
    require(not any(output.iterdir()), "expected empty output directory")
    start = time.monotonic()
    boots, devices = [], {}
    with ExitStack() as session:
        usb = snapshot(session, image, 192 * MIB)
        elf = session.enter_context(os.fdopen(os.memfd_create("indicator"), "wb"))
        elf.write(firmware(micro))
        elf.seek(0)
        root = Path(session.enter_context(tempfile.TemporaryDirectory(dir="/dev/shm"))).resolve()
        enroll.provision(root, approve=approve)
        # Keep the same enrollment and two independent volumes across cold boots.
        # 重新启动使用同一登记，两个角色各用独立卷。
        fingerprint = hashlib.sha256((root / "desktop" / "ca.crt").read_bytes()).hexdigest()[:16]
        volumes = {role: fresh_volume(session, root / role) for role in ROLES}
        for epoch in range(11 if mode == "reboot" else 1):
            dest = output / f"boot-{epoch:02d}"
            dest.mkdir(mode=0o700)
            with ExitStack() as stack:
                trial = Trial(stack, root, dest, volumes, mode, epoch, devices)
                trial.boot(usb, elf.fileno())
                boots.append(trial.observe())
    report = {"mode": mode, "enrollment": fingerprint, "devices": devices, "boots": boots,
              "reboots": len(boots)-1, "soak_passed": mode == "soak",
              "elapsed_ms": int((time.monotonic()-start)*1000)}
    with (output / "report.json").open("x", encoding="ascii") as target:
        json.dump(report, target, sort_keys=True)
        target.write("\n")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("micro", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--approve", required=True, action="store_true")
    parser.add_argument("--mode", choices=MODES, default="smoke")
    args = parser.parse_args(argv)
    os.umask(0o077)
    try:
        report = run(**vars(args))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print("Resident trial failed / 联验失败 · " + reason, file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
