"""Two offline Full boots for one delegated survey. / 离线双启动验证一次委托巡检。"""
import json
from pathlib import Path
import time

from distribution.constellation.machines import Failure, require
from . import agent_vm, core_vm, domain_vm


_CAPS = ["memory.read", "file.inspect", "file.protect"]
_START = "goal start 1 1 2 3"


def _settle(ask, deadline):
    # A timeout never triggers another dispatch. / 超时只报错，绝不重派。
    end = min(deadline, time.monotonic() + 60)
    while time.monotonic() < end:
        row = ask("goal show 1", until=end)
        require(type(row) is dict and row.get("status") in ("queued", "running", "done"),
                "unexpected goal status")
        if row["status"] == "done":
            expected = dict(id=1, actor="alpha", goal="survey", name="note", version=1,
                            caps=_CAPS, tasks=[1, 2, 3])
            require(all(agent_vm._equal(row.get(k), v) for k, v in expected.items()),
                    "wrong goal or task sequence")
            return row
        time.sleep(.25)
    raise Failure("goal did not settle")


def _exercise(process, deadline, previous):
    commands = []

    def ask(text, expected=None, *, denied=False, until=deadline):
        reply = agent_vm._request(process, until, text)
        if denied:
            require(agent_vm._equal(reply, agent_vm._DENIED), "expected denial: " + text)
        else:
            require(reply.keys() == {"ok", "data"} and reply["ok"] is True
                    and (expected is None or agent_vm._equal(reply["data"], expected)),
                    "unexpected reply: " + text)
        if text != "goal show 1" or commands[-1:] != [text]:
            commands.append(text)
        return reply.get("data")

    ids = ask("identity list")
    domain_vm._identity(ids)
    if previous is None:
        ask("file put note hello", dict(name="note", version=1))
        draft = dict(id=1, actor="alpha", epoch=1, name="note", version=1, goal="survey",
                     caps=_CAPS, tasks=[], status="preview")
        ask("goal submit alpha survey note", draft)
        ask("task list", [])
        ask("file protected", [])
        ask("grant list", [])
        for n, cap in enumerate(_CAPS, 1):
            scope = cap if n == 1 else cap + " note"
            # Leave one use so a replay cannot fail solely due to exhaustion.
            # 每项授权保留一次余量，避免仅因耗尽而拒绝重复执行。
            ask(f"grant issue alpha {scope} 2 3600", dict(id=n))
        ask(_START, dict(draft, status="queued"))
        goal = _settle(ask, deadline)
    else:
        old_ids, old_grants, goal, old_tasks = previous
        require(agent_vm._equal(ids, old_ids), "changed identities")
        ask("goal show 1", goal)
        ask("grant list", old_grants)
        ask("task list", old_tasks)

    ask(_START, denied=True)
    ask("goal show 1", goal)
    ask("file protected", ["note"])
    ask("file put note other", denied=True)
    if previous is not None:
        # Prove the volume is writable and only the selected file is protected.
        # 恢复后另写一份文档，确认限制仅针对被保护的文件。
        ask("file put other ok", dict(name="other", version=1))
    tasks = []
    for n, cap in enumerate(_CAPS, 1):
        receipt = ask(f"task receipt {n}")
        result = receipt.get("result") if type(receipt) is dict else None
        require(type(result) is int and (0 <= result <= agent_vm.usb.boot.MEMORY
                if n == 1 else result == (5 if n == 2 else 1)), "wrong survey result")
        task = dict(id=n, cap=cap, name="" if n == 1 else "note", status="done", result=result)
        require(agent_vm._equal(receipt, task), "wrong task receipt")
        tasks.append(task)
        ask(f"task access {n}", dict(actor="alpha", epoch=1, grant=n, version=None if n == 1 else 1))
    ask("task list", tasks)
    grants = ask("grant list")
    require(type(grants) is list and len(grants) == 3, "unexpected grant count")
    for n, row in enumerate(grants, 1):
        expected = dict(gid=n, actor="alpha", epoch=1, cap=_CAPS[n-1], uses=2, remaining=1,
                        revoked=False, name="" if n == 1 else "note", version=None if n == 1 else 1)
        require(type(row) is dict and all(k in row and agent_vm._equal(row[k], v)
                                          for k, v in expected.items()), "grant mismatch")
    ask("quit", dict(quit=True))
    require(agent_vm._line(process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=commands, tasks=tasks, restored=previous is not None,
                remaining=[g["remaining"] for g in grants],
                repeat_denied=True, protected_write_denied=True, _proof=(ids, grants, goal))


def _verify(saved, boot):
    # Only retain private identity data in memory. / 身份数据不写入报告。
    ids, grants, goal = boot.pop("_proof")
    files = {"note": dict(version=1, text="hello")}
    if boot["restored"]:
        files["other"] = dict(version=1, text="ok")
    require(saved.get("schema") == "domain.1" and saved["legacy"] is None
            and agent_vm._equal(saved["base"]["files"], files)
            and saved["base"]["protected"] == ["note"]
            and agent_vm._equal(saved["identity"], dict(ids, grants=grants, clock=saved["identity"]["clock"]))
            and agent_vm._equal(saved.get("goals"), [goal]), "goal journal mismatch")
    boot["goal"] = {k: goal[k] for k in ("id", "goal", "status", "caps", "tasks")}
    return ids, grants, goal, boot["tasks"]


def run(image, sha, evidence):
    def launch(fd, disk, folder, previous):
        return agent_vm._launch(fd, disk, folder,
                                lambda vm, end: _exercise(vm.process, end, previous))

    return agent_vm._sessions(image, sha, evidence, launch, "paos.standalone.goal_vm.v1", _verify)


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    args = parser.parse_args(argv)
    sha, = args.sha256
    print(json.dumps(run(args.image.absolute(), sha, args.evidence.absolute()), sort_keys=True))


if __name__ == "__main__":
    main()
