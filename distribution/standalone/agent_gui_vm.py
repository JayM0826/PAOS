"""Cross-check console-created tasks with the optional Full keyboard panel.
通过 Full 可选键盘面板与串口交叉验证同一组任务。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from distribution.constellation.machines import Failure, require
from distribution.unified import agent_desktop, agent_store, recovery_guest
from . import agent_vm, core_vm, meter_vm, persistent, shared_vm


def _wait_frame(vm, deadline, label, tasks, index):
    # Wait for the requested frame, never resend a key on a slow guest.
    # 慢速来宾仅等待目标画面，不重发按键。
    end = min(deadline, time.monotonic() + 30)
    while time.monotonic() < end:
        require(vm.process.poll() is None, "emulator stopped")
        try:
            frame = vm.shot(label)
        except RuntimeError as exc:
            if str(exc) == "blank framebuffer":
                continue
            raise
        width, height = frame.size
        require(width >= 800 and height >= 600, "workspace resolution")
        side = 1200 if width >= 1200 and height >= 900 else 800
        left, top = (width-side)//2, (height-side*3//4)//2
        pixels = frame.crop((left, top, left+side, top+side*3//4)).tobytes()
        expected = agent_desktop._pixels(side, tasks, index, "")
        if all(pixels[i::3] == expected[2-i::4] for i in range(3)):
            # The guest arms its input immediately after painting.
            # 来宾完成绘制后才重新接收输入。
            time.sleep(.15)
            return
    raise Failure("missing desktop frame " + label)


def _exercise(vm, deadline):
    tasks = [dict(id=1, cap="file.inspect", name="demo", status="draft", result=None),
             dict(id=2, cap="memory.read", name="", status="draft", result=None)]
    frames, keys, commands = [], [], []

    def ask(text, expected, *, interact=None):
        reply = agent_vm._request(vm.process, deadline, text, interact=interact)
        require(agent_vm._equal(reply, expected), f"unexpected reply at command {len(commands)+1}")
        commands.append(text)

    def press(key):
        vm.qmp("send-key", keys=[dict(type="qcode", data=key)], **{"hold-time": 70})
        keys.append(key)

    def panel():
        for key, index, status in ((None, 0, "draft"), ("g", 0, "approved"), ("r", 0, "done"),
                                   ("down", 1, "draft"), ("g", 1, "approved"), ("x", 1, "revoked")):
            if key:
                press(key)
            tasks[index].update(status=status, result=11 if status == "done" else None)
            label = f"{len(frames)+1:03d}-task{index+1}-{status}"
            _wait_frame(vm, deadline, label, tasks, index)
            frames.append(label)
        press("esc")

    def reopen():
        # Re-enter from the same serial session without creating or running tasks.
        # 同一串口会话重新进入面板，不新建或再次执行任务。
        for index in (0, 1):
            if index:
                press("down")
            label = f"{len(frames)+1:03d}-reopen-task{index+1}"
            _wait_frame(vm, deadline, label, tasks, index)
            frames.append(label)
        press("esc")

    def verify_console():
        ask("system status", dict(ok=True, data=dict(core="ready", tasks=len(tasks))))
        ask("task list", dict(ok=True, data=tasks))
        ask("task receipt 1", dict(ok=True, data=tasks[0]))
        ask("task show 2", dict(ok=True, data=tasks[1]))

    ask("file put demo hello world", dict(ok=True, data=dict(name="demo", version=1)))
    ask("task create file.inspect demo", dict(ok=True, data=tasks[0]))
    ask("task create memory.read", dict(ok=True, data=tasks[1]))
    ask("desktop", dict(ok=True, data=True), interact=panel)
    verify_console()
    ask("desktop", dict(ok=True, data=True), interact=reopen)
    verify_console()
    ask("task run 1", agent_vm._DENIED)
    ask("task run 2", agent_vm._DENIED)
    ask("quit", dict(ok=True, data=dict(quit=True)))
    require(agent_vm._line(vm.process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=commands, keys=keys, frames=frames, tasks=tasks, panel_reopened=True,
                core_ready_after_reopen=True,
                repeat_denied=True, revoked_run_denied=True)


def run(image, sha, evidence):
    require(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user required")
    with ExitStack() as stack:
        fd = shared_vm._image(stack, image, sha, evidence, recovery_guest._METER, recovery_guest._PIN)
        evidence.mkdir(mode=0o700)
        core_vm._private(evidence)
        path = evidence / "agent.img"
        disk = stack.enter_context(open(path, "x+b", buffering=0,
                                       opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)))
        before = agent_store.blank()
        require(disk.write(before) == agent_store.SIZE
                and meter_vm._disk(disk.fileno(), path) == before, "invalid journal seed")
        result = agent_vm._launch(fd, disk.fileno(), evidence, _exercise, keyboard=True)
        after = meter_vm._disk(disk.fileno(), path)
        with agent_store.Store(path) as store:
            saved = store.load()
        require(agent_vm._equal(agent_vm._saved_tasks(saved), result["tasks"]), "task journal mismatch")
        report = dict(schema="paos.standalone.agent_gui_vm.v1", sha256=sha,
                      disk_sha256=sha256(after).hexdigest(), environment="qemu",
                      activation_allowed=False, physical_evidence="not_run", **result)
        persistent._write(evidence / "report.json", report)
        return report


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    args = parser.parse_args(argv)
    digest, = args.sha256
    print(json.dumps(run(args.image.absolute(), digest, args.evidence.absolute()), sort_keys=True))


if __name__ == "__main__":
    main()
