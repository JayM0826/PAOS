"""Three isolated Full boots. The optional queue/resume split never calls a provider.
三次离线启动 Full。可分开排队与恢复，验收程序不发起线上请求。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from distribution.constellation.machines import Failure, local, require
from distribution.inference import provider
from distribution.unified import app_manifest, doc_task, journal, pc_preflight as pc, shared_store
from . import core_vm, meter_vm, panel, persistent, run as usb, shared_vm

_PLAN = {
    "queue": (("a", "absent", False), ("r", "absent", True), ("b", "absent", True),
              ("g", "approved", False), ("r", "queued", False)),
    "execute": (("a", "classified", False), ("r", "done", False)),
    "restore": (("a", "done", False), ("r", "done", True)),
}
_CREATE = ("f8", "n", *"demo", "f6", *"show", "spc", *"memory", "f6")
_FILES = b"STANDALONE DESK documents"
_PREFIX = b"PAOS_AI "


def command(fd, disk, work, *, cut=False):
    require(not cut, "unexpected cut")
    args = core_vm.command(fd, work)
    args[args.index("-smbios")+1] = "type=1,serial=PAOS-AI-260"
    return args + ["-drive", f"if=none,id=local,format=raw,file=/proc/self/fd/{disk}",
                   "-device", "virtio-blk-pci,drive=local,serial=paos-ai-260"]


def _history(status):
    number = int(status != "absent")
    return dict(id=number, count=number, folder="root", name="demo")


def _frame(frame, state, phase, receipt, *, resident=False, action=None, events=False, banner=False):
    width, height = frame.size
    require(width >= 800 and height >= 600, "workspace resolution")
    side = 1200 if width >= 1200 and height >= 900 else 800
    left, top = (width-side)//2, (height-side*3//4)//2
    actual = frame.crop((left, top, left+side, top+side*3//4)).tobytes()
    doc = dict(mode="list", names=["demo"], name="", text="", cursor=0, index=0,
               status="saved" if phase == "queue" else "ready")
    desk = dict(local_disk=True, offset=0, notes=dict(slot=1, text="", cursor=0, counts=[0, 0, 0]),
                app="documents", documents=doc, ai=receipt)
    if resident:
        desk["resident"] = True
    if action is not None:
        desk["action"] = action
    if events:
        desk.update(events=True, home=True)
        if not banner:
            desk["history"] = _history(receipt["status"])
    if banner:
        del desk["ai"]
        desk.update(notice="classified", asynchronous=True, ai_ready=True, ai_locked=True, task_count=1)
    expected = panel.pixels(state, side, desk=desk)
    require(all(actual[i::3] == expected[2-i::4] for i in range(3)), "document task frame mismatch")


def _exercise(vm, deadline, phase, previous, log, lines, *, resident=False, profile=None):
    log.write(b"\n".join(lines) + b"\n")
    total, available, _ = map(int, usb.READY.fullmatch(lines[1]).groups())
    state = dict(page=1, total=total, available=available, cpus=1, tasks=0,
                 core=True, keyboard=True, status="ready", local_disk=True, shared=True)
    vm.shot("000-ready")
    keys, receipts = [], []

    def send(key, count=1):
        vm.qmp("send-key", keys=[dict(type="qcode", data=key)], **{"hold-time": 70})
        keys.append(key)
        time.sleep(.15)
        return meter_vm._read(vm, deadline, count)

    create = profile.CREATE if profile else _CREATE
    for key in (create if phase == "queue" else ("f8",)):
        require(send(key) == [_FILES], "unexpected document event")
        log.write(_FILES + b"\n")
    plan = _PLAN[phase]
    if resident and phase == "queue":
        # Same live desktop through classification and execution.
        # 分类与执行在同一次桌面会话中完成。
        plan = plan[:-1] + (("r", "classified", False), ("r", "done", False))
    action = profile.ACTION if profile else None
    if profile and phase == "queue":
        plan = profile.PLAN
    events = hasattr(profile, "release")
    notices = []
    pending = list(plan)
    polls = 0
    while pending:
        key, status, denied = pending.pop(0)
        if key == "f7":
            require(send(key) == [_FILES], "cannot leave pending panel")
            log.write(_FILES + b"\n")
            if events:
                # No input until the unsolicited notice and frame are verified.
                # 在主动通知和图像验证完成前不再发送按键。
                profile.release()
                lines = meter_vm._read(vm, deadline, 2)
                require(lines == [b"STANDALONE NOTICE classified", _FILES], "missing notification")
                log.write(b"\n".join(lines) + b"\n")
                _frame(vm.shot(f"{len(keys):03d}-notice"), state, phase, None,
                       resident=True, events=True, banner=True)
                notices.append("classified")
            continue
        reply = send(key, 3 if events else 2)
        if events:
            history = reply.pop(0)
            require(history == b"PAOS_HISTORY " + json.dumps(
                {k: _history(status)[k] for k in ("id", "count")}, sort_keys=True).encode("ascii"),
                    "unexpected task history")
            log.write(history + b"\n")
        require(reply[0].startswith(_PREFIX) and reply[1] == _FILES, "missing AI receipt")
        payload = reply[0][len(_PREFIX):]
        if key == "p":
            # Poll without resubmitting. A pending reply is checked like any other frame.
            # 轮询不重发请求。等待中的回执也要核对画面。
            polls += 1
            if json.loads(payload.decode("ascii"))["status"] == "pending":
                require(polls < profile.MAX_POLLS, "poll limit")
                pending.insert(0, (key, status, denied))
                status = "pending"
        receipt = dict(previous, status=status, denied=denied)
        if resident and phase == "queue" and status == "classified":
            usage = json.loads(payload.decode("ascii"))
            for name, maximum in (("input_tokens", 4096), ("output_tokens", 32)):
                value = usage[name]
                require(type(value) is int and 1 <= value <= maximum, "invalid usage")
                receipt[name] = value
            previous = receipt
        if status == "done" and phase != "restore":
            value = json.loads(payload.decode("ascii"))["result"]
            require(type(value) is int and 0 <= value <= total, "invalid memory result")
            if action == "total":
                require(value == total, "wrong memory measurement")
            receipt["result"] = value
        require(payload == json.dumps(receipt, sort_keys=True).encode("ascii"), "unexpected AI receipt")
        log.write(b"\n".join(reply) + b"\n")
        _frame(vm.shot(f"{len(keys):03d}-{status}"), state, phase, receipt,
               resident=resident, action=action, events=events)
        receipts.append(receipt)

    for key, expected in (("f7", [_FILES]), ("esc", [b"STANDALONE DESK home"]),
                          ("esc", [b"STANDALONE DESK closed"]),
                          ("q", [b"STANDALONE STOP", b"PAOS EXIT standalone 0"])):
        require(send(key, len(expected)) == expected, "unexpected desktop exit")
        log.write(b"\n".join(expected) + b"\n")
    usb.check_power(vm, deadline)
    stats = persistent._io(vm, phase != "restore")
    vm.qmp("quit")
    require(vm.process.wait(timeout=20) == 0, "unclean exit")
    core_vm._closed(vm.process.stdout)
    if events:
        stats["notices"] = notices
    return dict(phase=phase, keys=keys, frames_checked=len(receipts) + len(notices), ai=receipts,
                guest_poweroff=True, **stats)


def _never(*args):
    raise Failure("no host task execution")


def _inspect(fd, raw, pin, generation, status):
    pages = shared_store.Pages(fd, raw, pin, _never, intelligence=True)
    saved = pages._verified()
    receipt = doc_task.Service(pages, _never).snapshot()
    require(saved["generation"] == generation and saved["root"] == {"demo": "show memory"}
            and saved["work"] == {} and saved["meter"] == dict(generation=0, status="absent", result=None)
            and receipt["status"] == status and receipt["denied"] is False, "unexpected journal")
    return sha256(saved["identity"].encode("ascii")).hexdigest(), receipt


def _sessions(fd, evidence, raw, pin, sha, stage):
    path = evidence / "ai.img"
    resume = stage == "resume"
    if resume:
        require(local(path) == journal.SIZE, "missing synthetic disk")
        info = path.lstat()
        require(not any(os.path.lexists(evidence / name) for name in
                        ("report.json", "failure.json", "execute", "restore")), "already attempted")
    mode = "r+b" if resume else "x+b"
    with open(path, mode, buffering=0,
              opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)) as disk:
        state = disk.fileno()
        boots = []

        def boot(phase, previous):
            folder = evidence / phase
            folder.mkdir(mode=0o700)
            require(meter_vm._disk(state, path) == before, "disk changed")
            result = shared_vm._boot(fd, state, folder, phase, previous, raw, pin,
                                     machine=command, exercise=_exercise)
            after = meter_vm._disk(state, path)
            generation = 4 if phase == "queue" else 8
            identity, receipt = _inspect(state, raw, pin, generation, result["ai"][-1]["status"])
            require(dict(result["ai"][-1], denied=False) == receipt
                    and (before == after) == (phase == "restore"), "unexpected persisted receipt")
            result.update(generation=generation, disk_sha256=sha256(after).hexdigest())
            persistent._write(folder / "io.json", result)
            boots.append(result)
            return after, identity, receipt

        if resume:
            require(os.path.samestat(info, os.fstat(state)), "disk replaced")
            before = meter_vm._disk(state, path)
            core_vm._private(evidence / "queue")
            data = pc._read(evidence / "queue" / "io.json", 8192)
            receipt = pc._read(evidence / "queued.json", 8192)
            identity, classified = _inspect(state, raw, pin, 6, "classified")
            expected = dict(sha256=sha, identity_sha256=identity, queue_sha256=sha256(data).hexdigest())
            require(receipt == (json.dumps(expected, sort_keys=True) + "\n").encode("ascii"), "queue mismatch")
            queued = json.loads(data)
            require(queued["phase"] == "queue" and queued["generation"] == 4, "invalid queue")
            boots.append(queued)
        else:
            before = journal.blank()
            require(disk.write(before) == journal.SIZE, "short seed")
            before, identity, _ = boot("queue", dict(status="absent", denied=False, result=None,
                                                      input_tokens=0, output_tokens=0))
            data = pc._read(evidence / "queue" / "io.json", 8192)
            checkpoint = dict(sha256=sha, identity_sha256=identity, queue_sha256=sha256(data).hexdigest())
            persistent._write(evidence / "queued.json", checkpoint)
            if stage == "queue":
                return dict(stage=stage, boots=boots, sha256=sha, online_verified=False)

            def fixture(text):
                require(text == "show memory", "unexpected query")
                return provider.Reply("system", 71, 1)

            pages = shared_store.Pages(state, raw, pin, _never, intelligence=True)
            require(doc_task.dispatch(pages, fixture), "fixture denied")
            before = meter_vm._disk(state, path)
            current, classified = _inspect(state, raw, pin, 6, "classified")
            require(current == identity and classified["input_tokens"] == 71
                    and classified["output_tokens"] == 1, "unexpected fixture receipt")

        classified_sha = sha256(before).hexdigest()
        before, current, done = boot("execute", classified)
        require(current == identity, "identity changed")
        _, current, restored = boot("restore", done)
        require(current == identity and restored == done, "receipt changed")
        # Resume proves consumption only. Provider evidence is separate.
        # 恢复仅证明来宾消费分类，服务商的真实调用须单独举证。
        report = dict(schema="paos.standalone.doc_vm.v1", environment="qemu", sha256=sha,
                      app_sha256=pin, classified_sha256=classified_sha, boots=boots,
                      source="operator" if resume else "fixture", online_verified=False,
                      physical_evidence="not_run", activation_allowed=False)
        persistent._write(evidence / "report.json", report)
        return report


def run(image, sha, evidence, raw, pin, stage="fixture"):
    require(stage in ("fixture", "queue", "resume"), "invalid stage")
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, evidence, raw, pin)
        if stage == "resume":
            # Never write a failure marker into an unverified input directory.
            # 不在未经验证的目录写失败标记。创建 execute 目录即视为已尝试。
            core_vm._private(evidence)
            return _sessions(fd, evidence, raw, pin, sha, stage)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        try:
            return _sessions(fd, evidence, raw, pin, sha, stage)
        except Exception as exc:
            if not os.path.lexists(evidence / "report.json") and not os.path.lexists(evidence / "failure.json"):
                persistent._write(evidence / "failure.json", dict(stage=stage, error=type(exc).__name__,
                                                                  automatic_retry=False))
            raise


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--app", type=Path, action="append", required=True)
    parser.add_argument("--pin", action="append", required=True)
    parser.add_argument("--sha256", action="append", required=True)
    parser.add_argument("--stage", action="append", choices=("fixture", "queue", "resume"))
    try:
        args = parser.parse_args(argv)
        app, = args.app
        pin, = args.pin
        sha, = args.sha256
        stage, = args.stage or ["fixture"]
        path = app.absolute()
        require(sys.platform == "linux" and os.geteuid() != 0
                and local(path) <= app_manifest.MAX_BYTES, "ordinary local manifest required")
        report = run(args.image.absolute(), sha, args.evidence.absolute(),
                     pc._read(path, app_manifest.MAX_BYTES), pin, stage)
    except (Failure, OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError):
        print("Document task stopped. / 文档任务验收已停止。", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
