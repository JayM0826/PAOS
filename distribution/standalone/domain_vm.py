"""Two offline Full boots with actor isolation and scoped grants.
离线启动两次 Full，验证身份隔离、限次授权与后台任务回执。
"""
from copy import deepcopy
import json
from pathlib import Path
import re
import time

from distribution.constellation.machines import require
from . import agent_vm, core_vm


def _task(n, status="draft"):
    return dict(id=n, cap="file.inspect", name="note", status=status,
                result=5 if status == "done" else None)


def _identity(data):
    require(type(data) is dict and data.keys() == {"owner", "agents"}
            and type(data["agents"]) is dict and data["agents"].keys() == {"alpha", "beta"},
            "missing identities")
    labels = [data["owner"]]
    for row in data["agents"].values():
        require(type(row) is dict and row.keys() == {"id", "epoch"}
                and type(row["epoch"]) is int and row["epoch"] == 1, "unexpected initial agent")
        labels.append(row["id"])
    require(all(type(label) is str and re.fullmatch("[0-9a-f]{32}", label) for label in labels)
            and len(set(labels)) == 3, "invalid identity labels")


def _grants(rows, expected):
    require(type(rows) is list and len(rows) == len(expected), "unexpected grant count")
    for gid, (row, (actor, epoch, uses, left, revoked)) in enumerate(zip(rows, expected), 1):
        require(type(row) is dict and type(row.get("issued")) is int and row["issued"] > 0
                and agent_vm._equal(row, dict(gid=gid, actor=actor, epoch=epoch, cap="file.inspect",
                    name="note", version=1, uses=uses, remaining=left, revoked=revoked,
                    issued=row["issued"], expires=row["issued"]+3600)), "grant scope or balance changed")
    return rows


def _jobs(ask, deadline):
    # Poll status only. A timeout never resubmits either task.
    # 只轮询状态，超时绝不重新派发任务。
    end = min(deadline, time.monotonic() + 45)
    expected = [dict(id=1, actor="alpha", task=4, status="done"),
                dict(id=2, actor="beta", task=5, status="done")]
    while time.monotonic() < end:
        jobs = ask("job list", until=end)
        require(type(jobs) is list and len(jobs) == 2, "missing jobs")
        for row, job in zip(jobs, expected):
            require(type(row) is dict and row.get("status") in ("queued", "running", "done")
                    and agent_vm._equal(dict(row, status="done"), job), "unexpected job status")
        if jobs == expected:
            return jobs
        time.sleep(.25)
    raise agent_vm.Failure("jobs did not settle")


def _exercise(process, deadline, previous):
    commands = []
    restore = previous is not None

    def ask(text, expected=None, *, denied=False, until=deadline):
        reply = agent_vm._request(process, until, text)
        if denied:
            require(agent_vm._equal(reply, agent_vm._DENIED), "missing denial: " + text)
        else:
            require(reply.keys() == {"ok", "data"} and reply["ok"] is True
                    and (expected is None or agent_vm._equal(reply["data"], expected)),
                    "unexpected response: " + text)
        if text != "job list" or commands[-1:] != [text]:
            commands.append(text)
        return reply.get("data")

    create = "as alpha task create file.inspect note"
    issue = "grant issue alpha file.inspect note "
    jobs = []
    if not restore:
        ask("file put note hello", dict(name="note", version=1))
        ids = ask("identity list")
        _identity(ids)
        ask("grant list", [])
        ask(issue + "2 3600", dict(id=1))
        ask(create, _task(1))
        ask("as beta task run 1 grant 1", denied=True)
        _grants(ask("grant list"), [("alpha", 1, 2, 2, False)])
        ask("as alpha task run 1 grant 1", _task(1, "done"))
        ask("task receipt 1", _task(1, "done"))
        ask(create, _task(2))
        tasks = [_task(1, "done"), _task(2)]
        grants = _grants(ask("grant list"), [("alpha", 1, 2, 1, False)])
    else:
        ids, first = previous
        ask("identity list", ids)
        ask("grant list", first)
        ask("task receipt 1", _task(1, "done"))
        ask("as alpha task run 2 grant 1", _task(2, "done"))
        ask(create, _task(3))
        ask("as alpha task run 3 grant 1", denied=True)
        ask("task show 3", _task(3))
        ask(issue + "1 3600", dict(id=2))
        ids = deepcopy(ids)
        ids["agents"]["alpha"]["epoch"] += 1
        ask("identity rotate alpha", True)
        ask("identity list", ids)
        ask("task show 3", _task(3, "revoked"))
        # A new task in the new epoch must not spend the old unused grant.
        # 新代次的全新任务也不能消费旧代次剩余的授权。
        ask(create, _task(4))
        ask("as alpha task run 4 grant 2", denied=True)
        ask("as beta task create file.inspect note", _task(5))
        ask(issue + "1 3600", dict(id=3))
        ask("grant issue beta file.inspect note 1 3600", dict(id=4))
        ask("job submit alpha 4 grant 3", dict(id=1))
        ask("job submit beta 5 grant 4", dict(id=2))
        jobs = _jobs(ask, deadline)
        tasks = [_task(i, "revoked" if i == 3 else "done") for i in range(1, 6)]
        for n in (2, 4, 5):
            ask(f"task receipt {n}", tasks[n-1])
        grants = _grants(ask("grant list"), [("alpha", 1, 2, 0, True), ("alpha", 1, 1, 1, True),
                                              ("alpha", 2, 1, 0, False), ("beta", 1, 1, 0, False)])
    access = [("alpha", 1, 1), ("alpha", 1, 1 if restore else None)]
    if restore:
        access.extend([("alpha", 1, None), ("alpha", 2, 3), ("beta", 1, 4)])
    for n, (actor, epoch, grant) in enumerate(access, 1):
        ask(f"task access {n}", dict(actor=actor, epoch=epoch, grant=grant, version=1))
    ask("task list", tasks)
    ask("quit", dict(quit=True))
    require(agent_vm._line(process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=commands, tasks=tasks, jobs=jobs, restored=restore,
                remaining=[row["remaining"] for row in grants], _proof=(ids, grants))


def _boot(fd, state, folder, previous):
    return agent_vm._launch(fd, state, folder, lambda vm, end: _exercise(vm.process, end, previous))


def _verify(saved, boot):
    # Keep raw identity labels in the private volume only, never in public reports.
    # 身份标识只留在私有卷中，不写入报告。
    ids, grants = boot.pop("_proof")
    require(saved.get("schema") == "domain.1" and saved["legacy"] is None
            and agent_vm._equal(saved["base"]["files"], {"note": dict(version=1, text="hello")})
            and agent_vm._equal(saved["identity"], dict(ids, grants=grants,
                                                        clock=saved["identity"]["clock"])),
            "domain journal mismatch")
    return ids, grants


def run(image, sha, evidence):
    return agent_vm._sessions(image, sha, evidence, _boot, "paos.standalone.domain_vm.v1", _verify)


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
