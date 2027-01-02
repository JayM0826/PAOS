"""Full local seat, no host command channel. / Full 本机操作席，无宿主命令通道。"""
from hashlib import sha256
import os
import re
from pathlib import Path
import select
import struct
import sys
import time

from .service import Runtime, Supervisor, require
from sdk.preview.planner import plan
from sdk.preview.pinyin import decode

APPS = (("monitor", "Resource monitor", "resources.read", "resource.monitor"),
        ("process", "Process count", "process.read", "probe.process"))
KEYS = {2: "1", 3: "2", 34: "g", 19: "r", 47: "v", 35: "h", 16: "q"}


for first, letters in ((16, "qwertyuiop"), (30, "asdfghjkl"), (44, "zxcvbnm")):
    KEYS.update(enumerate(letters, first))
KEYS.update({1: "esc", 14: "backspace", 28: "enter", 57: " "})


def provision(service, directory):
    installed = {item["id"]: item for item in service.handle(["tools"])}
    for name, _, cap, tool in APPS:
        path = directory / (name + ".paos")
        pin = sha256(path.read_bytes()).hexdigest()
        app = "org.example." + name
        if app not in installed:
            service.handle(["install", pin, "0"], path)
        current = service.store.get(app)
        require((current["id"], current["cap"], current["tool"], current["pin"])
                == (app, cap, tool, pin))


def display_result(report):
    if not report:
        return "No samples yet", ""
    match = re.fullmatch(r"cpu=([0-9]+) memory_mib=([0-9]+) storage_mib=([0-9]+) "
                         r"delta_memory_mib=(na|-?[0-9]+) delta_storage_mib=(na|-?[0-9]+)", report)
    if match:
        cpu, mem, disk, dm, ds = match.groups()
        change = "" if "na" in (dm, ds) else f"   Change {int(dm):+d} / {int(ds):+d} MiB"
        return f"{cpu} CPUs   Free memory {mem} MiB", f"App space {disk} MiB" + change
    match = re.fullmatch(r'process[.]json [{]"processes":([0-9]+)[}]', report)
    if match:
        return f"{match[1]} visible processes", ""
    return "Unsupported report", ""


class Seat:
    def __init__(self, service, mode):
        require(mode in ("ram", "disk"))
        self.service = service
        self.mode = mode
        self.index = self.offset = 0
        self.expires = {}
        self.page = "home"
        self.goal = ""
        self.invalid = False
        self.steps = []
        self.results = []

    @property
    def app(self):
        return "org.example." + APPS[self.index][0]

    def reports(self):
        return self.service.handle(["history", self.app])

    def request(self):
        try:
            return decode(self.goal)
        except ValueError:
            return self.goal

    def propose(self):
        rows = plan(self.service.handle(["tools"]), self.request())
        allowed = {("org.example." + name, cap, tool) for name, _, cap, tool in APPS}
        require(all((r["id"], r["cap"], r["tool"]) in allowed for r in rows))
        return rows

    def execute_once(self):
        # The seat is the exclusive writer. Preserve a separate manual grant.
        # 桌面是唯一写入端，已有手动授权独立保留。
        steps, self.steps = self.steps, []
        self.page = "result"
        self.complete = False
        self.results = []
        require(steps and self.propose() == steps)
        for row in steps:
            app = row["id"]
            existing = self.expires.get(app, 0) > time.monotonic()
            try:
                if not existing:
                    self.service.handle(["grant", app, "owner", "-", "60"])
                self.service.handle(["grant", app, "ai", "-", "60"])
                report = self.service.handle(["call", row["tool"], row["pin"]])
                self.results.append((row["tool"], display_result(report)))
            finally:
                self.service.handle(["revoke", app, "ai" if existing else "owner"])
        self.complete = True
        return "RESULT"

    def prompt(self, key):
        if key == "esc":
            self.page, self.goal, self.steps, self.results = "home", "", [], []
            self.offset = 0
            self.invalid = False
            return "BACK"
        if self.page == "edit":
            if self.invalid:
                if key == "backspace":
                    self.invalid = False
                    self.goal = ""
                    return "EDIT"
                return "INVALID"
            if key == "enter":
                try:
                    self.steps = self.propose()
                except ValueError:
                    return "INVALID"
                self.page = "plan"
                return "PLAN"
            if key == "backspace":
                self.goal = self.goal[:-1]
            elif len(key) == 1 and key in "abcdefghijklmnopqrstuvwxyz ":
                if len(self.goal) >= 48:
                    self.invalid = True
                    return "INVALID"
                self.goal += key
            else:
                self.invalid = True
                return "INVALID"
            return "EDIT"
        if self.page == "plan" and key == "y":
            return self.execute_once()
        return "IGNORED"

    def key(self, key):
        if self.page != "home":
            return self.prompt(key)
        if key == "t":
            self.page = "edit"
            return "EDIT"
        app = self.app
        if key in ("1", "2"):
            self.index, self.offset = int(key) - 1, 0
            return "SELECTED"
        if key == "h":
            self.offset = (self.offset + 1) % max(1, len(self.reports()))
            return "HISTORY"
        if key == "g":
            self.expires.pop(app, None)
            until = time.monotonic() + 300
            self.service.handle(["grant", app, "owner", "-", "300"])
            self.expires[app] = until
            return "GRANTED"
        if key == "v":
            self.service.handle(["revoke", app, "owner"])
            self.expires.pop(app, None)
            return "REVOKED"
        if key == "r":
            try:
                self.service.broker.authorize(self.service.store.get(app), "owner")
            except ValueError:
                self.expires.pop(app, None)
                return "DENIED"
            self.service.handle(["run", app])
            self.offset = 0
            return "DONE"
        return "EXIT" if key == "q" else "IGNORED"

    def draw(self, screen, event):
        reports = self.reports()
        if self.page != "home":
            request = self.request()
            zh = not request.isascii()
            if self.page == "edit":
                title = "Ask PAOS"
                lines = ["OFFLINE   /   Read-only tasks", "", self.goal + "_",
                         request if zh else "", "Try:  show memory",
                         "中文拼音   neicun he jincheng", "",
                         "Enter  Review plan     Esc  Cancel"]
                status = "Type a supported request" if event != "INVALID" else "Invalid request - edit or cancel"
                if zh:
                    status = "按回车预览计划" if event != "INVALID" else "无效输入   请修改或取消"
                if self.invalid:
                    status = "Invalid input - Backspace clears the request"
            elif self.page == "plan":
                title = "确认任务" if zh else "Review task"
                lines = [request, ""]
                for n, row in enumerate(self.steps, 1):
                    lines.extend([f'{n}   {row["tool"]}   /   {row["cap"]}', "    SHA256 " + row["pin"][:16]])
                lines += ["", "Y  Allow once and run     Esc  Cancel"]
                status = "Owner + AI read for this task only. Reports are saved."
            else:
                title = "任务结果" if zh else "Task results"
                lines = []
                for tool, pair in self.results:
                    if zh:
                        label = "系统资源" if tool == "resource.monitor" else "进程数量"
                        pair = tuple(line.replace("Free memory", "可用内存")
                                     .replace("App space", "应用空间")
                                     .replace("visible processes", "个进程") for line in pair)
                        tool = label + "   /   " + tool
                    lines.extend([tool, *pair, ""])
                lines.append("Esc  返回应用" if zh else "Esc  Back to apps")
                status = ("Completed   /   Delegation ended" if self.complete else "Stopped - check saved reports")
            if zh and self.page == "plan":
                lines[-1] = "Y  单次授权并运行    Esc  取消"
                status = "Owner + AI   仅限本次只读   保存报告"
            if zh and self.page == "result":
                status = "已完成   本次委托结束" if self.complete else "任务停止   查看报告"
            screen.draw(title, lines, status)
            return len(reports)
        self.offset %= max(1, len(reports))
        result = display_result(reports[-1-self.offset] if reports else "")
        remaining = int(self.expires.get(self.app, 0) - time.monotonic() + 0.999)
        access = "Owner read / %ds" % remaining if remaining > 0 else "Locked"
        status = {"DENIED": "Access denied", "DONE": "Task completed",
                  "EXIT": "Powering off"}.get(event, event.title())
        screen.draw(APPS[self.index][1], [
            "1  Resource monitor     2  Process count",
            "Storage   " + ("RAM session" if self.mode == "ram" else "Private volume"),
            "Access    " + access, "Reports   %d retained" % len(reports),
            "Latest result" if not self.offset else "History  -%d" % self.offset,
            *result,
            "G  Grant 5 min    R  Run    V  Revoke",
            "H  History        Q  Power off     T  Ask PAOS"], status)
        return len(reports)


def desktop(service, screen, keyboard, mode):
    seat = Seat(service, mode)
    event = "READY"
    record = struct.Struct("llHHi")
    while True:
        count = seat.draw(screen, event)
        armed = time.monotonic_ns() // 1000
        print("PAOS450", event, "history=" + str(count), flush=True)
        if event == "EXIT":
            return
        while True:
            if not select.select([keyboard], [], [], 5 if seat.expires.get(seat.app, 0) > time.monotonic() else None)[0]:
                seat.draw(screen, event)
                continue
            raw = os.read(keyboard, record.size)
            require(len(raw) == record.size)
            sec, usec, kind, code, value = record.unpack(raw)
            if seat.page != "edit" and sec * 1000000 + usec < armed:
                continue
            if kind == 1 and value == 1 and (code in KEYS or
                    (seat.page == "edit" and code not in (42, 54))):
                try:
                    event = seat.key(KEYS.get(code, "unsupported"))
                except (ValueError, OSError):
                    event = "FAILED"
                break


if __name__ == "__main__":
    from .screen import Screen
    from ..assistant.keyboard import _open_keyboard
    os.umask(0o077)
    with Runtime("/state") as engine, Screen() as screen:
        supervisor = Supervisor(Path("/persist/apps"), engine)
        try:
            provision(supervisor, Path("/opt/preview"))
            with os.fdopen(_open_keyboard(), "rb", buffering=0) as device:
                desktop(supervisor, screen, device.fileno(), sys.argv[1])
        finally:
            supervisor.close()
