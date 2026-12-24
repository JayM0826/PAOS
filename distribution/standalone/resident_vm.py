"""Run and verify the Full resident task without host journal transitions.
Full 常驻任务联验，宿主不推进日志状态。
"""
from contextlib import ExitStack
from functools import partial
from hashlib import sha256
import os

from distribution.constellation.machines import require
from distribution.unified import journal
from . import alpha_vm, core_vm, doc_vm, meter_vm, persistent, shared_vm


def command(fd, disk, work, *, tls=None, control=None, cut=False):
    require(not cut and (tls is None) == (control is None), "unexpected guest configuration")
    args = core_vm.command(fd, work)
    args[args.index("-smbios")+1] = "type=1,serial=PAOS-AI-270"
    nic = args.index("-nic")
    # The recovery boot has no forwarders, even when the operator is still available.
    # 即便操作者在线，恢复启动也不配置转发。
    network = "user,id=n,restrict=on"
    if tls is not None:
        require(not os.path.samestat(alpha_vm._endpoint(tls), alpha_vm._endpoint(control)),
                "duplicate relay")
        network += (f",guestfwd=tcp:10.0.2.100:443-unix:{tls},"
                    f"guestfwd=tcp:10.0.2.101:444-unix:{control}")
    args[nic:nic+2] = ["-netdev", network, "-device", "virtio-net-pci,netdev=n,mac=52:54:00:08:01:71"]
    return args + ["-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{disk}",
                   "-device", "virtio-blk-pci,drive=local,serial=paos-ai-270"]


def _sessions(fd, evidence, raw, pin, sha, tls, control, *, profile=None):
    machine_for = profile.command if profile else command
    exercise = profile.exercise if profile else partial(doc_vm._exercise, resident=True)
    inspect = profile.inspect if profile else doc_vm._inspect
    path = evidence / "ai.img"
    before = journal.blank()
    boots = []
    previous = dict(status="absent", denied=False, result=None, input_tokens=0, output_tokens=0)
    identity = None
    with open(path, "x+b", buffering=0, opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)) as disk:
        require(disk.write(before) == journal.SIZE, "short seed")
        state = disk.fileno()
        for phase in ("queue", "restore"):
            restore = phase == "restore"
            folder = evidence / ("restore" if restore else "session")
            folder.mkdir(mode=0o700)
            require(meter_vm._disk(state, path) == before, "disk changed")
            machine = machine_for if restore else partial(machine_for, tls=tls, control=control)
            result = shared_vm._boot(fd, state, folder, phase, previous, raw, pin,
                                     machine=machine, exercise=exercise)
            after = meter_vm._disk(state, path)
            current, receipt = inspect(state, raw, pin, 8, "done")
            require(dict(result["ai"][-1], denied=False) == receipt and (before == after) == restore,
                    "unexpected persisted receipt")
            if restore:
                require(current == identity and receipt == previous, "receipt changed")
            identity, previous, before = current, receipt, after
            result.update(phase=folder.name, generation=8, disk_sha256=sha256(after).hexdigest())
            persistent._write(folder / "io.json", result)
            boots.append(result)
    # Separate transport checks must also succeed. / 还需独立核验传输通道。
    name = "event_vm" if hasattr(profile, "release") else "async_vm" if profile else "resident_vm"
    report = dict(schema=f"paos.standalone.{name}.v1", environment="qemu", sha256=sha,
                  app_sha256=pin, boots=boots, online_verified=False,
                  physical_evidence="not_run", activation_allowed=False)
    persistent._write(evidence / "report.json", report)
    return report


def _run(image, sha, evidence, raw, pin, tls, control, *, profile=None):
    require(tls is not None and control is not None, "missing relay")
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, evidence, raw, pin)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        try:
            return _sessions(fd, evidence, raw, pin, sha, tls, control, profile=profile)
        except Exception:
            persistent._write(evidence / "failure.json", dict(automatic_retry=False))
            raise


def run(image, sha, evidence, raw, pin, tls, control):
    return _run(image, sha, evidence, raw, pin, tls, control)
