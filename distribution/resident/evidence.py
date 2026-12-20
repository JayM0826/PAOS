"""Offline resident serial and counter checks. / 常驻联验串口与计数离线核对。"""
import argparse
import json
import os
from pathlib import Path
import re
import stat

from ..fabric.evidence import _USB


MODES = ("smoke", "reconnect", "reboot", "soak")
IPS = {"desktop": "10.77.0.11", "edge": "10.77.0.13"}
TASKS = dict(smoke=2, reconnect=2, reboot=1, soak=100)
REPORT = {"mode", "enrollment", "devices", "boots", "reboots", "soak_passed", "elapsed_ms"}
BOOT = {"boot", "completed", "denied", "generation", "offline_errors", "completion_offsets_ms", "span_ms"}
HEX = re.compile("[a-f0-9]{16}")
POWER = re.compile(rb"(?:\[[ 0-9.]+\] )?reboot: Power down")
FORBIDDEN = (b"PAOS ", b"RESIDENT", b"FABRIC", b"Traceback", b"Kernel panic")


def require(ok):
    if not ok:
        raise ValueError("inconsistent resident evidence")


def regular(path, limit):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit
            and not getattr(info, "st_file_attributes", 0) & 0x400)
    return info


def read(path, limit):
    info = regular(path, limit)
    flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with open(path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())))
        raw = stream.read(limit + 1)
    require(len(raw) == info.st_size and raw.endswith(b"\n"))
    return raw


def entries(path, limit):
    require(not path.drive.startswith("\\\\") and ".." not in path.parts
            and path.resolve(strict=True) == path and stat.S_ISDIR(path.lstat().st_mode))
    names = set()
    with os.scandir(path) as files:
        for item in files:
            require(len(names) < limit)
            names.add(item.name)
    return names


def serial(path, role):
    raw = read(path, 1 << 20)
    require(raw.count(b"\n") <= 4096)
    # Firmware noise may precede INIT. Never search past an unexpected application event.
    # 只允许初始化之前出现固件杂音，不能跳过意外应用事件。
    usb = False
    events = []
    for frame in raw[:-1].split(b"\n"):
        line = frame.removesuffix(b"\r")
        require(len(line) < 65536)
        if events:
            events.append(line)
        elif b"BdsDxe: starting Boot" in line:
            require(not usb and _USB.fullmatch(line.decode("ascii")))
            usb = True
        elif line == f"PAOS INIT {role} {IPS[role]}".encode("ascii"):
            require(usb)
            events.append(line)
        else:
            require(not any(marker in line for marker in FORBIDDEN))
    if events and POWER.fullmatch(events[-1]):
        events.pop()
    require(len(events) >= 4 and events[-2:] == [b"RESIDENT STOP", f"PAOS EXIT {role} 0".encode()])
    return [line.decode("ascii") for line in events[1:-2]]


def actions(mode, epoch):
    grant = ["CONFIRM", "ALLOWED"]
    if mode == "smoke":
        return ["DENIED", *grant, "DONE 1", "WORKER", "PANEL", "DONE 2",
                *(f"PAGE {n}" for n in range(1, 9)), "REVOKED", "DENIED", "ROTATED 2"]
    if mode == "reconnect":
        return [*grant, "DONE 1", "ERROR", "DONE 2"]
    if mode == "reboot":
        return ([] if epoch else grant) + [f"DONE {epoch+1}"]
    return [*grant, *(f"DONE {n}" for n in range(1, 101))]


def recordings(folder, mode, epoch, devices):
    files = entries(folder, 21)
    desktop, edge = (serial(folder / (role + ".log"), role) for role in IPS)
    restored = f"1 {epoch}"
    require(edge == [f"RESIDENT EDGE {epoch+1} {devices['edge']} {restored}",
                     "FABRIC UART ready", "RESIDENT PEER READY",
                     f"RESIDENT PEER DONE {TASKS[mode]}"])
    expected = actions(mode, epoch)
    require(len(desktop) == len(expected)+1 and desktop[0] ==
            f"RESIDENT READY {epoch+1} {devices['desktop']} {restored}")
    captures = {"000-ready.ppm"}
    for index, (actual, want) in enumerate(zip(desktop[1:], expected), 1):
        message = "RESIDENT " + want
        if want.startswith("DONE "):
            require(actual in (message + " desktop", message + " edge", message + " equal"))
            if mode == "soak" and want not in ("DONE 1", "DONE 100"):
                continue
        else:
            require(actual == message)
        label = want.replace(" ", "-") if want.startswith("PAGE ") else want.split()[0]
        captures.add(f"{index:03d}-{label.lower()}.ppm")
    # A serial-only copy is accepted. If screenshots are supplied check names and bounds only.
    # 允许仅提供串口记录。附带截图时核对完整命名和大小上限，画面另验。
    extra = files - {"desktop.log", "edge.log"}
    if extra:
        require(extra == captures)
        for name in captures:
            regular(folder / name, 1920 * 1080 * 3 + 128)


def counters(row, mode, epoch, elapsed):
    require(type(row) is dict and row.keys() == BOOT
            and all(type(row[k]) is int for k in BOOT - {"completion_offsets_ms"})
            and row["boot"] == epoch+1 and row["completed"] == epoch + TASKS[mode]
            and row["denied"] == (2 if mode == "smoke" else 0)
            and row["generation"] == (2 if mode == "smoke" else 1)
            and row["offline_errors"] == int(mode == "reconnect"))
    offsets = row["completion_offsets_ms"]
    require(type(offsets) is list and len(offsets) == TASKS[mode]
            and all(type(n) is int and 0 <= n < elapsed for n in offsets)
            and offsets[0] == 0 and offsets[-1] == row["span_ms"]
            and all(a < b for a, b in zip(offsets, offsets[1:])))
    if mode == "soak":
        # Allow integer rounding at intermediate deadlines. Require the full final interval.
        # 中间截止时间允许毫秒舍入，最终时长必须足额。
        require(offsets[-1] >= 1_800_000
                and all(n + 1 >= 1_800_000 * i // 99 for i, n in enumerate(offsets)))
    if mode == "reconnect":
        require(offsets[-1] >= 12_000)


def trial(folder, mode, seen):
    count = 11 if mode == "reboot" else 1
    require(entries(folder, 12) == {"report.json", *(f"boot-{n:02d}" for n in range(count))})
    raw = read(folder / "report.json", 16384)
    report = json.loads(raw.decode("ascii"))
    # Exact runner serialization rejects duplicate keys, even in nested objects.
    # 精确核对驱动写出的格式，也能拒绝嵌套重复字段。
    require(type(report) is dict and report.keys() == REPORT
            and raw == (json.dumps(report, sort_keys=True) + "\n").encode("ascii")
            and report["mode"] == mode and report["soak_passed"] is (mode == "soak")
            and type(report["reboots"]) is int and report["reboots"] == count-1
            and type(report["boots"]) is list and len(report["boots"]) == count)
    ids = report["devices"]
    elapsed = report["elapsed_ms"]
    require(type(ids) is dict and ids.keys() == IPS.keys()
            and type(elapsed) is int and 0 < elapsed < 2**31)
    for value in (report["enrollment"], *ids.values()):
        require(type(value) is str and HEX.fullmatch(value) and value not in seen)
        seen.add(value)
    for epoch, row in enumerate(report["boots"]):
        counters(row, mode, epoch, elapsed)
        recordings(folder / f"boot-{epoch:02d}", mode, epoch, ids)
    return dict(mode=mode, boots=count, reboots=count-1, tasks=TASKS[mode]*count,
                denied=sum(r["denied"] for r in report["boots"]),
                offline_errors=sum(r["offline_errors"] for r in report["boots"]),
                span_ms=report["boots"][-1]["span_ms"], elapsed_ms=elapsed)


def check(*directories, mode=None):
    """One explicitly named trial or all four in order. / 指定单项或按顺序验证全部四项。"""
    require(mode is None or mode in MODES)
    modes = MODES if mode is None else (mode,)
    require(len(directories) == len(modes))
    seen = set()
    results = [trial(Path(path).absolute(), name, seen) for path, name in zip(directories, modes)]
    return dict(scope="offline-consistency-only", modes=results,
                boots=sum(r["boots"] for r in results), tasks=sum(r["tasks"] for r in results))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--mode", choices=MODES)
    parser.add_argument("directories", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        result = check(*args.directories, mode=args.mode)
    except (OSError, ValueError, RuntimeError):
        parser.exit(1, "Resident evidence rejected / 常驻联验记录未通过核查\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
