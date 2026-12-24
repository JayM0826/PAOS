"""Check an unsolicited classification banner before any Core action.
核对核心操作前自动出现的分类通知。
"""
from types import SimpleNamespace

from . import async_vm, doc_vm, resident_vm


def command(fd, disk, work, *, tls=None, control=None, cut=False):
    args = resident_vm.command(fd, disk, work, tls=tls, control=control, cut=cut)
    args[args.index("-smbios")+1] = "type=1,serial=PAOS-AI-290"
    args[args.index("virtio-blk-pci,drive=local,serial=paos-ai-270")] = (
        "virtio-blk-pci,drive=local,serial=paos-ai-290")
    return args


def inspect(fd, raw, pin, generation, status):
    return async_vm.inspect(fd, raw, pin, generation, status, events=True)


def run(image, sha, evidence, raw, pin, tls, control, *, release):
    def exercise(vm, deadline, phase, previous, log, lines):
        return doc_vm._exercise(vm, deadline, phase, previous, log, lines,
                                resident=True, profile=profile)

    profile = SimpleNamespace(command=command, inspect=inspect, exercise=exercise,
                              release=release, ACTION=async_vm.ACTION, CREATE=async_vm.CREATE,
                              PLAN=doc_vm._PLAN["queue"][:-1] + (
                                  ("r", "pending", False), ("f7", None, False),
                                  ("a", "classified", False), ("r", "done", False)))
    return resident_vm._run(image, sha, evidence, raw, pin, tls, control, profile=profile)
