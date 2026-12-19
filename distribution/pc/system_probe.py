"""PC SYSTEM acceptance on a fresh read-only USB boot. / 系统状态页独立冷启验收。"""
import json
import os
from pathlib import Path
import re
import sys
import tempfile

if __package__:
    from . import boot_test as boot, protection, visual
else:
    import boot_test as boot
    import protection
    import visual


SCREENS = ("system-en", "system-zh", "system-text")
FIELDS = (("interfaces", 40, 286), ("mounts", 400, 286), ("swaps", 40, 391), ("state_kib", 400, 391))


def sample(line):
    """Expected in the isolated builder only. / 下列数值只适用于隔离的仿真机。"""
    match = re.fullmatch(r"PC SYSTEM ms=([1-9][0-9]{0,5}) interfaces=0 mounts=0 swaps=0 state_kib=65536", line)
    boot.require(match and int(match[1]) <= 900_000, "invalid PC SYSTEM observation")
    return dict(ms=int(match[1]), interfaces=0, mounts=0, swaps=0, state_kib=65536)


def graphical(frame, values, zh=False):
    visual.frame(frame, True)
    visual.displayed(frame, "已找到" if zh else "Found", 677, 34, 75, 18)
    visual.displayed(frame, "系统状态" if zh else "System status", 24, 190, 480, 26)
    visual.displayed(frame, "受限账户" if zh else "Restricted account", 515, 188, 213, 18)
    for field, x, y in FIELDS:
        visual.displayed(frame, values[field], x, y, 310, 36)


def text_screen(frame):
    # A dark screen with a cursor or a single line cannot prove a usable VT.
    # 除了串口事件，还要求终端截图有多行文本，不能只出现光标或单行提示。
    visual.frame(frame, False)
    gray = frame.convert("L")
    rows = gray.point(lambda v: 255 if v >= 128 else 0).getprojection()[1]
    bands = sum(current and not prior for prior, current in zip([0] + rows, rows))
    boot.require(bands >= 4 and sum(gray.histogram()[:32]) > frame.width * frame.height * .75,
                 "missing text terminal")


def exercise(vm):
    vm.ready()
    boot.require(vm.mode == "PC GUI", "expected graphical home")
    source = boot.source_evidence(vm)
    home = vm.shot("home")
    visual.frame(home, True)
    visual.displayed(home, "Local session", 24, 260, 440)
    expected = [boot.EFI, protection.BEGIN, "PC READY", "PC GUI", "PC HOME"]

    def step(key, name, mode="PC GUI"):
        vm.key(key)
        boot.require(vm.wait("PC ") == mode, "unexpected display mode")
        line = vm.wait("PC ")
        values = sample(line)
        expected.extend([mode, line])
        frame = vm.shot(name)
        boot.require(frame.size == home.size, "unexpected display size change")
        return values, frame

    first, initial = step("4", "initial")
    graphical(initial, first)
    visual.changed(home, initial)
    # A legitimate refresh can retain all four values. Demand newer guest time.
    # 四个值可能不变，刷新必须获得新的访客时间戳。
    fresh, en = step("r", "system-en")
    boot.require(first["ms"] < fresh["ms"], "stale refresh")
    graphical(en, fresh)
    translated, zh = step("l", "system-zh")
    boot.require(translated == fresh, "language switch changed sample")
    graphical(zh, translated, zh=True)
    visual.changed(en, zh)
    fallback, text = step("t", "system-text", "PC TEXT")
    boot.require(fallback == fresh, "text fallback changed sample")
    text_screen(text)
    visual.changed(zh, text)
    vm.shutdown()
    expected.extend(["PC STOP", protection.END])
    boot.require([line for line in vm.lines() if line.startswith("PC ")] == expected,
                 "unexpected session events")
    boot.require(protection.usb_reads(vm.final_stats) > 0, "missing USB telemetry")
    return dict(source, keys="4rltq", languages=["en", "zh"], resolution=list(home.size),
                samples=[first, fresh], text_navigation=True, shutdown="guest-shutdown", physical="not_run")


def run(image, evidence, VM=boot.VM):
    boot.require(image.name == boot.IMAGE and boot.regular(image) == 192 * boot.LIMIT
                 and evidence == image.parent / "evidence" and evidence.is_dir()
                 and evidence.resolve() == evidence, "expected PC builder layout")
    names = [page + ".png" for page in SCREENS]
    boot.require(all(not (evidence / name).exists() and not (evidence / name).is_symlink()
                     for name in [*names, "system.json"]), "expected fresh system evidence")
    before = boot.digest(image)
    # Keep serial data and intermediate screenshots private. / 串口和中间截图仅存于临时目录。
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder).resolve()
        with VM(image, scratch, "system") as vm:
            report = exercise(vm)
        boot.require(boot.digest(image) == before, "USB image changed")
        report["image_sha256"] = before
        for name in names:
            boot.require(boot.regular(scratch / name) <= 16 * boot.LIMIT, "unexpected PNG size")
            with (evidence / name).open("xb") as stream:
                stream.write((scratch / name).read_bytes())
        # Bind each name to the exported PNG bytes. / 按文件名记录导出后原图的摘要。
        report["screens_sha256"] = {name: boot.digest(evidence / name) for name in names}
    with (evidence / "system.json").open("x", encoding="ascii") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("PASS PC SYSTEM UEFI USB 4rltq English Chinese text guest-shutdown")


if __name__ == "__main__":
    boot.require(sys.argv[1:] == ["/out"] and sys.platform == "linux" and os.geteuid() != 0,
                 "expected unprivileged Linux PC builder and /out")
    run(Path("/out") / boot.IMAGE, Path("/out/evidence"))
