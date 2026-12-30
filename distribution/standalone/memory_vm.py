"""Exercise a watched file and a one-use, session-only trigger across two boots.
验证文档事件、仅在本次会话有效的一次触发与重启恢复。

An external label is a suggestion only. / 外部标签仅提供建议，不能证明来源。
"""
import json
import time
from pathlib import Path

from distribution.constellation.machines import require
from . import agent_vm, core_vm, domain_vm


_CAPS = ["memory.read", "file.inspect", "file.protect"]
_GRANT_CAPS = ["memory.read", "file.inspect", "file.inspect", "file.protect"]
_CONTENT = "revised"
_BINDINGS = [(1, None), (2, 2), (3, 3), (4, 3)]
_MEMORY = dict(actor="alpha", goal="survey", name="note", epoch=1, enabled=True,
               version=1, goal_id=None, schedule=None, count=0, review=False,
               observations=[], changes=[], stopped=None)


def _balances(grants, restored):
    require(type(grants) is list and len(grants) == (4 if restored else 2), "unexpected grant count")
    for n, row in enumerate(grants, 1):
        cap = _GRANT_CAPS[n-1]
        version = None if n == 1 else (2 if n == 2 else 3)
        require(type(row) is dict and type(row.get("issued")) is int and row["issued"] > 0
                and agent_vm._equal(row, dict(gid=n, actor="alpha", epoch=1, cap=cap,
                    name="" if n == 1 else "note", version=version, uses=2,
                    remaining=1, revoked=n == 1,
                    issued=row["issued"], expires=row["issued"] + 3600)), "wrong grant scope or balance")


def _exercise(process, deadline, previous, label):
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
    watch = dict(_MEMORY, armed=False)
    current = dict(watch, version=3, goal_id=1)
    sampled = dict(id=1, actor="alpha", epoch=1, goal="survey", caps=_CAPS, name="note",
                   version=2, tasks=[1], status="paused")
    paused = dict(sampled, tasks=[1, 2])
    revised = dict(sampled, version=3, superseded=[2])
    if not restored:
        ask("file put note seed", dict(name="note", version=1))
        ask("memory set alpha survey note", watch)
        ask("memory list", [watch])
        ask("memory arm alpha note 1", error="denied")
        ask("grant list", [])
        ask("task list", [])
        ask("goal list", [])
        ask("resource grant alpha memory.read - 0 2 3600", dict(id=1))
        ask("memory arm alpha note 1", dict(watch, armed=True))
        ask("file put note hello", dict(name="note", version=2))
        ask("memory show alpha note", dict(watch, version=2, goal_id=1))
        ask("goal list", [sampled])
        ask("resource grant alpha file.inspect note 2 2 3600", dict(id=2))
        ask("goal step 1 2", paused)
        ask("file put note " + _CONTENT, dict(name="note", version=3))
        ask("memory show alpha note", current)
        ask("memory suggest alpha note 2 recheck", error="denied")
        ask("memory suggest alpha note 3 " + label, dict(label=label, goal_id=1, version=3, remaining=_CAPS[1:]))
        ask("goal list", [paused])
        ask("grant revoke 1", True)
        ask("resource call alpha 1", error="denied")
        goal = paused
        # ADR-069: timed observation records local metadata only. / 定时观测仅记录本地元数据。
        until = int(time.time()) + 3600
        ask("memory schedule alpha note 1 " + str(until),
            dict(current, schedule=dict(every=1, until=until, last=None)))
        # No serial input while the resident timer runs. The next command can
        # account for at most one sample. / 静置期间不发命令，下一条命令至多补记一次。
        start = time.monotonic()
        time.sleep(4)
        idle_ms = int((time.monotonic() - start) * 1000)
        observed = ask("memory show alpha note")
        rows = observed["observations"]
        require(observed["count"] == len(rows) >= 3 and idle_ms >= 4000
                and all(type(r["at"]) is int and r["version"] == 3
                        and r["bytes"] == len(_CONTENT) for r in rows)
                and all(a["at"] < b["at"] for a, b in zip(rows, rows[1:]))
                and observed["schedule"] == dict(every=1, until=until, last=rows[-1]["at"])
                and observed["review"] is False, "resident idle observations missing")
        changed = ask("memory schedule alpha note 7200 " + str(until))
        count = changed["count"]
        require(count >= len(rows) and changed["observations"][:len(rows)] == rows
                and len(changed["changes"]) == 1 and changed["changes"][0]["every"] == 1
                and changed["changes"][0]["count"] == count, "measured adjustment missing")
        adjusted = ask("memory show alpha note")
        require(adjusted["schedule"]["every"] == 7200 and adjusted["count"] == count + 1
                and len(adjusted["observations"]) == count + 1 and adjusted["review"] is False,
                "adjusted observation missing")
        stopped = ask("memory stop alpha note")
        require(stopped["schedule"] is None and type(stopped["stopped"]) is int
                and stopped["count"] == adjusted["count"]
                and stopped["observations"] == adjusted["observations"], "user stop missing")
    else:
        old_ids, old_grants, old_tasks, old_watch = previous
        require(agent_vm._equal(ids, old_ids), "changed identities")
        current = old_watch
        ask("memory list", [current])
        ask("memory show alpha note", current)
        ask("goal list", [paused])
        ask("task list", old_tasks)
        ask("grant list", old_grants)
        ask("resource call alpha 1", error="denied")
        ask("goal replan 1 3", revised)
        ask("goal step 1 2", error="denied")
        for n, cap in enumerate(_CAPS[1:], 3):
            ask(f"resource grant alpha {cap} note 3 2 3600", dict(id=n))
        ask("goal step 1 3", dict(revised, tasks=[1, 3]))
        goal = dict(revised, tasks=[1, 3, 4], status="done")
        ask("goal step 1 4", goal)
        ask("goal step 1 4", error="denied")
        ask("file protected", ["note"])
        ask("file put note changed", error="denied")
        ask("memory forget alpha note", True)
        ask("memory show alpha note", error="denied")
        ask("memory list", [])

    ask("goal list", [goal])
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
    return dict(commands=commands, tasks=tasks, restored=restored, goal=goal,
                remaining=[r["remaining"] for r in grants], watch=stopped if not restored else None,
                idle=None if restored else dict(milliseconds=idle_ms, samples_at_first_query=len(rows)),
                _proof=(ids, grants))


def _verify(saved, boot):
    ids, grants = boot.pop("_proof")
    files = {"note": dict(version=3, text=_CONTENT)}
    if boot["restored"]:
        require("memories" not in saved, "forgotten watch persisted")
    else:
        require(agent_vm._equal(saved.get("memories"),
                                [{k: v for k, v in boot["watch"].items() if k != "armed"}]),
                "watch journal mismatch")
    require(saved.get("schema") == "domain.1" and saved["legacy"] is None
            and agent_vm._equal(saved["base"]["files"], files)
            and saved["base"]["protected"] == (["note"] if boot["restored"] else [])
            and agent_vm._equal(saved["identity"], dict(ids, grants=grants, clock=saved["identity"]["clock"]))
            and agent_vm._equal(saved.get("goals"), [boot["goal"]]), "memory journal mismatch")
    return ids, grants, boot["tasks"], boot["watch"]


def run(image, sha, evidence, *, label=None):
    require(label is None or type(label) is str and label == "recheck", "unexpected plan label")

    def launch(fd, disk, folder, previous):
        result = agent_vm._launch(fd, disk, folder,
                                  lambda vm, end: _exercise(vm.process, end, previous, label or "recheck"))
        result["suggestion"] = "fixture" if label is None else "external_unverified"
        return result

    return agent_vm._sessions(image, sha, evidence, launch, "paos.standalone.memory_vm.v1", _verify)


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    parser.add_argument("--label", choices=("recheck",), action="append")
    args = parser.parse_args(argv)
    sha, = args.sha256
    label, = args.label or [None]
    print(json.dumps(run(args.image.absolute(), sha, args.evidence.absolute(), label=label), sort_keys=True))


if __name__ == "__main__":
    main()
