"""Pause a survey, replace its input and resume after a cold boot.
巡检期间修改输入，重算受影响的步骤，冷启动后继续。
"""
import json
from pathlib import Path

from distribution.constellation.machines import require
from . import agent_vm, core_vm, domain_vm


_CAPS = ["memory.read", "file.inspect", "file.protect"]
_GRANT_CAPS = _CAPS + ["file.inspect", "file.protect", "file.protect"]
_CONTENT = "hello again"
_BINDINGS = [(1, None), (2, 1), (4, 2), (5, 2)]


def _status(ask):
    result = {}
    for kind, field in (("process", "threads"), ("network", "interfaces"), ("device", "block_devices")):
        row = ask("resource status " + kind)
        require(type(row) is dict and row.keys() == {"kind", field} and row["kind"] == kind
                and type(row[field]) is int and 1 <= row[field] <= 4096, "invalid status: " + kind)
        result[kind] = row[field]
    return result


def _balances(grants, restored):
    require(type(grants) is list and len(grants) == (6 if restored else 3), "unexpected grant count")
    for n, row in enumerate(grants, 1):
        cap = _GRANT_CAPS[n-1]
        version = None if n == 1 else (1 if n <= 3 else 2)
        require(type(row) is dict and type(row.get("issued")) is int and row["issued"] > 0
                and agent_vm._equal(row, dict(gid=n, actor="alpha", epoch=1, cap=cap,
                    name="" if n == 1 else "note", version=version, uses=2,
                    remaining=2 if n in (3, 6) else 1, revoked=n in (1, 6),
                    issued=row["issued"], expires=row["issued"] + 3600)), "wrong grant scope or balance")


def _exercise(process, deadline, previous):
    commands = []

    def ask(text, expected=None, *, error=None):
        reply = agent_vm._request(process, deadline, text)
        if error:
            require(agent_vm._equal(reply, dict(ok=False, error=error)), "expected rejection: " + text)
        else:
            require(reply.keys() == {"ok", "data"} and reply["ok"] is True
                    and (expected is None or agent_vm._equal(reply["data"], expected)),
                    "unexpected reply: " + text)
        commands.append(text)
        return reply.get("data")

    restored = previous is not None
    ids = ask("identity list")
    domain_vm._identity(ids)
    status = _status(ask)
    draft = dict(id=1, actor="alpha", epoch=1, goal="survey", caps=_CAPS, name="note",
                 version=1, tasks=[], status="preview")
    revised = dict(draft, version=2, tasks=[1], superseded=[2], status="paused")
    if not restored:
        ask("file put note hello", dict(name="note", version=1))
        ask("goal submit alpha delete note", error="invalid")
        ask("goal submit alpha survey note", draft)
        ask("grant list", [])
        ask("task list", [])
        ask("goal step 1 1", error="denied")
        for n, scope in enumerate(("memory.read - 0", "file.inspect note 1", "file.protect note 1"), 1):
            ask(f"resource grant alpha {scope} 2 3600", dict(id=n))
        ask("goal step 1 1", dict(draft, tasks=[1], status="paused"))
        ask("grant revoke 1", True)
        ask("resource call alpha 1", error="denied")
        paused = dict(draft, tasks=[1, 2], status="paused")
        ask("goal step 1 2", paused)
        ask("file put note " + _CONTENT, dict(name="note", version=2))
        ask("goal step 1 3", error="denied")
        ask("goal replan 1 1", error="denied")
        ask("goal show 1", paused)
        ask("goal replan 1 2", revised)
        ask("file protected", [])
        goal = revised
    else:
        old_ids, old_grants, old_tasks = previous
        require(agent_vm._equal(ids, old_ids), "changed identities")
        ask("goal show 1", revised)
        ask("task list", old_tasks)
        ask("grant list", old_grants)
        ask("file protected", [])
        ask("resource call alpha 1", error="denied")
        ask("goal step 1 2", error="denied")
        ask("goal replan 1 2", error="denied")
        for n, cap in enumerate(_CAPS[1:], 4):
            ask(f"resource grant alpha {cap} note 2 2 3600", dict(id=n))
        ask("goal step 1 4", dict(revised, tasks=[1, 3]))
        # The v1 protection grant still has both uses. / 旧版保护授权仍有两次余量。
        ask("goal step 1 3", error="denied")
        ask("resource grant alpha file.protect note 2 2 3600", dict(id=6))
        ask("grant revoke 6", True)
        ask("goal step 1 6", error="denied")
        ask("goal show 1", dict(revised, tasks=[1, 3]))
        goal = dict(revised, tasks=[1, 3, 4], status="done")
        ask("goal step 1 5", goal)
        ask("goal step 1 5", error="denied")
        ask("file protected", ["note"])
        ask("file put note changed", error="denied")

    ask("goal show 1", goal)
    tasks = []
    for n, (grant, version) in enumerate(_BINDINGS[:4 if restored else 2], 1):
        row = ask(f"task receipt {n}")
        value = row.get("result") if type(row) is dict else None
        require(type(value) is int and (0 <= value <= agent_vm.usb.boot.MEMORY
                if n == 1 else value == (5, len(_CONTENT), 1)[n-2]), "wrong task result")
        cap = _GRANT_CAPS[grant-1]
        expected = dict(id=n, cap=cap, status="done", name="" if n == 1 else "note", result=value)
        require(agent_vm._equal(row, expected), "wrong receipt")
        tasks.append(row)
        ask(f"task access {n}", dict(actor="alpha", epoch=1, grant=grant, version=version))
    if restored:
        require(agent_vm._equal(tasks[:2], old_tasks), "changed historical receipts")
    ask("task list", tasks)
    grants = ask("grant list")
    _balances(grants, restored)
    ask("quit", dict(quit=True))
    require(agent_vm._line(process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=commands, tasks=tasks, restored=restored, goal=goal, resources=status,
                remaining=[r["remaining"] for r in grants], _proof=(ids, grants))


def _verify(saved, boot):
    ids, grants = boot.pop("_proof")
    files = {"note": dict(version=2, text=_CONTENT)}
    require(saved.get("schema") == "domain.1" and saved["legacy"] is None
            and agent_vm._equal(saved["base"]["files"], files)
            and saved["base"]["protected"] == (["note"] if boot["restored"] else [])
            and agent_vm._equal(saved["identity"], dict(ids, grants=grants, clock=saved["identity"]["clock"]))
            and agent_vm._equal(saved.get("goals"), [boot["goal"]]), "replan journal mismatch")
    return ids, grants, boot["tasks"]


def run(image, sha, evidence):
    def launch(fd, disk, folder, previous):
        return agent_vm._launch(fd, disk, folder,
                                lambda vm, end: _exercise(vm.process, end, previous))

    return agent_vm._sessions(image, sha, evidence, launch, "paos.standalone.replan_vm.v1", _verify)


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
