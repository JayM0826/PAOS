"""Exercise Home using only a Full USB image, keyboard and a new private journal.
仅用 Full USB 镜像、键盘和新建私有日志盘验收主界面。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from distribution.constellation.machines import require
from distribution.unified import journal, recovery_guest, task_store
from . import core_vm, meter_vm, panel, persistent, run as usb, shared_vm


_FILES = b"STANDALONE DESK documents"
_DOCS = {"demo": ("files", 1), "zeta": ("apps", 5)}


def command(fd, disk, work, *, cut=False):
    args = usb.command(fd, work, True)
    require(not cut and args[args.index("-nic")+1] == "none" and
            not set(args).intersection(("-smbios", "-fw_cfg", "-netdev", "-kernel", "-append")),
            "unexpected Home configuration")
    args[args.index("-serial")+1] = "stdio"
    return args + ["-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{disk}",
                   "-device", "virtio-blk-pci,drive=local,serial=paos-home"]


def _match(frame, state, desk):
    width, height = frame.size
    require(width >= 800 and height >= 600, "workspace resolution")
    side = 1200 if width >= 1200 and height >= 900 else 800
    left, top = (width-side)//2, (height-side*3//4)//2
    pixels = frame.crop((left, top, left+side, top+side*3//4)).tobytes()
    expected = panel.pixels(state, side, desk=desk)
    require(all(pixels[i::3] == expected[2-i::4] for i in range(3)), "Home frame mismatch")


def _frame(frame, state, history, ai, saved):
    name = history["name"]
    names = ["demo"] if name == "demo" else ["demo", "zeta"]
    doc = dict(mode="list", names=names, name="", text="", cursor=0, index=names.index(name),
               status="saved" if saved else "ready")
    desk = dict(app="documents", local_disk=True, offset=0, resident=True, events=True, home=True,
                notes=dict(slot=1, text="", cursor=0, counts=[0, 0, 0]), documents=doc,
                action=_DOCS[name][0], history=history, ai=ai)
    _match(frame, state, desk)


def _exercise(vm, deadline, phase, tasks, log, lines):
    # Bound the long keyboard run separately from the boot deadline.
    # 长按键序列独立限时，不延长启动等待。
    restore = phase == "restore"
    deadline = time.monotonic() + 300 + (0 if restore else 30 * tasks)
    total, available, _ = map(int, usb.READY.fullmatch(lines[1]).groups())
    state = dict(page=1, total=total, available=available, cpus=1, tasks=0, shared=True,
                 core=True, keyboard=True, status="ready", local_disk=True)
    keys, completed, frames = [], [], []
    log.write(b"\n".join(lines) + b"\n")

    def send(key, expected=None):
        vm.qmp("send-key", keys=[dict(type="qcode", data=key)], **{"hold-time": 70})
        keys.append(key)
        time.sleep(.15)
        reply = meter_vm._read(vm, deadline, len(expected) if expected else 2)
        if expected:
            require(reply == expected, f"unexpected Home receipt at key {len(keys)}")
            log.write(b"\n".join(reply) + b"\n")
        return reply

    def create(name):
        text = "count " + _DOCS[name][0]
        for key in ("n", *name, "f6", *("spc" if c == " " else c for c in text), "f6"):
            send(key, [_FILES])

    def task(key, status, number, count, *, name="demo", denied=False, check=False):
        history = dict(id=number, count=count, folder="root", name=name)
        ai = dict(status=status, denied=denied, input_tokens=0, output_tokens=0,
                  result=_DOCS[name][1] if status == "done" else None)
        send(key, [b"PAOS_HISTORY " + json.dumps(dict(id=number, count=count), sort_keys=True).encode("ascii"),
                   b"PAOS_AI " + json.dumps(ai, sort_keys=True).encode("ascii"), _FILES])
        if check:
            label = f"{len(keys):03d}-{number}-{status}"
            _frame(vm.shot(label), state, history, ai, not restore or name == "zeta")
            frames.append(label)
        if key == "r" and not denied:
            completed.append(number)
            log.flush()

    for key, status, generation, denied in (meter_vm._PLAN["run"][:1] if restore else meter_vm._PLAN["grant"]):
        meter = dict(status=status, generation=generation, denied=denied, result=None)
        send(key, [b"PAOS_METER " + json.dumps(meter, sort_keys=True).encode("ascii"),
                   b"STANDALONE DESK apps"])
    send("f8", [_FILES])
    if restore:
        task("h", "done", tasks, tasks, check=True)
        if tasks > 1:
            task("left", "done", tasks-1, tasks, check=True)
            task("right", "done", tasks, tasks)
        task("r", "done", tasks, tasks, denied=True, check=True)
        send("f7", [_FILES])
        create("zeta")
        task("a", "absent", 0, tasks, name="zeta")
        task("g", "approved", tasks+1, tasks+1, name="zeta")
        task("r", "done", tasks+1, tasks+1, name="zeta", check=True)
    else:
        create("demo")
        for number in range(1, tasks+1):
            task("a" if number == 1 else "n", "absent", 0, number-1)
            task("g", "approved", number, number)
            task("r", "done", number, number, check=number in (1, tasks))
    send("f7", [_FILES])
    readings = []
    if restore:
        # Exercise the restored grant exactly once. / 恢复后的授权仅执行一次。
        for step in (*meter_vm._PLAN["run"][:2], ("r", "done", 4, True)):
            reply = send(step[0])
            sample = meter_vm._meter(reply, step, None, total)
            if sample["denied"]:
                require(sample["result"] == readings[-1]["result"], "changed Meter result")
            log.write(b"\n".join(reply) + b"\n")
            label = f"{len(keys):03d}-apps"
            desk = dict(app="apps", local_disk=True, offset=0, events=True,
                        notes=dict(slot=1, text="", cursor=0, counts=[0, 0, 0]),
                        apps=dict(index=0, states=["enabled"] * 5, confirm=False), meter=sample)
            _match(vm.shot(label), state, desk)
            frames.append(label)
            readings.append(sample)
    send("esc", [b"STANDALONE DESK home"])
    send("esc", [b"STANDALONE DESK closed"])
    send("q", [b"STANDALONE STOP", b"PAOS EXIT standalone 0"])
    usb.check_power(vm, deadline)
    stats = persistent._io(vm, True)
    vm.qmp("quit")
    require(vm.process.wait(timeout=20) == 0, "unclean Home shutdown")
    core_vm._closed(vm.process.stdout)
    return dict(phase=phase, keys=keys, completed_ids=completed, frames_checked=len(frames),
                meter=readings, meter_repeat_denied=restore,
                meter_granted=True, guest_poweroff=True, repeat_denied=restore, **stats)


def _inspect(fd, tasks, restore, previous, sample):
    def no_runner(*args):
        raise ValueError("no host execution")

    raw, pin = recovery_guest._METER, recovery_guest._PIN
    state = task_store.Pages(fd, raw, pin, no_runner)._verified()
    entries = state["tasks"]
    expected = {"demo": "count files"}
    if restore:
        expected["zeta"] = "count apps"
        require(state["identity"] == previous["identity"] and entries[:tasks] == previous["tasks"],
                "lost or changed history")
    require(state["generation"] == 4 + 3*tasks + (7 if restore else 0)
            and state["root"] == expected and not state["work"]
            and state["meter"] == dict(status="done" if restore else "granted",
                                      generation=4 if restore else 2, result=sample,
                                      identity=state["identity"], app=raw.decode("ascii"), pin=pin)
            and len(entries) == tasks + int(restore), "unexpected Home journal")
    for i, entry in enumerate(entries, 1):
        name = "zeta" if i > tasks else "demo"
        record = entry["record"]
        require(entry["id"] == i and entry["folder"] == "root" and entry["name"] == name
                and entry["text"] == expected[name] and record["status"] == "done"
                and (record["action"], record["result"]) == _DOCS[name]
                and record["generation"] == 3 and record["model"] is None
                and record["calls"] == record["input_tokens"] == record["output_tokens"] == 0,
                "task mismatch")
    return state


def run(image, sha, evidence, tasks=100):
    require(sys.platform == "linux" and os.geteuid() != 0 and type(tasks) is int
            and 1 <= tasks < task_store.MAX_TASKS, "ordinary Linux user and 1..127 tasks required")
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, evidence, recovery_guest._METER, recovery_guest._PIN)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        path = evidence / "home.img"
        disk = stack.enter_context(open(path, "x+b", buffering=0,
                                       opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)))
        before = journal.blank()
        require(disk.write(before) == journal.SIZE, "short journal seed")
        state = disk.fileno()
        boots = []
        saved = None
        for phase in ("create", "restore"):
            folder = evidence / phase
            folder.mkdir(mode=0o700)
            require(meter_vm._disk(state, path) == before, "changed disk")
            # No app or digest is passed to the guest. / 不向来宾注入应用或摘要。
            boot = shared_vm._boot(fd, state, folder, phase, tasks, b"", "",
                                   machine=command, exercise=_exercise)
            before = meter_vm._disk(state, path)
            saved = _inspect(state, tasks, phase == "restore", saved,
                             boot["meter"][-1]["result"] if phase == "restore" else None)
            boot.update(generation=saved["generation"], disk_sha256=sha256(before).hexdigest())
            persistent._write(folder / "io.json", boot)
            boots.append(boot)
        result = dict(schema="paos.standalone.home_vm.v1", sha256=sha, boots=boots,
                      tasks_before_restart=tasks, total_tasks=tasks+1, environment="qemu",
                      activation_allowed=False, physical_evidence="not_run")
        persistent._write(evidence / "report.json", result)
        return result


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    parser.add_argument("--tasks", type=int, action="append")
    args = parser.parse_args(argv)
    digest, = args.sha256
    count, = args.tasks or [100]
    report = run(args.image.absolute(), digest, args.evidence.absolute(), count)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
