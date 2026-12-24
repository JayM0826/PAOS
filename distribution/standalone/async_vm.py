"""Validate task progress, navigation and total memory across two boots.
验证异步任务进度、界面切换与两次启动间的内存总量读数。
"""
from hashlib import sha256
import sys

from distribution.constellation.machines import require
from distribution.unified import doc_task, shared_store
from . import doc_vm, resident_vm

ACTION = "total"
TEXT = "show total memory"
CREATE = ("f8", "n", *"demo", "f6", *("spc" if c == " " else c for c in TEXT), "f6")
MAX_POLLS = 80
PLAN = doc_vm._PLAN["queue"][:-1] + (
    ("r", "pending", False), ("f7", None, False), ("a", "pending", False),
    ("p", "classified", False), ("r", "done", False))


def command(fd, disk, work, *, tls=None, control=None, cut=False):
    args = resident_vm.command(fd, disk, work, tls=tls, control=control, cut=cut)
    args[args.index("-smbios")+1] = "type=1,serial=PAOS-AI-280"
    args[args.index("virtio-blk-pci,drive=local,serial=paos-ai-270")] = (
        "virtio-blk-pci,drive=local,serial=paos-ai-280")
    return args


def exercise(vm, deadline, phase, previous, log, lines):
    return doc_vm._exercise(vm, deadline, phase, previous, log, lines, resident=True,
                            profile=sys.modules[__name__])


def inspect(fd, raw, pin, generation, status, *, events=False):
    pages = shared_store.Pages(fd, raw, pin, doc_vm._never, intelligence=True, extended=True, events=events)
    saved = pages._verified()
    receipt = doc_task.Service(pages, doc_vm._never, extended=True, events=events).snapshot()
    require(saved["generation"] == generation and saved["root"] == {"demo": TEXT}
            and saved["work"] == {} and saved["meter"] == dict(generation=0, status="absent", result=None)
            and saved["ai"]["action"] == ACTION and receipt["status"] == status
            and receipt["denied"] is False, "unexpected task journal")
    return sha256(saved["identity"].encode("ascii")).hexdigest(), receipt


def run(image, sha, evidence, raw, pin, tls, control):
    return resident_vm._run(image, sha, evidence, raw, pin, tls, control, profile=sys.modules[__name__])
