"""Run one private, persistent resident round. / 单次启动持久化常驻实验。"""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

from ..assistant.run import STATE_SIZE
from ..constellation.machines import MIB, local, require
from ..indicator.link import firmware
from ..triad.run import snapshot
from . import evidence, run as resident


def _inputs(stack, image, micro, image_sha256, micro_sha256):
    for pin in (image_sha256, micro_sha256):
        require(type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin), "expected SHA-256")
    # Pin the bytes passed to QEMU before opening or creating any vault.
    # 先核对实际交给仿真器的字节，再打开或创建状态库。
    data = firmware(micro)
    require(hashlib.sha256(data).hexdigest() == micro_sha256, "Micro digest mismatch")
    elf = stack.enter_context(os.fdopen(os.memfd_create("resident-indicator"), "w+b"))
    elf.write(data)
    elf.seek(0)
    return snapshot(stack, image, 192 * MIB, image_sha256), elf.fileno()


def _labels(devices):
    require(type(devices) is dict and devices.keys() == resident.ROLES.keys()
            and all(type(v) is str and evidence.HEX.fullmatch(v) for v in devices.values())
            and len(set(devices.values())) == 2, "invalid device pair")


def _before(state, create):
    epoch = state.generation
    require(type(epoch) is int and 0 <= epoch < 32 and create == (epoch == 0),
            "unexpected launch generation")
    if epoch:
        _labels(state.devices)
    else:
        require(state.devices == {}, "unexpected initial labels")
    require(state.volumes.keys() == resident.ROLES.keys(), "missing volume")
    disks = []
    for role in resident.ROLES:
        disk = os.fstat(state.volumes[role])
        require(stat.S_ISREG(disk.st_mode) and not disk.st_nlink and disk.st_size == STATE_SIZE,
                "expected anonymous state volume")
        disks.append(disk)
        ca = state.root / role / "ca.crt"
        require(local(ca) <= 8192 and hashlib.sha256(ca.read_bytes()).hexdigest() == state.domain,
                "wrong enrollment")
    require(not os.path.samestat(*disks), "shared state disk")
    return epoch


def _round(state, output, usb, elf, create):
    epoch = _before(state, create)
    devices = dict(state.devices)
    dest = output / f"boot-{epoch:02d}"
    dest.mkdir(mode=0o700)
    start = time.monotonic()
    with ExitStack() as guests:
        trial = resident.Trial(guests, state.root, dest, state.volumes, "reboot", epoch, devices)
        # Never re-grant on resume, even if an older image asks for permission.
        # 仅首次启动走确认步骤，恢复时不允许重新授权。
        expected = ("a", "y", "ret", "q") if create else ("ret", "q")
        require(trial.keys == expected, "unexpected key sequence")
        state.begin()
        trial.boot(usb, elf)
        row = trial.observe()
    # No guest still holds the volumes. Recheck both serial records independently
    # before publishing the pair. / 全部来宾退出后，独立复核两端记录再发布双卷。
    elapsed = max(1, int((time.monotonic() - start) * 1000))
    _labels(devices)
    require(create or devices == state.devices, "device continuity lost")
    evidence.counters(row, "reboot", epoch, elapsed)
    evidence.recordings(dest, "reboot", epoch, devices)
    state.commit(devices)
    require(state.generation == epoch + 1 and state.devices == devices, "unconfirmed publication")
    return row, elapsed


def run(image, micro, store, output, *, image_sha256, micro_sha256, approve, create=False):
    require(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account required")
    require(approve is True and type(create) is bool, "explicit approval required")
    local(output, directory=True)
    info = output.lstat()
    require(info.st_uid == os.geteuid() and not info.st_mode & 0o022 and not any(output.iterdir()),
            "expected empty protected output")
    require(store.is_absolute() and store.resolve(strict=False) == store
            and not output.is_relative_to(store) and not store.is_relative_to(output)
            and not image.is_relative_to(store) and not micro.is_relative_to(store),
            "use separate canonical paths")
    from . import vault

    with ExitStack() as stack:
        usb, elf = _inputs(stack, image, micro, image_sha256, micro_sha256)
        with vault.session(store, image_sha256, micro_sha256, create=create, approve=approve) as state:
            row, elapsed = _round(state, output, usb, elf, create)
            report = {"mode": "durable", "enrollment": state.domain[:16], "devices": state.devices,
                      "image_sha256": image_sha256, "micro_sha256": micro_sha256, "boot": row,
                      "elapsed_ms": elapsed, "grants": int(create)}
    with (output / "report.json").open("x", encoding="ascii") as target:
        json.dump(report, target, sort_keys=True)
        target.write("\n")
    return {"boots": row["boot"], "completed": row["completed"], "tasks": 1,
            "grants": int(create), "elapsed_ms": elapsed}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for path in ("image", "micro", "store", "output"):
        parser.add_argument(path, type=Path)
    parser.add_argument("--image-sha256", required=True)
    parser.add_argument("--micro-sha256", required=True)
    parser.add_argument("--approve", required=True, action="store_true")
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args(argv)
    os.umask(0o077)
    if sys.platform == "linux":
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        summary = run(**vars(args))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        # A publication may already be durable if only the report failed.
        # 记录输出失败也可能发生在双卷提交之后，不得自动重试。
        print("Launch failed. Inspect before retrying. / 启动未通过，请先核查状态。",
              file=sys.stderr)
        return 1
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
