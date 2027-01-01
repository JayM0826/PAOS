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

APPS = (("monitor", "Resource monitor", "resources.read", "resource.monitor"),
        ("process", "Process count", "process.read", "probe.process"))
KEYS = {2: "1", 3: "2", 34: "g", 19: "r", 47: "v", 35: "h", 16: "q"}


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

    @property
    def app(self):
        return "org.example." + APPS[self.index][0]

    def reports(self):
        return self.service.handle(["history", self.app])

    def key(self, key):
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
        require(key == "q")
        return "EXIT"

    def draw(self, screen, event):
        reports = self.reports()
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
            "H  History        Q  Power off"], status)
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
            if sec * 1000000 + usec < armed:
                continue
            if kind == 1 and value == 1 and code in KEYS:
                try:
                    event = seat.key(KEYS[code])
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
