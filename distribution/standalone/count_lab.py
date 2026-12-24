"""Three fresh Full boots with no forwarded endpoints. / 三次独立启动，不配置转发端点。"""
from contextlib import ExitStack
from functools import partial
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from distribution.constellation.machines import require
from distribution.unified import journal, recovery_guest, shared_store
from . import core_vm, doc_vm, event_vm, persistent, shared_vm


def run(image, sha, evidence):
    require(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account required")
    raw, pin = recovery_guest._METER, recovery_guest._PIN
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, evidence, raw, pin)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        # Each disk contains only the demo document. All five built-ins are installed.
        # 每卷只有演示文档，五个内置应用均已安装。
        for text, action, value in (("count files", "files", 1), ("count apps", "apps", 5),
                                    ("show cpu count", "cpus", 1)):
            folder = evidence / action
            folder.mkdir(mode=0o700)
            create = ("f8", "n", *"demo", "f6", *("spc" if c == " " else c for c in text), "f6")
            profile = SimpleNamespace(ACTION=action, release=None, CREATE=create, PLAN=(
                ("a", "absent", False), ("r", "absent", True),
                ("g", "approved", False), ("r", "done", False)))
            with (folder / "local.img").open("x+b", buffering=0) as disk:
                require(disk.write(journal.blank()) == journal.SIZE, "short seed")
                initial = dict(status="absent", denied=False, result=None, input_tokens=0, output_tokens=0)
                result = shared_vm._boot(fd, disk.fileno(), folder, "queue", initial, raw, pin,
                                         machine=event_vm.command,
                                         exercise=partial(doc_vm._exercise, resident=True, profile=profile))
                pages = shared_store.Pages(disk.fileno(), raw, pin, doc_vm._never,
                                           intelligence=True, extended=True, events=True)
                state = pages._verified()
                ai = state["ai"]
                require(state["root"] == {"demo": text} and not state["work"]
                        and ai["action"] == action and ai["result"] == value and ai["status"] == "done"
                        and ai["calls"] == ai["input_tokens"] == ai["output_tokens"] == 0
                        and ai["model"] is None and not result["notices"]
                        and result["ai"][-1] == dict(initial, status="done", result=value),
                        "local task mismatch")
                persistent._write(folder / "io.json", dict(result, sha256=sha, action=action))
                print(action, value, flush=True)


if __name__ == "__main__":
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", action="append", required=True)
    args = parser.parse_args()
    digest, = args.sha256
    run(args.image.absolute(), digest, args.evidence.absolute())
