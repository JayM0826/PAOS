"""Isolated QEMU lifecycle and serial exchange. / 隔离仿真机生命周期与串口收发。"""
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import select
import socket
import stat
import subprocess
import tempfile
import time


ROLES = ("desktop", "edge", "server")
MEMORY = 768
MIB = 1 << 20
LIMIT = 127


class Failure(RuntimeError):
    """Only fixed diagnostics cross the CLI. / 不输出原始串口及宿主路径。"""


def require(ok, reason):
    if not ok:
        raise Failure(reason)


def local(path, *, directory=False):
    require(path.is_absolute() and not path.drive.startswith("\\\\") and ".." not in path.parts,
            "expected local absolute path")
    info = path.lstat()
    require(path.resolve(strict=True) == path
            and not getattr(info, "st_file_attributes", 0) & 0x400
            and (stat.S_ISDIR(info.st_mode) if directory else
                 stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size > 0),
            "expected plain absolute local paths")
    return info.st_size


def read(path, limit):
    require(local(path) <= limit, "file exceeds size limit")
    return path.read_bytes()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inputs(images, roles=ROLES):
    require(tuple(roles) in (ROLES, ROLES[1:]), "invalid role set")
    result = {}
    for name in ("vmlinuz", *(role + ".gz" for role in roles)):
        path = images / name
        require(local(path) <= 256 * MIB, "image exceeds size limit")
        with path.open("rb") as stream:
            result[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    require(len(set(result.values())) == 1 + len(roles), "duplicate guest inputs")
    return result


def command(role, images):
    require(role in ROLES, "unknown guest")
    desktop = role == "desktop"
    cmdline = "console=tty0 quiet loglevel=0 rdinit=/init panic=0"
    if desktop:
        cmdline += " vga=0x317 video=1024x768"
    return ["qemu-system-x86_64", "-machine", "q35", "-accel", "tcg", "-smp", "1",
            "-m", str(MEMORY), "-no-user-config", "-nodefaults", "-nic", "none",
            "-vga", "std" if desktop else "none", "-display", "none", "-monitor", "none",
            "-no-reboot", "-no-shutdown", "-S", "-serial", "stdio",
            "-qmp", "unix:qmp,server=on,wait=off", "-kernel", str(images / "vmlinuz"),
            "-initrd", str(images / (role + ".gz")), "-append", cmdline]


def remaining(deadline):
    seconds = deadline - time.monotonic()
    require(seconds > 0, "guest deadline expired")
    return seconds


def reap(process):
    if process.poll() is None:
        process.kill()
    process.wait(timeout=10)


class Guest:
    """One QEMU process, UART pipe pair and private QMP socket per role.
    每个角色独立进程、串口管道和本地控制套接字，启动后不再挂入宿主文件。"""

    def __init__(self, stack, role, images, folder, deadline):
        self.role, self.folder, self.deadline = role, folder, deadline
        self.serial = self.control = b""
        self.started = False
        self.powered_off = False
        self.checking = False
        self.seq = 0
        folder.mkdir()
        self.proc = subprocess.Popen(command(role, images), cwd=folder, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        stack.callback(self.proc.stdin.close)
        stack.callback(self.proc.stdout.close)
        stack.callback(reap, self.proc)
        self.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        end = min(deadline, time.monotonic() + 20)
        while True:
            self.sock.settimeout(remaining(end))
            try:
                self.sock.connect(str(folder / "qmp"))
                break
            except (FileNotFoundError, ConnectionRefusedError):
                require(self.proc.poll() is None, role + " QEMU exited at startup")
                time.sleep(.04)
        require("QMP" in self.message(end), role + " missing QMP greeting")
        self.qmp("qmp_capabilities")

    def message(self, end):
        while b"\n" not in self.control:
            self.sock.settimeout(remaining(end))
            part = self.sock.recv(8192)
            require(part and len(self.control) + len(part) <= 65536, "bad QMP stream")
            self.control += part
        line, self.control = self.control.split(b"\n", 1)
        packet = json.loads(line, object_pairs_hook=unique)
        require(type(packet) is dict, "invalid QMP packet")
        return packet

    def qmp(self, op, **arguments):
        end = min(self.deadline, time.monotonic() + 12)
        self.seq += 1
        self.sock.settimeout(remaining(end))
        self.sock.sendall(json.dumps(dict(execute=op, arguments=arguments, id=self.seq)).encode() + b"\r\n")
        if op == "quit":  # QEMU may exit without a reply. / QEMU 可直接退出。
            return
        for _ in range(64):
            packet = self.message(end)
            if "event" not in packet:
                require(type(packet.get("id")) is int and packet["id"] == self.seq
                        and "return" in packet and "error" not in packet,
                        self.role + " QMP failed " + op)
                return packet["return"]
            if packet["event"] == "SHUTDOWN":
                details = packet.get("data", {})
                require(op == "query-status" and not self.powered_off and details.get("guest") is True
                        and details.get("reason") == "guest-shutdown", self.role + " unexpected shutdown")
                self.powered_off = True
        raise Failure("too many QMP events")

    def quiet(self):
        require(self.proc.poll() is None and not self.serial
                and not select.select([self.proc.stdout], [], [], 0)[0], self.role + " unsolicited serial output")

    def receive(self):
        deadline = min(self.deadline, time.monotonic() + (20 if self.started else 150))
        while b"\n" not in self.serial:
            require(len(self.serial) <= LIMIT, self.role + " oversized frame")
            if not select.select([self.proc.stdout], [], [], min(1, remaining(deadline)))[0]:
                # -no-shutdown keeps stdout open even after early poweroff.
                # 提前关机不会关闭管道，主动查验运行状态。
                status = self.qmp("query-status")
                if status.get("running") is True and not self.powered_off:
                    continue
                # BYE may have arrived while QMP reported the poweroff.
                # 关机状态与串口独立，判定缺帧前再次检查已到达的数据。
                require(select.select([self.proc.stdout], [], [], 0)[0],
                        self.role + " stopped before expected frame")
            part = os.read(self.proc.stdout.fileno(), 256)
            require(part, self.role + " serial EOF")
            self.serial += part
        raw, self.serial = self.serial.split(b"\n", 1)
        require(re.fullmatch(rb"[ -~]{1,127}", raw), self.role + " invalid serial frame")
        self.started = True
        return raw.decode("ascii")

    def send(self, line, *, before_write=None):
        require(not self.checking, "nested serial delivery")
        data = (line + "\n").encode("ascii")
        require(len(data) <= LIMIT + 1 and select.select([], [self.proc.stdin], [], remaining(self.deadline))[1],
                self.role + " serial write failed")
        # Readiness may block past a local revocation or deadline.
        # 等待可写期间可能发生撤权或过期，实际写入前再核验。
        fd = self.proc.stdin.fileno()
        if before_write is not None:
            self.checking = True
            try:
                require(callable(before_write) and before_write() is None, "serial delivery denied")
                remaining(self.deadline)
            finally:
                self.checking = False
        require(os.write(fd, data) == len(data), self.role + " serial write failed")

    def shutdown(self):
        end = min(self.deadline, time.monotonic() + 30)
        while remaining(end):
            status = self.qmp("query-status")
            if self.powered_off and status.get("status") == "shutdown" and status.get("running") is False:
                break
            time.sleep(.1)
        self.qmp("quit")
        require(self.proc.wait(timeout=remaining(end)) == 0 and not self.serial
                and not self.proc.stdout.read(1), self.role + " abnormal exit or trailing frames")


@contextmanager
def fleet(images, roles, guest_type=Guest):
    """Release all paused machines before receiving any boot frame.
    所有仿真机先并行运行，再等待串口就绪标记。
    """
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp, ExitStack() as stack:
        deadline = time.monotonic() + 240
        guests = {role: guest_type(stack, role, images, Path(tmp).resolve() / role, deadline)
                  for role in roles}
        for guest in guests.values():
            guest.qmp("cont")
        yield guests


class Relay:
    """Use the same strict conversation for live UART and offline replay.
    真实收发和离线重放使用同一套顺序与帧校验，收发方向均以主机为准。"""

    def __init__(self, guests=None, replay=None):
        self.guests, self.replay = guests, replay
        self.events, self.pngs = [], {}

    def step(self, role, op, value=None, *, before_write=None):
        require(before_write is None or op in ("tx", "key"), "unexpected delivery guard")
        if self.guests is not None:
            node = self.guests[role]
            if op in ("key", "tx", "screen"):
                for guest in self.guests.values():
                    guest.quiet()
            if op == "rx":
                value = node.receive()
            elif op == "tx":
                if before_write is None:
                    node.send(value)
                else:
                    node.send(value, before_write=before_write)
            elif op == "key":
                if before_write is not None:
                    require(before_write() is None, "key delivery denied")
                node.key(value)
            elif op == "screen":
                self.pngs[value + ".png"] = node.capture(value)
            else:
                require(op == "shutdown", "unexpected operation")
                node.shutdown()
        else:
            index = len(self.events)
            require(index < len(self.replay), "truncated transcript")
            entry = self.replay[index]
            require(type(entry) is list and len(entry) == 3 and type(entry[2]) is str,
                    "malformed recorded frame")
            if op == "rx":
                value = entry[2]
            require(entry == [role, op, value], "unexpected recorded operation")
            if before_write is not None:
                require(before_write() is None, "recorded delivery denied")
        self.events.append([role, op, value])
        return value

    def expect(self, role, line):
        require(self.step(role, "rx") == line, role + " unexpected message at step " + str(len(self.events)))

    def transfer(self):
        # Only the guests produce the sample and classification. Forward
        # their exact frames after validation. / 只核对并原样转发访客产生的帧。
        self.step("edge", "tx", "READ 1")
        sample = self.step("edge", "rx")
        match = re.fullmatch(r"SAMPLE 1 ([1-9][0-9]{0,7}) (0|[1-9][0-9]{0,7})", sample)
        require(match, "invalid edge sample")
        total, available = map(int, match.groups())
        # QEMU receives MiB, the guest reports KiB. / 以访客实际分配的内存为上限。
        require(available <= total <= MEMORY * 1024, "impossible edge memory")
        self.step("server", "tx", sample)
        result = self.step("server", "rx")
        match = re.fullmatch(r"RESULT 1 ([1-9][0-9]{0,7}) (0|[1-9][0-9]{0,7}) (NORMAL|LOW)", result)
        require(match and match[1] == str(total) and match[2] == str(available)
                and (match[3] == "LOW") == (available * 100 < total * 20), "inconsistent server result")
        return total, available, match[3], result


def unique(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), "duplicate evidence key")
    return fields
