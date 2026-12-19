"""Cold boot the actual removable PC image. / 实际镜像的虚拟 USB 冷启动验收。"""
from contextlib import ExitStack, suppress
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageChops


HERE = Path(__file__).resolve().parent
IMAGE = "paos-live-x86_64.img"
CODE = Path("/usr/share/OVMF/OVMF_CODE_4M.fd")
VARS = CODE.with_name("OVMF_VARS_4M.fd")
MEMORY = 1536
LIMIT = 1024 * 1024
SAMPLE = re.compile(r"PC (?:DEVICE|RESULT) id=([1-9][0-9]*) ms=([1-9][0-9]*) "
                    r"total=([1-9][0-9]*) available=(0|[1-9][0-9]*)")
EFI = "PC EFI RAM 65536 uid=1101"
MARKER = re.compile(r"PC (?:EFI RAM 65536 uid=1101|READY|STOP|TEXT|GUI|HOME|TASKS|SERVICES|CONFIRM|SUGGEST|CANCEL|DENIED|"
                    r"TASKS ms=[0-9]+ pid=[0-9]+ count=[0-9]+|"
                    r"SERVICES ms=[0-9]+ pid=[0-9]+ init=[01] model=[01]|"
                    r"SYSTEM (?:ms=[0-9]+ interfaces=[0-9]+ mounts=[0-9]+ swaps=[0-9]+ state_kib=[0-9]+|unavailable)|"
                    r"READ count=[0-9]+ source=/proc/meminfo|"
                    r"RECEIPT id=[0-9]+ status=(?:suggest|deny|cancel|allow) dispatch=[0-9]+ "
                    r"grants=[0-9]+ charges=[0-9]+ reason=[a-z_]+|"
                    r"TEST (?:RENDER|REAP) SIGBUS|STALE|GUEST RETRY|INIT FAILED [a-z]+|STORAGE (?:BEGIN|END) "
                    r"mounts=[0-9]+ swap=[0-9]+ state=tmpfs)")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size > 0
            and path.is_absolute() and path.resolve() == path and "," not in str(path),
            "expected a nonempty ordinary file")
    return info.st_size


def sample(line):
    match = SAMPLE.fullmatch(line)
    require(match and len(line) < 128, "malformed memory observation")
    sid, ms, total, available = map(int, match.groups())
    require(available <= total <= MEMORY * 1024 and ms <= 900_000 and sid < 1000,
            "impossible guest sample")
    return dict(id=sid, ms=ms, total=total, available=available)


def changed(before, after):
    require(before.size == after.size, "unexpected resolution change")
    delta = ImageChops.difference(before, after).convert("L")
    # A blinking text cursor alone is not evidence of page navigation.
    require(sum(delta.histogram()[16:]) > 256, "screen did not change")


def command(image, internal, scratch):
    args = ["qemu-system-x86_64", "-machine", "q35", "-accel", "tcg", "-m", str(MEMORY),
            "-nodefaults", "-vga", "std", "-display", "none", "-monitor", "none",
            "-nic", "none", "-no-reboot", "-serial", f"file:{scratch}/serial",
            "-qmp", f"unix:{scratch}/qmp,server=on,wait=off",
            "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={CODE}",
            "-drive", f"if=pflash,unit=1,format=raw,file={scratch}/vars.fd",
            "-device", "qemu-xhci,id=xhci", "-device", "usb-kbd,bus=xhci.0,id=keyboard"]
    if image is not None:
        require(regular(image) == 192 * LIMIT, "incorrect virtual USB size")
        args += ["-drive", f"if=none,id=usb,format=raw,readonly=on,file={image}",
                 "-device", "usb-storage,bus=xhci.0,id=live,drive=usb,removable=on"]
    if internal is not None:
        regular(internal)
        require(internal != image and internal.is_relative_to(Path(tempfile.gettempdir()).resolve()),
                "use a disposable internal disk")
        args += ["-no-shutdown", "-drive", f"if=none,id=internal,format=raw,file={internal}",
                 "-device", "ide-hd,bus=ide.0,drive=internal"]
    return args


class VM:
    """One private, disposable UEFI machine. No host disks or interactive monitor."""

    def __init__(self, image, evidence, label="main", internal=None):
        require(re.fullmatch(r"[A-Za-z0-9_-]+", label), "invalid machine label")
        self.image, self.internal, self.evidence, self.label = image, internal, evidence, label
        self.stack = ExitStack()
        self.process = self.channel = None
        self.events = []
        self.cursor = 0

    def __enter__(self):
        try:
            self.tmp = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
            self.vars = self.tmp / "vars.fd"
            self.initial_vars = VARS.read_bytes()
            self.vars.write_bytes(self.initial_vars)
            args = command(self.image, self.internal, self.tmp)
            err = self.stack.enter_context((self.tmp / "stderr").open("wb"))
            self.process = subprocess.Popen(args, cwd=self.tmp, stdin=subprocess.DEVNULL,
                                            stdout=subprocess.DEVNULL, stderr=err)
            end = time.monotonic() + 20
            while not (self.tmp / "qmp").exists():
                require(self.process.poll() is None and time.monotonic() < end, "QMP unavailable")
                time.sleep(.05)
            sock = self.stack.enter_context(socket.socket(socket.AF_UNIX))
            sock.settimeout(10)
            sock.connect(str(self.tmp / "qmp"))
            self.channel = self.stack.enter_context(sock.makefile("rb"))
            self.sock = sock
            require("QMP" in self._read(), "missing QMP greeting")
            self.qmp("qmp_capabilities")
            return self
        except BaseException:
            self.__exit__(*sys.exc_info())
            raise

    def _read(self, *, quitting=False):
        data = self.channel.readline(LIMIT + 1)
        if quitting and not data:
            # QMP quit can close before its reply. We still require exit code 0.
            return None
        require(data.endswith(b"\n") and len(data) <= LIMIT, "bad or closed QMP stream")
        item = json.loads(data)
        require(isinstance(item, dict), "invalid QMP message")
        if "event" in item:
            self.events.append(item)
        return item

    def qmp(self, cmd, **kwargs):
        request = {"execute": cmd, "arguments": kwargs, "id": cmd}
        self.sock.sendall(json.dumps(request).encode() + b"\r\n")
        for _ in range(128):
            item = self._read(quitting=True) if cmd == "quit" else self._read()
            if item is None and cmd == "quit":
                return None
            if "event" not in item:
                require(item.get("id") == cmd and "return" in item, f"QMP failed: {cmd}")
                return item["return"]
        raise RuntimeError("too many QMP events")

    def raw_serial(self):
        path = self.tmp / "serial"
        if not path.exists():
            return b""
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        require(len(data) <= LIMIT, "serial limit exceeded")
        return data

    def lines(self):
        return [line.rstrip(b"\r").decode("ascii", "replace")
                for line in self.raw_serial().split(b"\n")[:-1]]

    def wait(self, prefix, timeout=20):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            for line in self.lines()[self.cursor:]:
                self.cursor += 1
                require(not line.startswith(("PC INIT FAILED", "PC GUEST RETRY", "PC STALE")),
                        "guest initialization or sampling failed")
                if line.startswith(prefix):
                    return line
            require(self.process.poll() is None, f"guest quit before {prefix}")
            time.sleep(.08)
        raise RuntimeError(f"timeout waiting for {prefix}")

    def ready(self):
        require(self.wait("PC READY", timeout=180) == "PC READY", "malformed readiness")
        before = self.lines()[:self.cursor - 1]
        require([s for s in before if s.startswith("PC EFI")] == [EFI], "missing guest EFI proof")
        self.mode = self.wait("PC ")
        require(self.mode in ("PC GUI", "PC TEXT") and self.wait("PC ") == "PC HOME",
                "missing initial home page")

    def key(self, key):
        require(re.fullmatch("[01234rlthqayn]", key), "invalid test key")
        self.qmp("send-key", keys=[{"type": "qcode", "data": key}], **{"hold-time": 70})
        time.sleep(.15)

    def shot(self, name):
        require(re.fullmatch(r"[A-Za-z0-9_-]+", name), "invalid screenshot name")
        path = self.tmp / "frame.ppm"
        time.sleep(.3)
        path.unlink(missing_ok=True)
        self.qmp("screendump", filename=str(path))
        require(regular(path) <= 16 * LIMIT, "oversized screenshot")
        with Image.open(path, formats=["PPM"]) as frame:
            require(320 <= frame.width <= 2560 and 200 <= frame.height <= 1600, "bad resolution")
            rgb = frame.convert("RGB")
        rgb.save(self.evidence / (name + ".png"))
        require(max(rgb.convert("L").histogram()) < rgb.width * rgb.height - 256,
                "blank framebuffer")
        return rgb

    def shutdown(self):
        if self.internal is None:
            self.final_stats = self.qmp("query-blockstats")
        cursor = len(self.events)
        self.key("q")
        require(self.wait("PC STOP") == "PC STOP", "guest failed to stop")
        if self.internal is not None:
            # Keep the monitor alive across guest poweroff, including final I/O.
            # 等访客关机并停止运行后再读取计数，覆盖关机阶段的写入。
            end = time.monotonic() + 30
            while time.monotonic() < end:
                status = self.qmp("query-status")
                shutdowns = [e.get("data", {}) for e in self.events[cursor:] if e["event"] == "SHUTDOWN"]
                if shutdowns:
                    require(len(shutdowns) == 1 and shutdowns[0].get("guest") is True
                            and shutdowns[0].get("reason") == "guest-shutdown", "no guest poweroff")
                    if status.get("running") is False and status.get("status") == "shutdown":
                        break
                time.sleep(.1)
            else:
                raise RuntimeError("missing stopped guest poweroff state")
            self.final_stats = self.qmp("query-blockstats")
            self.qmp("quit")
            require(self.process.wait(timeout=30) == 0, "abnormal QEMU exit")
            return
        require(self.process.wait(timeout=30) == 0, "abnormal QEMU exit")
        while not any(event["event"] == "SHUTDOWN" for event in self.events):
            self._read()
        require(any(e.get("data", {}).get("guest") is True
                    and e["data"].get("reason") == "guest-shutdown"
                    for e in self.events if e["event"] == "SHUTDOWN"), "no guest poweroff")

    def __exit__(self, kind, value, trace):
        with self.stack:
            if self.process is None:
                return
            if self.process.poll() is None:
                if kind and self.channel:
                    with suppress(Exception):
                        self.shot(self.label + "-failure")
                self.process.kill()
                self.process.wait(timeout=10)
            log = self.evidence / (self.label + "-serial.log")
            marks = [s for s in self.lines() if MARKER.fullmatch(s) or SAMPLE.fullmatch(s)]
            log.write_text("".join(s + "\n" for s in marks), encoding="ascii")
            if kind:
                with (self.tmp / "stderr").open("rb") as stream:
                    detail = stream.read(4096).decode("ascii", "replace").replace(str(self.tmp), "TMP")
                (self.evidence / (self.label + "-qemu.log")).write_text(detail, encoding="utf-8")


def source_evidence(vm):
    # The lab init also requires /sys/firmware/efi before it starts the operator.
    devices = {entry["name"]: entry["type"] for entry in
               vm.qmp("qom-list", path="/machine/peripheral")}
    require(devices.get("live") == "child<usb-storage>" and devices.get("keyboard") == "child<usb-kbd>",
            "missing USB devices")
    usb, = [b for b in vm.qmp("query-block") if b.get("device") == "usb"]
    info = usb["inserted"]
    require(info["ro"] is True and info["drv"] == "raw" and info["file"] == str(vm.image),
            "wrong removable media")
    stats, = [b["stats"] for b in vm.qmp("query-blockstats") if b.get("device") == "usb"]
    require(stats["rd_bytes"] > 0 and stats["wr_bytes"] == 0, "no read-only USB boot evidence")
    return dict(usb_bytes_read=stats["rd_bytes"], firmware_sha256=digest(CODE),
                initial_vars_sha256=hashlib.sha256(vm.initial_vars).hexdigest())


def exercise(vm):
    vm.ready()
    source = source_evidence(vm)
    previous = vm.shot("home")
    samples = []
    for key, page, name in (("1", "DEVICE", "device"), ("2", "TASKS", "tasks"),
                            ("3", "SERVICES", "services"), ("1", "DEVICE", "return"),
                            ("r", "DEVICE", "refresh"), ("0", "HOME", "back")):
        vm.key(key)
        mode = vm.wait("PC ")
        if key in ("1", "r") and len(samples) != 1 and mode.startswith("PC READ "):
            count = 1 if key == "1" else 2
            require(mode == f"PC READ count={count} source=/proc/meminfo", "invalid read")
            mode = vm.wait("PC ")
        require(mode == vm.mode, "display mode changed unexpectedly")
        line = vm.wait("PC ")
        if page == "DEVICE":
            require(line.startswith("PC DEVICE "), "missing device page")
            samples.append(sample(line))
        elif page in ("TASKS", "SERVICES") and vm.mode == "PC GUI":
            require(line.startswith("PC " + page + " ") and MARKER.fullmatch(line),
                    "missing graphical process fields")
        else:
            require(line == "PC " + page, "unexpected page")
        screen = vm.shot(name)
        if key != "r":
            changed(previous, screen)
        previous = screen
    first, repeated, refreshed = samples
    require(first["id"] == 1 and repeated == first and refreshed["id"] == 2
            and refreshed["ms"] > first["ms"] and refreshed["total"] == first["total"],
            "invalid sample retention or refresh")
    vm.sample = refreshed
    return dict(source, display=vm.mode, samples=samples)


def main(out):
    require(os.geteuid() != 0 and out.is_absolute() and out.resolve() == out, "expected offline lab")
    image, evidence = out / IMAGE, out / "evidence"
    require(evidence.is_dir() and not evidence.is_symlink() and not any(evidence.iterdir()),
            "expected fresh evidence directory")
    regular(image)
    before = digest(image)
    with VM(image, evidence) as vm:
        report = exercise(vm)
        for module in ("question_test", "visual"):
            if (HERE / (module + ".py")).is_file():
                importlib.import_module(module).run(vm, evidence)
        vm.shutdown()
    report.update(image_sha256=before, shutdown="guest-shutdown", physical="not_run")
    (evidence / "boot.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    if (HERE / "protection.py").is_file():
        importlib.import_module("protection").run(image, evidence, VM)
    rescue = HERE / "rescue.py"
    if rescue.is_file():
        subprocess.run([sys.executable, "-B", str(rescue), str(evidence)], check=True, timeout=240)
    if (HERE / "crash_probe.py").is_file():
        importlib.import_module("crash_probe").run(image, evidence, VM)
    if (HERE / "query.c").is_file():
        # A different initrd boots without the Live disk. State can only
        # survive between these two disposable, offline diagnostic guests.
        # 两次独立诊断启动共用临时状态卷，均不挂载正式 Live 镜像。
        importlib.import_module("state_lab").run(out, evidence)
    require(digest(image) == before, "primary image changed")
    # Publish the expected digest separately from the compressed archive.
    # 在构建日志中单独给出原始盘摘要，便于解包后复核。
    print("PAOS_LIVE_IMAGE_SHA256=" + before)
    print("PASS PC Live QEMU UEFI removable USB, keyboard, display, refresh and guest poweroff")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
