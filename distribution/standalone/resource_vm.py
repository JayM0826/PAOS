"""Offline resource discovery, delegation and revocation across two Full USB boots.
离线双启动核验资源发现、委托执行与持久撤销。
"""
import json
from pathlib import Path

from distribution.constellation.machines import require
from . import agent_vm, core_vm, domain_vm


_GRANT = "resource grant alpha file.inspect note 1 3 3600"
_CALL = "resource call alpha 1"


def _catalog(rows, version):
    expected = [dict(cap="memory.read", name="", version=0)]
    if version:
        expected.extend(dict(cap=cap, name="note", version=version)
                        for cap in ("file.inspect", "file.protect"))
    require(type(rows) is list and len(rows) == len(expected)
            and all(any(agent_vm._equal(row, item) for row in rows) for item in expected),
            "unexpected discovery result")


def _exercise(process, deadline, previous):
    commands = []

    def ask(text, expected=None, *, denied=False):
        reply = agent_vm._request(process, deadline, text)
        if denied:
            require(agent_vm._equal(reply, agent_vm._DENIED), "expected denial: " + text)
        else:
            require(reply.keys() == {"ok", "data"} and reply["ok"] is True
                    and (expected is None or agent_vm._equal(reply["data"], expected)),
                    "unexpected reply: " + text)
        commands.append(text)
        return reply.get("data")

    ids = ask("identity list")
    domain_vm._identity(ids)
    receipt = domain_vm._task(1, "done")
    restored = previous is not None
    if not restored:
        _catalog(ask("resource list"), 0)
        ask("file put note hello", dict(name="note", version=1))
        _catalog(ask("resource list"), 1)
        ask(_CALL, denied=True)
        ask(_GRANT, dict(id=1))
        ask("resource call beta 1", denied=True)
        ask("task list", [])
        ask(_CALL, receipt)
        domain_vm._grants(ask("grant list"), [("alpha", 1, 3, 2, False)])
        ask("grant revoke 1", True)
    else:
        old_ids, old_grants = previous
        require(agent_vm._equal(ids, old_ids), "changed identities")
        ask("grant list", old_grants)
        _catalog(ask("resource list"), 1)

    # The first denial after reboot precedes any resource change.
    # 重启后先核对撤销，排除文件变化引起的拒绝。
    ask(_CALL, denied=True)
    expected = [("alpha", 1, 3, 2, True)]
    if restored:
        ask(_GRANT, dict(id=2))
        ask("file put note updated", dict(name="note", version=2))
        _catalog(ask("resource list"), 2)
        ask(_GRANT, denied=True)
        ask("resource call alpha 2", denied=True)
        expected.append(("alpha", 1, 3, 3, False))
    grants = domain_vm._grants(ask("grant list"), expected)
    ask("task receipt 1", receipt)
    ask("task access 1", dict(actor="alpha", epoch=1, grant=1, version=1))
    ask("task list", [receipt])
    ask("quit", dict(quit=True))
    require(agent_vm._line(process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=commands, tasks=[receipt], restored=restored, revoked_denied=True,
                remaining=[g["remaining"] for g in grants], _proof=(ids, grants))


def _verify(saved, boot):
    ids, grants = boot.pop("_proof")
    note = dict(version=2, text="updated") if boot["restored"] else dict(version=1, text="hello")
    clock = saved["identity"]["clock"]
    require(saved.get("schema") == "domain.1" and saved["legacy"] is None
            and agent_vm._equal(saved["base"]["files"], dict(note=note))
            and saved["base"]["protected"] == []
            and agent_vm._equal(saved["identity"], dict(ids, grants=grants, clock=clock))
            and all(row["issued"] <= clock < row["expires"] for row in grants),
            "resource journal mismatch")
    return ids, grants


def run(image, sha, evidence):
    def launch(fd, disk, folder, previous):
        return agent_vm._launch(fd, disk, folder,
                                lambda vm, end: _exercise(vm.process, end, previous))

    return agent_vm._sessions(image, sha, evidence, launch, "paos.standalone.resource_vm.v1", _verify)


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
