"""One disposable UEFI guest, three front ends and one boot-scoped allowance.
在独立冷启的来宾中切换三代前端，核查后台服务与开机额度。仅向标准输出报告。
"""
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


def exercise(vm):
    vm.ready()
    boot.require(vm.mode == "PC GUI", "expected a graphical session")
    source = boot.source_evidence(vm)
    expected = [boot.EFI, protection.BEGIN, "PC READY", "PC GUI", "PC HOME"]
    pids = []
    worker = None
    last_ms = 0

    def next_event():
        line = vm.wait("PC ")
        expected.append(line)
        return line

    def expect(*lines):
        for line in lines:
            boot.require(next_event() == line, "unexpected session event, expected " + line)

    def receipt(i, status, reason, grants=1):
        # Only the ninth attempt is denied before launch. / 第九次在派发前拒绝。
        spent = min(i, 8)
        expect(f"PC RECEIPT id={i} status={status} dispatch={spent} "
               f"grants={grants} charges={spent} reason={reason}")

    def tasks(generation):
        nonlocal last_ms
        vm.key("2")
        expect("PC GUI")
        match = re.fullmatch(r"PC TASKS ms=([1-9][0-9]{0,5}) pid=([1-9][0-9]{0,6}) "
                             r"count=([1-9][0-9]{0,6})", next_event())
        boot.require(match, "missing console observation")
        ms, pid, count = map(int, match.groups())
        boot.require(last_ms < ms <= 900_000 and pid > 1 and pid not in pids and pid != worker,
                     "stale or reused console")
        frame = vm.shot(f"tasks-{generation}")
        visual.frame(frame, True)
        visual.displayed(frame, count, 40, 286, 310)
        visual.displayed(frame, pid, 400, 286, 310)
        visual.displayed(frame, ms, 40, 391, 310)
        pids.append(pid)
        last_ms = ms

    def suggest(i):
        vm.key("a")
        receipt(i, "suggest", "system", int(i > 1))
        expect("PC SUGGEST", "PC GUI", "PC CONFIRM")

    def restart(generation):
        nonlocal worker
        # Limit X to this probe. The shared boot verifier uses a smaller key set.
        # X 只由本探针发送，不扩大常规启动测试的按键范围。
        vm.qmp("send-key", keys=[{"type": "qcode", "data": "x"}], **{"hold-time": 70})
        if generation == 3:
            receipt(2, "cancel", "operator")
            expect("PC CANCEL")
        expect("PC RESTART")
        marker = re.fullmatch(r"PC SESSION pid=([1-9][0-9]{0,6}) generation=" + str(generation),
                              next_event())
        boot.require(marker, "missing worker generation")
        pid = int(marker[1])
        boot.require(pid > 1 and pid not in pids and worker in (None, pid), "worker changed or reused")
        worker = pid
        expect("PC READY", "PC GUI", "PC HOME")
        home = vm.shot(f"home-{generation}")
        visual.frame(home, True)
        visual.displayed(home, "Local session", 24, 260, 440)
        tasks(generation)

    tasks(1)
    suggest(1)
    visual.displayed(vm.shot("confirm"), "Show memory usage?", 24, 190, 480, 26)
    vm.key("y")
    receipt(1, "allow", "confirmed")
    expect("PC READ count=1 source=/proc/meminfo", "PC GUI")
    result = next_event()
    sample = boot.sample(result)
    boot.require(result.startswith("PC RESULT ") and sample["id"] == 1 and sample["ms"] > last_ms,
                 "missing confirmed memory read")
    last_ms = sample["ms"]
    frame = vm.shot("result")
    visual.frame(frame, True)
    visual.displayed(frame, "Memory result", 24, 190, 480, 26)
    visual.memory(frame, sample)

    # Restart once after success and once with a live suggestion. Exhaust the
    # remaining six launches and require an explicit denial without another read.
    # 首次在查询后换代，随后在待确认时换代。用完余下六次额度，拒绝第九次且不再读取。
    restart(2)
    suggest(2)
    restart(3)
    for i in range(3, 9):
        suggest(i)
        vm.key("n")
        receipt(i, "cancel", "operator")
        expect("PC CANCEL", "PC GUI", "PC HOME")
    vm.key("a")
    receipt(9, "deny", "quota")
    expect("PC DENIED", "PC GUI", "PC HOME")
    vm.shutdown()
    expected.extend(["PC STOP", protection.END])
    boot.require([line for line in vm.lines() if line.startswith("PC ")] == expected,
                 "extra or missing session event")
    stats = protection.device(vm.final_stats, "usb")["stats"]
    boot.require(protection.usb_reads(vm.final_stats) > 0 and type(stats.get("rd_bytes")) is int
                 and stats["rd_bytes"] >= source["usb_bytes_read"] > 0
                 and type(stats.get("wr_bytes")) is int and stats["wr_bytes"] == 0,
                 "missing read-only USB counters")
    return stats["rd_bytes"], worker, pids


def run(image, VM=boot.VM):
    boot.require(image.name == boot.IMAGE and boot.regular(image) == 192 * boot.LIMIT,
                 "expected a PC Live image")
    before = boot.digest(image)
    # VM also writes diagnostics here on error. Keep every frame and log private.
    # 所有画面、串口记录和失败诊断均放入临时目录，不修改归档。
    with tempfile.TemporaryDirectory() as folder:
        with VM(image, Path(folder).resolve(), "session") as vm:
            reads, worker, pids = exercise(vm)
    boot.require(boot.digest(image) == before, "USB image changed")
    print(f"PASS PC SESSION UEFI USB image_sha256={before} usb_bytes_read={reads} "
          f"worker_pid={worker} generations=2,3 ui_pids={','.join(map(str, pids))} "
          "dispatches=8 grants=1 charges=8 quota=denied guest-shutdown")


if __name__ == "__main__":
    boot.require(sys.argv[1:] == ["/out"] and sys.platform == "linux" and os.geteuid() != 0,
                 "expected unprivileged Linux PC builder and /out")
    run(Path("/out") / boot.IMAGE)
