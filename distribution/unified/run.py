"""Unprivileged, isolated system acceptance. No credential injection on boot.
无特权的隔离整机验收。开机不再注入身份材料。
"""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

from ..resident import run as lab
from ..constellation.machines import require, remaining, local, MIB
from . import audit, lifetime, provision

MODES = ("once", "smoke", "reconnect", "endurance")
DEMO_MODES = ("showcase",)
NOTE_MODES = ("save-note", "reopen-note")
FILE_MODES = ("save-file", "reopen-file")
REOPEN = {"reopen-note": "save-note", "reopen-file": "save-file"}
FILE_DISABLE = ("f8", "n", *"demo", "f6", *"paos", "f6", "f9", *("down",)*4, "d")
WINDOW_MODES = ("interactive", "workspace")
DESK_MODES = WINDOW_MODES + DEMO_MODES + NOTE_MODES + FILE_MODES
INTERACTIVE_TASKS = 100
APPS = {"f1": "home", "f2": "notes", "f3": "insights", "f4": "devices", "f5": "files",
        "f8": "documents", "f9": "apps"}
APP_KEYS = (*"abcdefghijklmnopqrstuvwxyz0123456789", "spc", "backspace",
            "up", "down", "left", "right", "esc")
SHOWCASE = ("f1", "1", "p", "a", "o", "s", "esc", "esc", "a", "y", "ret",
            "f3", "f4", "f5", "left", "right", "f2", "esc", "esc", "9", "q")
SPAN, TASKS = 8 * 3600, 49
TASK_COUNTS = {"once": 1, "endurance": TASKS, "smoke": 2, "reconnect": 2,
               "showcase": 1, **dict.fromkeys(NOTE_MODES + FILE_MODES, 1)}
IMAGE = "paos-live-x86_64.img"


def schedule(mode, allowed):
    if mode in WINDOW_MODES:
        require(allowed is False, "workspace requires access off")
        return ()
    if mode == "showcase":
        return SHOWCASE
    if mode in NOTE_MODES + FILE_MODES:
        require(allowed is False, "storage trial requires access off")
        if mode in NOTE_MODES:
            keys = ("f2", *"paos", "f6", "f7", "f7") if mode == "save-note" else ("f2",)
        else:
            keys = (*FILE_DISABLE, "f8", "e", "f8", "o") if mode == "save-file" else ("f8", "o")
        return (*keys, "esc", "esc", "a", "y", "ret", "r", "q")
    prefix = () if allowed else ("a", "y")
    if mode == "smoke":
        return (() if allowed else ("ret",)) + prefix + (
            "ret", "9", "p", "w", "ret", "9", "o", "n", "n", "r", "ret", "q")
    if mode == "endurance":
        return prefix + ("ret",) * TASKS + ("9", "q")
    if mode == "reconnect":
        return prefix + ("ret", "ret", "ret", "9", "q")
    require(mode == "once", "mode")
    return ("9",) + prefix + ("ret", "9", "q")


def native_args(args, role):
    result = []
    items = iter(args)
    for item in items:
        if item == "-fw_cfg":
            next(items)
        elif item == "-device":
            device = next(items)
            if role != "edge" or not device.startswith("usb-kbd,"):
                result.extend([item, device])
        else:
            result.append(item)
    require(not any("opt/paos/" in x or "fw_cfg" in x for x in result), "injected role")
    return result


# Only these worker failures can occur before Desktop readiness.
# 仅接收桌面就绪前可能发生的工作进程故障。
_STARTUP_CODES = {
    "RuntimeError": None,  # Original guest had no detailed code. / 旧来宾无细分码。
    "LaunchFailure": "ASSISTANT_LAUNCH",
    "ReadyTimeout": "ASSISTANT_READY_TIMEOUT",
    "WorkerExited": "ASSISTANT_EXIT",
    "BookExit": "ASSISTANT_EXIT_BOOK",
    "FixtureExit": "ASSISTANT_EXIT_FIXTURE",
    "RatingExit": "ASSISTANT_EXIT_RATING",
    "ReceiptMismatch": "ASSISTANT_RECEIPT",
    "WorkerIOFailure": "ASSISTANT_IO",
    "BalanceFailure": "ASSISTANT_IO",
}


class AssistantStartupError(RuntimeError):
    """Startup failed before the first claim. / 首次领取前助理启动失败。"""

    def __init__(self, code=None):
        super().__init__()
        self.code = code if code == "ASSISTANT_UNKNOWN" or code in _STARTUP_CODES.values() else None


class DesktopWindow:
    """Local VGA snapshots and one key per acknowledgement. / 本地显存快照，逐键应答。"""

    def __init__(self, stack):
        display = os.environ.get("DISPLAY", "")
        require(re.fullmatch(r":[0-9]{1,5}(?:[.][0-9]{1,2})?", display), "local X display required")
        import tkinter as tk

        class LocalTk(tk.Tk):
            def readprofile(self, *args):
                pass  # Skip profile scripts. / 不执行用户配置脚本。

        self.root = LocalTk(screenName=display)
        stack.callback(self.root.destroy)
        self.root.withdraw()
        self.root.title("PAOS · Full + Edge + Micro")
        self.view = tk.Label(self.root)
        self.view.pack()
        self.value = tk.StringVar(self.root)
        self.closing = False
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.released = None
        self.held = set()
        self.keys = ()
        self.root.bind("<KeyPress>", self.press)
        self.root.bind("<KeyRelease>", self.release)

    def release(self, event):
        # X11 auto-repeat delivers a release/press pair with the same timestamp.
        # X11 自动连发会产生同一时间戳的松开、按下事件。
        self.held.discard(event.keycode)
        self.released = (event.keycode, event.time)

    def press(self, event):
        held = event.keycode in self.held
        self.held.add(event.keycode)
        if held or self.released == (event.keycode, event.time):
            return
        key = {"Return": "ret", "Escape": "esc", "space": "spc"}.get(event.keysym, event.keysym.lower())
        if key in self.keys and not event.state & 0x0c and len(self.held) == 1:
            self.value.set(key)

    def close(self):
        self.closing = True
        self.value.set("")

    def read(self, path, keys, until):
        import tkinter as tk

        self.frame = tk.PhotoImage(master=self.root, file=str(path), format="ppm")
        self.view.configure(image=self.frame)
        if self.root.state() == "withdrawn":
            self.root.deiconify()
        self.root.update()  # Drain queued input before arming. / 启用前清空积压输入。
        delay = int((until - time.monotonic()) * 1000)
        if self.closing or delay <= 0:
            return ""

        self.keys = keys
        timer = self.root.after(delay, self.value.set, "")
        try:
            self.root.wait_variable(self.value)
            return self.value.get() if time.monotonic() < until else ""
        finally:
            self.keys = ()
            self.root.after_cancel(timer)


class Trial(lab.Trial):
    def __init__(self, stack, folder, dest, volumes, mode, before):
        self.prior = before["completed"]
        super().__init__(stack, folder, dest, volumes, "smoke", before["boots"], before["devices"])
        self.completed, self.allowed = self.prior, before["allowed"]
        self.mode, self.keys = mode, schedule(mode, self.allowed)
        self.COLLECT_SECONDS = lifetime.COLLECT_MARGIN_SECONDS + (SPAN if mode == "endurance" else 0)
        self.deadline = None
        self.health = self.found = self.paired = 0
        self.disconnect_health = None
        self.app = "closed"
        self.may_redirect = False
        self.page = 1
        self.history_number = self.prior
        self.closing = False

    def boot(self, usb, elf):
        self.deadline = time.monotonic() + lifetime.STARTUP_SECONDS
        super().boot(usb, elf)
        remaining(self.deadline)

    def open_control(self, host):
        return lab.fabric.Control(self.stack, host, deadline=self.deadline)

    def collect(self, guests):
        # The collector, all QMP channels and the scheduler share one deadline.
        # 采集器、各 QMP 通道和调度器共用一个截止时间。
        start = time.monotonic()
        require(self.deadline is None or start < self.deadline, "startup deadline expired")
        self.deadline = start + self.COLLECT_SECONDS
        for control in self.control.values():
            control.deadline = self.deadline
        super().collect(guests, deadline=self.deadline)

    def launch_guest(self, role, args, root, fds):
        remaining(self.deadline)
        if role == "edge":
            source = "/proc/self/fd/" + str(fds[0])
            args = [s.removesuffix(source) + f"/proc/self/fd/{self.edge}" if s.endswith("=" + source)
                    else s for s in args]
            fds[0] = self.edge
        return super().launch_guest(role, native_args(args, role), root, fds)

    def ready(self, role, event):
        tag = "READY" if role == "desktop" else "EDGE"
        match = re.fullmatch(fr"{tag} {self.epoch+1} ([0-9a-f]{{16}}) 1 {self.prior}", event)
        require(match is not None, "boot counters")
        if not self.epoch:
            require(match[1] not in self.devices.values(), "device collision")
            self.devices[role] = match[1]
        require(self.devices.get(role) == match[1], "device changed")
        if role == "desktop":
            self.start(role)
        else:
            self.stage[role] = "identified"

    def react(self, role, line):
        # Classify only known pre-ready failures. Do not print guest text.
        # 只区分就绪前的已知故障，禁止输出原始来宾内容。
        if role == "desktop" and self.stage[role] == "init":
            match = re.fullmatch(r"RESIDENT FAIL assistant-[0-9]{1,6} ([A-Za-z]{1,32})", line)
            if match and match[1] in _STARTUP_CODES:
                raise AssistantStartupError(_STARTUP_CODES[match[1]])
            if line.startswith("RESIDENT FAIL "):
                code = line.removeprefix("RESIDENT FAIL ")
                if code == "ASSISTANT_UNKNOWN" or code in _STARTUP_CODES.values():
                    raise AssistantStartupError(code)
        if line.startswith("UNIFIED "):
            require(role == "edge" and self.stage[role] == "ready", "health stage")
            if line == "UNIFIED PEER FOUND":
                self.found += 1
            elif line == "UNIFIED PEER PAIRED":
                self.paired += 1
            else:
                require(self.health < 32 and re.fullmatch(
                    fr"UNIFIED EDGE HEALTH {self.health+1} (NORMAL|LOW)", line), "health")
                self.health += 1
            return
        if line.startswith("RESIDENT PEER DONE "):
            require(line == f"RESIDENT PEER DONE {self.completed-self.prior}", "peer tasks")
            # Base parser expects exactly one comparison per previous boot.
            # 旧验证器假设历史每次启动仅有一项任务。
            line = f"RESIDENT PEER DONE {self.completed-self.epoch}"
        super().react(role, line)

    def result(self, event):
        if event.startswith("DESK "):
            if self.may_redirect and event == "DESK apps":
                self.app = "apps"
            else:
                require(self.mode in DESK_MODES and self.pending == event, "unexpected application")
            self.may_redirect = False
            self.advance("DESK-" + self.app)
            return
        if event.startswith("HISTORY "):
            require(self.pending == event, "unexpected history position")
            self.advance("HISTORY")
            return
        super().result(event)

    def interactive_key(self, event):
        confirming = event == "CONFIRM"
        fallback = "n" if confirming else "esc" if self.app != "closed" else "q"
        if fallback == "q" and self.allowed:
            fallback = "r"
        # Stop before the worker's comparison reserve can run out. Keep DONE strict.
        # 在助理比较额度耗尽之前退出，仍严格校验 DONE 应答。
        if (self.closing or self.index >= 200 or self.completed - self.prior >= INTERACTIVE_TASKS
                or (self.completed == 512 and self.allowed)
                or remaining(self.deadline) <= lifetime.SHUTDOWN_SECONDS):
            self.closing = True
            return fallback
        until = min(self.deadline - lifetime.SHUTDOWN_SECONDS,
                    time.monotonic() + (20 if confirming else 120))
        if confirming:
            keys = ("y", "n")
        elif self.app != "closed":
            keys = (*APPS, *APP_KEYS)
            if self.app in ("notes", "documents"):
                keys += ("f6", "f7")
        else:
            keys = (*APPS, *"123456789arq", "ret", *(("o", "n") if self.page == 9 else ()))
            if self.completed == 512:
                keys = tuple(key for key in keys if key not in ("a", "ret"))
        # Reuse the validated QMP capture in private tmpfs only. / 仅在私有内存目录保存交互帧。
        saved, self.output = self.output, self.folder
        try:
            self.screen(event)
        finally:
            self.output = saved
        path = self.folder / f"{self.index:03d}-{event.lower()}.ppm"
        try:
            key = self.window.read(path, keys, until)
        finally:
            path.unlink()
        if self.window.closing or not key or time.monotonic() >= until:
            self.closing = self.window.closing or not confirming
            return fallback
        require(key in keys, "unsupported key")
        if key == "q" and self.app == "closed" and self.allowed:
            self.closing = True
            return "r"
        return key

    def demo_action(self, event):
        if event == "DONE":
            self.history_number = self.completed
        if self.mode in WINDOW_MODES:
            key = self.interactive_key(event)
        else:
            require(self.index < len(self.keys), "unexpected demo action")
            self.screen(event)
            key = self.keys[self.index]
        if key in APPS or self.app != "closed":
            self.page = 1
            target = APPS.get(key)
            if self.app == "home" and key in ("1", "2", "3", "4"):
                target = APPS[f"f{int(key)+1}"]
            # Only a launch can redirect to the app manager. Scripted denial must be exact.
            # 仅启动操作可转到应用管理，脚本必须精确验证停用拦截。
            self.may_redirect = self.mode in WINDOW_MODES and target not in (None, "apps", "home")
            if self.mode == "save-file" and self.index == len(FILE_DISABLE):
                self.app = "apps"
            elif target:
                self.app = target
            elif key == "esc":
                self.app = "closed" if self.app == "home" else "home"
            self.pending = "DESK " + self.app
        elif key in tuple("123456789"):
            self.page = int(key)
            self.history_number = self.completed
            self.pending = "PAGE " + key
        elif key in ("o", "n") and self.page == 9 and event != "CONFIRM":
            delta = -1 if key == "o" else 1
            self.history_number = min(self.completed, max(1, self.history_number + delta))
            self.pending = f"HISTORY {self.history_number} {self.completed}"
        else:
            self.pending = {"a": "ALLOWED" if self.allowed else "CONFIRM",
                            "y": "ALLOWED", "n": "DENIED", "r": "REVOKED", "q": "STOP",
                            "ret": "DONE" if self.allowed else "DENIED"}[key]
        remaining(self.deadline)
        self.index += 1
        lab.press(self.control["desktop"], key)
        remaining(self.deadline)

    def advance(self, event):
        remaining(self.deadline)
        if self.mode in DESK_MODES:
            self.demo_action(event)
            return
        if event in ("READY", "CONFIRM", "PAGE-9", "REVOKED", "DENIED", "WORKER", "PANEL", "HISTORY"):
            self.screen(event)
        require(self.index < len(self.keys), "unexpected action")
        key = self.keys[self.index]
        self.pending = {"a": "CONFIRM", "y": "ALLOWED", "r": "REVOKED", "9": "PAGE 9",
                        "w": "WORKER", "p": "PANEL", "q": "STOP",
                        "o": f"HISTORY {self.completed-1} {self.completed}",
                        "n": f"HISTORY {self.completed} {self.completed}",
                        "ret": "DONE" if self.allowed else "DENIED"}[key]
        count = self.completed - self.prior
        if self.mode == "endurance" and event == "DONE":
            print(json.dumps({"task": count, "offset_ms": self.span_ms}), flush=True)
            if key == "ret":
                due = self.first + SPAN * count / (TASKS - 1)
                require(due < self.deadline, "task outside collection window")
                while (delay := due - time.monotonic()) > 0:
                    require(self.micro.poll() is None and all(p.poll() is None
                            for p in self.guests.values()), "guest stopped while idle")
                    time.sleep(min(delay, 5, remaining(self.deadline)))
        if self.mode == "reconnect" and count == 1:
            require(event in ("DONE", "ERROR") and key == "ret", "unexpected reconnect")
            restore = event == "ERROR"
            if not restore:
                self.disconnect_health = self.health
                self.pending = "ERROR"
            remaining(self.deadline)
            self.control["edge"].execute("set_link", name="lan", up=restore)
            time.sleep(min(5 if restore else 10, remaining(self.deadline)))
        remaining(self.deadline)
        self.index += 1
        lab.press(self.control["desktop"], key)
        remaining(self.deadline)

    def observe(self):
        self.collect(self.guests)
        require(self.micro is not None and self.micro.poll() is None, "Micro stopped")
        require((self.mode in WINDOW_MODES or self.index == len(self.keys)) and all(stage in ("exit", "poweroff")
                for stage in self.stage.values()), "incomplete shutdown")
        expected = self.completed - self.prior if self.mode in WINDOW_MODES else TASK_COUNTS[self.mode]
        require(len(self.stamps) == expected and (0 < self.paired <= self.found if expected
                else self.paired == 0), "missing joint receipt")
        if self.mode in NOTE_MODES + FILE_MODES:
            require(not self.allowed, "storage trial missing revocation")
        if self.mode == "reconnect":
            require(self.offline_errors == 1 and self.health > self.disconnect_health
                    and self.paired >= 2, "missing reconnection")
        if self.mode == "endurance":
            require(self.span_ms >= SPAN * 1000 and all(0 < b-a <= 720000
                    for a, b in zip(self.stamps, self.stamps[1:])), "insufficient endurance")
        return dict(mode=self.mode, tasks=expected, denials=self.denied, health=self.health,
                    pairings=self.paired, offsets_ms=self.stamps, span_ms=self.span_ms)


def digest(fd):
    info = os.fstat(fd)
    require(info.st_size == 32 * MIB and stat.S_ISREG(info.st_mode), "state size")
    h = hashlib.sha256()
    for at in range(0, info.st_size, MIB):
        buf = os.pread(fd, MIB, at)
        require(len(buf) == MIB, "short state")
        h.update(buf)
    return h.hexdigest()


def _canonical(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode("ascii")


def write(path, value):
    with open(path, "xb", opener=lambda p, f: os.open(p, f, 0o600)) as stream:
        stream.write(_canonical(value))
        stream.flush()
        os.fsync(stream.fileno())


@contextmanager
def locked(root, fresh):
    if fresh:
        require(root.is_absolute() and root.resolve() == root, "new absolute private directory")
        root.mkdir(mode=0o700)
    local(root, directory=True)
    info = root.stat()
    require(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.geteuid(), "private root")
    with open(root / "lock", "xb" if fresh else "rb", opener=lambda p, f: os.open(
            p, f | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)) as lock:
        saved = os.fstat(lock.fileno())
        require(saved.st_mode == stat.S_IFREG | 0o600 and saved.st_uid == os.geteuid()
                and saved.st_nlink == 1 and os.path.samestat(saved, (root / "lock").lstat()), "lock file")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            require(os.path.samestat(info, os.fstat(fd)), "directory changed")
            require(not os.path.lexists(root / "pending"), "pending launch, inspect without replay")
            require(not os.path.lexists(root / "next"), "incomplete checkpoint")
            yield fd
        finally:
            os.close(fd)


def _evidence(root, state, *, workspace, mode="save-note", raw=None):
    if raw is None:
        folder = root / f"launch-{state['boots']:02d}"
        local(folder, directory=True)
        info = folder.lstat()
        require(info.st_mode == stat.S_IFDIR | 0o700 and info.st_uid == os.geteuid(), "launch owner")
        path = folder / "evidence.json"
        require(0 < local(path) <= 4096, "launch evidence")
        info = path.lstat()
        require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid(), "evidence owner")
        raw = path.read_bytes()
    require(type(raw) is bytes and 0 < len(raw) <= 4096, "launch evidence")
    data = json.loads(raw)
    fields = {"allowed", "boots", "build", "completed", "denials", "health", "mode",
              "offsets_ms", "pairings", "reports", "span_ms", "tasks"}
    if workspace:
        fields.add("publication")
    require(type(data) is dict and data.keys() == fields
            and raw == _canonical(data)
            and data["build"] == state["build"] and data["allowed"] is False
            and all(type(data[k]) is int and data[k] >= 0 for k in
                    ("boots", "completed", "reports", "tasks", "denials", "health", "pairings", "span_ms"))
            and data["boots"] == state["boots"] and data["reports"] == data["completed"] == state["completed"]
            and data["tasks"] <= min(INTERACTIVE_TASKS, data["completed"])
            and (data["boots"] > 1 or data["tasks"] == data["completed"])
            and bool(data["pairings"]) == bool(data["tasks"])
            and type(data["offsets_ms"]) is list and len(data["offsets_ms"]) == data["tasks"]
            and all(type(n) is int and 0 <= n <= data["span_ms"] for n in data["offsets_ms"])
            and data["offsets_ms"] == sorted(data["offsets_ms"])
            and (data["offsets_ms"] or [0])[0] == 0
            and (data["offsets_ms"] or [0])[-1] == data["span_ms"],
            "inconsistent launch evidence")
    if workspace:
        require(data["mode"] in WINDOW_MODES and data["publication"] == "checkpoint.json"
                and state["workspace"] == hashlib.sha256(raw).hexdigest(), "workspace evidence")
    else:
        require(mode in NOTE_MODES + FILE_MODES and data["mode"] == mode
                and data["tasks"] == 1 and data["denials"] == 0 and data["offsets_ms"] == [0]
                and data["span_ms"] == 0, "expected storage evidence")


def prior(root, pin):
    path = root / "checkpoint.json"
    require(0 < local(path) <= 2048, "checkpoint")
    info = path.lstat()
    require(info.st_mode == stat.S_IFREG | 0o600 and info.st_uid == os.geteuid(), "checkpoint owner")
    raw = path.read_bytes()
    record = json.loads(raw)
    fields = {"build", "boots", "completed", "allowed", "devices", "pins"}
    require(type(record) is dict and record.keys() in (fields, fields | {"workspace"})
            and raw == _canonical(record),
            "checkpoint shape")
    for name, length in (("devices", 16), ("pins", 64)):
        items = record[name]
        require(type(items) is dict and items.keys() == lab.ROLES.keys()
                and all(type(v) is str and re.fullmatch("[a-f0-9]{%d}" % length, v)
                        for v in items.values()) and len(set(items.values())) == 2,
                "checkpoint binding")
    require(type(pin) is str and re.fullmatch("[a-f0-9]{64}", pin)
            and record["build"] == pin and type(record["boots"]) is int and 1 <= record["boots"] < 32
            and type(record["completed"]) is int and 0 <= record["completed"] <= 512
            and type(record["allowed"]) is bool and record["devices"].keys() == lab.ROLES.keys(),
            "invalid checkpoint")
    if "workspace" in record:
        require(not record["allowed"] and type(record["workspace"]) is str
                and re.fullmatch("[a-f0-9]{64}", record["workspace"]), "workspace checkpoint")
        _evidence(root, record, workspace=True)
    else:
        require(record["boots"] <= record["completed"], "invalid checkpoint")
    return record


def check_reader(cli, bundle, artifacts):
    require(cli.is_absolute() and cli.resolve(strict=True) == cli and cli.is_file()
            and os.access(cli, os.X_OK) and 0 < cli.stat().st_size <= 128 * MIB,
            "expected trusted local Core reader")
    with cli.open("rb") as stream:
        expected = hashlib.file_digest(stream, "sha256").hexdigest() + "  ./bin/paos"
    for role in ("full", "edge"):
        path = role + "/components.sha256"
        data = (bundle / path).read_bytes()
        require(hashlib.sha256(data).hexdigest() == artifacts[path]["sha256"]
                and data.decode("utf-8").splitlines().count(expected) == 1, "wrong Core reader")


def run(bundle, pin, cli, root, *, approve, fresh=False, mode="once"):
    from . import pc_preflight

    require(approve is True and mode in MODES + DESK_MODES and type(fresh) is bool and os.geteuid() != 0,
            "explicit approval, non-root Linux")
    require(root.is_absolute() and bundle.is_absolute() and root.resolve() == root
            and bundle.resolve() == bundle and not root.is_relative_to(bundle)
            and not bundle.is_relative_to(root) and not any(
                (p / ".git").exists() or (p / IMAGE).exists() or (p / "manifest.json").exists()
                for p in root.parents), "private state outside artifact and source trees")
    require(pc_preflight.verify_complete(bundle, pin) == pin, "build verification")
    require(mode not in ("endurance", *REOPEN.values(), *DEMO_MODES) or fresh, "fresh enrollment required")
    require(mode not in REOPEN or not fresh, "existing storage checkpoint required")
    manifest = (bundle / "manifest.json").read_bytes()
    require(hashlib.sha256(manifest).hexdigest() == pin, "manifest changed")
    artifacts = json.loads(manifest)["artifacts"]
    check_reader(cli, bundle, artifacts)
    disks = root / "volumes"
    with ExitStack() as session:
        display = DesktopWindow(session) if mode in WINDOW_MODES else None
        directory = session.enter_context(locked(root, fresh))
        from . import cutover
        cutover.guard(root)
        require(not os.path.lexists(root / "demo-final.json"), "finalized demo")
        window = provision.LaunchWindow("once" if mode in DESK_MODES else mode)
        state = (dict(build=pin, completed=0, allowed=False, devices={}, boots=0,
                      pins=provision.create(disks, window=window))
                 if fresh else prior(root, pin))
        if not fresh:
            cutover.guard(root, state)
            require(("workspace" in state) == (mode in WINDOW_MODES), "workspace mode mismatch")
        if mode in REOPEN:
            require(state["boots"] == state["completed"] == 1 and not state["allowed"],
                    "expected first revoked checkpoint")
            _evidence(root, state, workspace=False, mode=REOPEN[mode])
        count = 0 if mode in WINDOW_MODES else TASK_COUNTS[mode]
        require(state["completed"] + count <= 512, "insufficient task balance")
        dest = root / f"launch-{state['boots']+1:02d}"
        with provision.open_pair(disks, state["pins"], fresh=fresh, window=window) as volumes:
            with ExitStack() as stack:
                usb = lab.snapshot(stack, bundle / "full" / IMAGE, 192 * MIB,
                                   artifacts["full/" + IMAGE]["sha256"])
                edge = lab.snapshot(stack, bundle / "edge" / IMAGE, 192 * MIB,
                                    artifacts["edge/" + IMAGE]["sha256"])
                micro = stack.enter_context(os.fdopen(os.memfd_create("indicator"), "w+b"))
                elf = lab.firmware(bundle / "micro/indicator.elf")
                require(hashlib.sha256(elf).hexdigest() == artifacts["micro/indicator.elf"]["sha256"],
                        "Micro image changed")
                micro.write(elf)
                micro.seek(0)
                folder = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/dev/shm"))).resolve()
                for role in lab.ROLES:
                    (folder / role).mkdir(mode=0o700)
                trial = Trial(stack, folder, dest, volumes, mode, state)
                trial.window = display
                trial.edge = edge
                window.recheck()
                dest.mkdir(mode=0o700)
                write(root / "pending", {"boot": state["boots"]+1})
                os.fsync(directory)
                window.recheck()
                trial.boot(usb, micro.fileno())
                result = trial.observe()
            for fd in volumes.values():
                os.fsync(fd)
            state["pins"] = {name: digest(fd) for name, fd in volumes.items()}
        check_reader(cli, bundle, artifacts)
        observed = audit.inspect_pair(disks, cli, pins=state["pins"])
        state.update(boots=state["boots"] + 1, completed=trial.completed, allowed=trial.allowed)
        require(observed == dict(boots=state["boots"], completed=trial.completed,
                                 reports=trial.completed, allowed=trial.allowed), "inconsistent volumes")
        final = mode in DEMO_MODES or (mode in WINDOW_MODES and trial.allowed)
        terminal = "demo-final.json" if final else "checkpoint.json"
        result.update(observed, build=pin)
        if mode in WINDOW_MODES:
            result["publication"] = terminal
        write(dest / "evidence.json", result)
        if mode in WINDOW_MODES:
            state.pop("workspace", None)
            if not final:
                # Bind the audited launch, keeping the binding stable across offline renewal.
                # 绑定已核验的启动证据，离线续期时保持此绑定。
                state["workspace"] = hashlib.sha256(_canonical(result)).hexdigest()
                _evidence(root, state, workspace=True)
                evidence_dir = os.open(dest, os.O_DIRECTORY | os.O_NOFOLLOW)
                try:
                    os.fsync(evidence_dir)
                finally:
                    os.close(evidence_dir)
        write(root / "next", state)
        os.replace(root / "next", root / terminal)
        os.fsync(directory)
        (root / "pending").unlink()
        os.fsync(directory)
        return result


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("pin")
    parser.add_argument("cli", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--approve", action="store_true", required=True)
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--mode", choices=MODES + DESK_MODES, default="once")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        result = run(**vars(args))
    except Exception as exc:
        fault = exc.__traceback__
        while fault.tb_next:
            fault = fault.tb_next
        detail = (exc.code,) if type(exc) is AssistantStartupError and exc.code else ()
        print("UNIFIED STOP", type(exc).__name__, Path(fault.tb_frame.f_code.co_filename).name,
              fault.tb_lineno, *detail, "inspect before retry / 先核验再操作", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
