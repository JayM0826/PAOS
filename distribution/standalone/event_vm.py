"""Check an unsolicited classification banner before any Core action.
核对核心操作前自动出现的分类通知。
"""
from hashlib import sha256
from types import SimpleNamespace

from distribution.constellation.machines import require
from distribution.unified import task_queue, task_store

from . import async_vm, doc_vm, resident_vm


def command(fd, disk, work, *, tls=None, control=None, cut=False):
    args = resident_vm.command(fd, disk, work, tls=tls, control=control, cut=cut)
    args[args.index("-smbios")+1] = "type=1,serial=PAOS-AI-290"
    args[args.index("virtio-blk-pci,drive=local,serial=paos-ai-270")] = (
        "virtio-blk-pci,drive=local,serial=paos-ai-290")
    return args


def inspect(fd, raw, pin, generation, status, *, text=async_vm.TEXT, action=async_vm.ACTION):
    pages = task_store.Pages(fd, raw, pin, doc_vm._never)
    saved = pages._verified()
    require(saved["generation"] == generation and saved["root"] == {"demo": text}
            and saved["work"] == {} and saved["meter"] == dict(generation=0, status="absent", result=None)
            and len(saved["tasks"]) == 1, "unexpected task journal")
    task = saved["tasks"][0]
    record = task["record"]
    with task_queue.Service(pages, doc_vm._never) as service:
        receipt = service.snapshot()
    require(task == dict(id=1, folder="root", name="demo", text=text, record=record)
            and record["action"] == action and receipt["status"] == status
            and receipt["denied"] is False, "unexpected task entry")
    if action != async_vm.ACTION:
        require(record["calls"] == record["input_tokens"] == record["output_tokens"] == 0
                and record["model"] is None, "unexpected provider use")
    return sha256(saved["identity"].encode("ascii")).hexdigest(), receipt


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
