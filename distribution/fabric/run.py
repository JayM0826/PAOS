"""Private QEMU Ethernet, USB and UART lab. / 隔离的仿真以太网、USB 和串口。"""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import tempfile
import time

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from distribution.constellation.machines import MEMORY, MIB, local, reap, remaining, require
from distribution.fabric import enroll, evidence, panel_check
from distribution.indicator.link import firmware

ROLES = ("desktop", "server", "edge")
OVMF = Path("/usr/share/OVMF")
COMMON = ["-no-user-config", "-nodefaults", "-accel", "tcg", "-smp", "1",
          "-display", "none", "-monitor", "none", "-no-reboot"]


def uart(fd):
    return ["-chardev", f"socket,id=uart,fd={fd}", "-serial", "chardev:uart"]


def usb_command(role, usb, qmp):
    """USB and console only. / 仅配置启动介质和控制台。"""
    require(role in (*ROLES, "resume"), "invalid boot role")
    return ["qemu-system-x86_64", *COMMON, "-machine", "q35", "-m", str(MEMORY),
            "-vga", "std", "-serial", "stdio", "-device", "virtio-rng-pci",
            "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={OVMF}/OVMF_CODE_4M.fd",
            "-drive", "if=pflash,unit=1,format=raw,file=vars.fd",
            "-device", "qemu-xhci,id=xhci", "-device", "usb-kbd,bus=xhci.0",
            "-drive", f"if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/{usb}",
            "-device", "usb-storage,bus=xhci.0,drive=usb,removable=on,bootindex=1",
            "-boot", "strict=on",
            "-chardev", f"socket,id=qmp,fd={qmp}", "-mon", "chardev=qmp,mode=control",
            "-fw_cfg", f"name=opt/paos/role,string={role}"]


def command(role, usb, wires, qmp, micro=None):
    """QEMU's Ethernet hub forwards frames. No host packet processing or LAN uplink.
    以太网帧由 QEMU 集线器转发，宿主不处理数据包，不接外网。
    """
    require(role in ROLES and len(wires) == (2 if role == "desktop" else 1)
            and (role == "edge") == (micro is not None), "invalid wiring")
    args = usb_command(role, usb, qmp)
    for name in ("peer.crt", "peer.key", "ca.crt", "pins.json"):
        args += ["-fw_cfg", f"name=opt/paos/{name},file={name}"]
    if role == "desktop":
        args += ["-netdev", "hubport,id=port,hubid=0"]
        for index, fd in enumerate(wires):
            args += ["-netdev", f"socket,id=wire{index},fd={fd}",
                     "-netdev", f"hubport,id=p{index},hubid=0,netdev=wire{index}"]
    else:
        args += ["-netdev", f"socket,id=port,fd={wires[0]}"]
    args += ["-device", f"virtio-net-pci,id=lan,romfile=,netdev=port,mac=52:54:00:46:50:1{ROLES.index(role)+1}"]
    if micro is not None:
        args += ["-device", "virtio-serial-pci,id=microbus",
                 "-chardev", f"socket,id=channel,fd={micro}",
                 "-device", "virtserialport,bus=microbus.0,nr=1,chardev=channel,name=org.paos.micro"]
    return args


def launch(stack, args, cwd, fds):
    proc = subprocess.Popen(args, cwd=cwd, pass_fds=fds, env={"PATH": os.defpath, "LC_ALL": "C"},
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, bufsize=0)
    stack.callback(proc.stdout.close)
    stack.callback(reap, proc)
    return proc


def pair(stack):
    return tuple(stack.enter_context(s) for s in socket.socketpair())


class Control:
    """QMP over an inherited socketpair. / QMP 仅走继承的本地套接字。"""

    def __init__(self, stack, sock, *, deadline=None):
        self.sock = sock
        self.stream = stack.enter_context(sock.makefile("rb"))
        self.deadline = deadline
        self._buffer = bytearray()
        require("QMP" in self.read(), "missing QMP greeting")
        self.execute("qmp_capabilities")

    def _bound(self):
        self.sock.settimeout(8 if self.deadline is None else min(8, remaining(self.deadline)))

    def read(self):
        # Recheck absolute time on fragmented input, including buffered events.
        # 分片及已缓存事件都要复核绝对截止时间。
        while b"\n" not in self._buffer:
            self._bound()
            part = self.stream.read1(65536 - len(self._buffer))
            require(part, "QMP unavailable")
            self._buffer.extend(part)
        self._bound()
        line, _, self._buffer = self._buffer.partition(b"\n")
        packet = json.loads(line)
        require(isinstance(packet, dict), "bad QMP response")
        return packet

    def execute(self, op, **params):
        request = dict(execute=op, arguments=params, id=op)
        payload = json.dumps(request).encode() + b"\r\n"
        self._bound()
        self.sock.sendall(payload)
        for _ in range(64):
            packet = self.read()
            if "event" not in packet:
                require(packet.get("id") == op and "return" in packet and "error" not in packet,
                        "QMP request failed " + op)
                return
        raise RuntimeError("QMP event limit")


def checked_usb(stack, image):
    require(local(image) == 192 * MIB, "expected 192 MiB USB image")

    def opener(path, flags):
        return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)

    info = image.lstat()
    handle = stack.enter_context(open(image, "rb", opener=opener))
    require(os.path.samestat(info, os.fstat(handle.fileno())), "USB changed")
    return handle.fileno()


class Lab:
    COLLECT_SECONDS = 240

    def __init__(self, stack, folder, output, disrupt):
        self.stack, self.folder, self.output = stack, folder, output
        self.links = [("FABRIC READY desktop", False), ("FABRIC LOST server", True)] if disrupt else []
        self.panel = []
        self.micro = None
        self.control = {}
        self.guests = {}

    def launch_guest(self, role, args, root, fds):
        return launch(self.stack, args, root, fds)

    def boot(self, usb, elf):
        self.elf = elf
        ds, server = pair(self.stack)
        de, edge = pair(self.stack)
        serial, self.micro_wire = pair(self.stack)
        wires = {"desktop": (ds, de), "server": (server,), "edge": (edge,)}
        for role in ROLES:
            root = self.folder / role
            (root / "vars.fd").write_bytes((OVMF / "OVMF_VARS_4M.fd").read_bytes())
            host, guest = pair(self.stack)
            ports = [s.fileno() for s in wires[role]]
            fds = [usb, *ports, guest.fileno()]
            if role == "edge":
                fds.append(serial.fileno())
            args = command(role, usb, ports, guest.fileno(), serial.fileno() if role == "edge" else None)
            self.guests[role] = self.launch_guest(role, args, root, fds)
            for wire in (*wires[role], guest):
                wire.close()
            self.control[role] = Control(self.stack, host)
            # fw_cfg has consumed the file by QMP readiness. / 固件配置已经读取完毕。
            (root / "peer.key").unlink()
        serial.close()

    def react(self, role, line):
        if role == "edge" and line == "FABRIC UART ready":
            # This independent port carries no firmware output. Data or EOF fails closed.
            # 专用端口与固件控制台分离，启动前出现任何数据或对端关闭均拒绝。
            require(self.micro is None, "duplicate UART ready")
            require(not select.select([self.micro_wire], [], [], 0)[0], "unexpected channel input or EOF")
            fd = self.micro_wire.fileno()
            args = ["qemu-system-arm", *COMMON, "-machine", "mps2-an385", "-cpu", "cortex-m3",
                    "-nic", "none", "-semihosting-config", "enable=off", *uart(fd),
                    "-kernel", f"/proc/self/fd/{self.elf}"]
            self.micro = launch(self.stack, args, self.folder, [fd, self.elf])
            self.micro_wire.close()
        if role != "desktop":
            return
        if self.links and line == self.links[0][0]:
            _, up = self.links.pop(0)
            self.control["server"].execute("set_link", name="lan", up=up)
        if line in ("PANEL READY", "PANEL NORMAL", "PANEL LOW"):
            name = "ready.ppm" if line == "PANEL READY" else "result.ppm"
            require(name not in self.panel, "duplicate frame")
            self.capture(name, line.split()[1])
            self.panel.append(name)

    def capture(self, name, phase):
        # A serial marker can precede a display refresh. Resample pixels only.
        # 串口标记可能早于显存刷新。只重新取帧，绝不重复任务。
        end = time.monotonic() + 0.9
        for attempt in range(1, 5):
            self.control["desktop"].execute("screendump", filename=name)
            frame = self.folder / "desktop" / name
            require(0 < frame.stat().st_size <= 1920 * 1080 * 3 + 128, "invalid desktop frame")
            data = frame.read_bytes()
            try:
                panel_check.check_bytes(data, phase)
            except panel_check.PendingFrame:
                if attempt == 4 or time.monotonic() >= end:
                    with (self.output / ("rejected-" + name)).open("xb") as stream:
                        stream.write(data)
                    raise RuntimeError("desktop pixels did not settle " + phase) from None
                time.sleep(0.1)
                continue
            except (ValueError, OSError):
                raise RuntimeError("invalid QMP capture " + phase) from None
            with (self.output / name).open("xb") as stream:
                stream.write(data)
            print(f"QMP {phase} capture {attempt}", flush=True)
            return

    def check_exit(self, role, code, done):
        require(code == 0 and done, role + " stopped before success")

    def collect(self, guests, *, deadline=None):
        end = time.monotonic() + self.COLLECT_SECONDS if deadline is None else deadline
        ports = {p.stdout: role for role, p in guests.items()}
        logs = {r: self.stack.enter_context((self.output / (r + ".log")).open("xb", buffering=0))
                for r in guests}
        buffers = dict.fromkeys(guests, b"")
        done = set()
        while ports:
            require(self.micro is None or self.micro.poll() is None, "Micro exited")
            for port in select.select(list(ports), [], [], min(remaining(end), .25))[0]:
                role = ports[port]
                part = port.read(8192)
                if not part:
                    self.check_exit(role, guests[role].wait(timeout=min(5, remaining(end))), role in done)
                    del ports[port]
                    continue
                require(logs[role].tell() + len(part) <= MIB, role + " log limit")
                logs[role].write(part)
                buffers[role] += part
                while b"\n" in buffers[role]:
                    line, buffers[role] = buffers[role].split(b"\n", 1)
                    line = line.rstrip(b"\r").decode("ascii", "replace")
                    if line == "FABRIC DONE " + role:
                        done.add(role)
                    remaining(end)
                    self.react(role, line)
                require(len(buffers[role]) < 65536, role + " line limit")
        remaining(end)

    def observe(self):
        self.collect(self.guests)
        require(self.micro is not None and self.micro.poll() is None, "no live Micro")
        require(not self.links and self.panel == ["ready.ppm", "result.ppm"], "incomplete experiment")


def run(image, micro, output, *, approve, disrupt=False):
    require(approve is True, "explicit --approve required")
    require(sys.platform == "linux" and os.geteuid() != 0, "use an ordinary Linux account")
    local(output, directory=True)
    require(not any(output.iterdir()), "expected empty output directory")
    with ExitStack() as stack:
        usb = checked_usb(stack, image)
        elf = stack.enter_context(os.fdopen(os.memfd_create("indicator"), "wb"))
        elf.write(firmware(micro))
        elf.seek(0)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/dev/shm")))
        enroll.provision(root, approve=approve)
        lab = Lab(stack, root, output, disrupt)
        lab.boot(usb, elf.fileno())
        lab.observe()
    try:
        report = evidence.check(output, disrupt=disrupt)
    except (ValueError, OSError):
        raise RuntimeError("guest evidence rejected") from None
    try:
        panel_check.verify(output, report["status"])
    except (ValueError, OSError):
        raise RuntimeError("final panel verification rejected") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("micro", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--approve", action="store_true", required=True)
    parser.add_argument("--disrupt", action="store_true")
    args = parser.parse_args()
    try:
        run(**vars(args))
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print("Fabric failed / 联验失败 · " + reason, file=sys.stderr)
        return 1
    print("Fabric verified / 联验通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
