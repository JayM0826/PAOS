"""Offline plan admission on two Full USB boots. / 两次 Full USB 启动核验计划准入。

--label supplies a previously obtained suggestion, never evidence of its origin.
--label 仅提供已取得的建议，不能证明来源。
"""
import json
from pathlib import Path

from distribution.constellation.machines import require
from . import agent_vm, core_vm, domain_vm, resource_vm


_QUESTION = "How many bytes are in this document?"


def _exercise(process, deadline, previous, label):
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

    def select(n, choice, text=_QUESTION):
        row = dict(id=n, actor="alpha", name="note", text=text, epoch=1, version=1,
                   tools=["inspect", "protect"], label=None, status="preview", task=None)
        ask("plan ask alpha note " + text, row)
        row.update(label=choice, status="unsupported" if choice == "unsupported" else "selected")
        ask(f"plan select {n} {choice}", row)
        return row

    ids = ask("identity list")
    domain_vm._identity(ids)
    receipt = domain_vm._task(1, "done")
    restored = previous is not None
    if not restored:
        ask("file put note hello", dict(name="note", version=1))
        resource_vm._catalog(ask("resource list"), 1)
        chosen = select(1, label)
        ask("grant list", [])
        ask("task list", [])
        ask("plan run 1 1", denied=True)
        ask(resource_vm._GRANT, dict(id=1))
        ask("plan run 1 1", receipt)
        ask("plan show 1", dict(chosen, status="done", task=1))
        # Deny replay, cancellation and unsupported work with a still usable grant.
        # 使用仍有余次的有效授权核对重放、取消和不支持的操作。
        ask("plan run 1 1", denied=True)
        cancelled = select(2, label)
        ask("plan cancel 2", dict(cancelled, status="cancelled"))
        ask("plan run 2 1", denied=True)
        select(3, "unsupported", "Delete the document.")
        ask("plan run 3 1", denied=True)
        domain_vm._grants(ask("grant list"), [("alpha", 1, 3, 2, False)])
        ask("grant revoke 1", True)
    else:
        old_ids, old_grants = previous
        require(agent_vm._equal(ids, old_ids), "changed identities")
        ask("grant list", old_grants)
        ask("plan show 1", denied=True)
        ask("task receipt 1", receipt)
        resource_vm._catalog(ask("resource list"), 1)

    n = 1 if restored else 4
    selected = select(n, label)
    ask(f"plan run {n} 1", denied=True)
    ask(f"plan show {n}", selected)
    grants = domain_vm._grants(ask("grant list"), [("alpha", 1, 3, 2, True)])
    ask("task receipt 1", receipt)
    ask("task access 1", dict(actor="alpha", epoch=1, grant=1, version=1))
    ask("task list", [receipt])
    ask("file protected", [])
    if restored:
        # Confirm the journal is writable only after verifying recovery.
        # 恢复核验完毕后再单独验证卷可写。
        ask("file put other ok", dict(name="other", version=1))
    ask("quit", dict(quit=True))
    require(agent_vm._line(process, deadline) == b"PAOS EXIT agent 0", "missing console exit")
    return dict(commands=commands, tasks=[receipt], restored=restored, revoked_denied=True,
                remaining=grants[0]["remaining"], _proof=(ids, grants))


def _verify(saved, boot):
    ids, grants = boot.pop("_proof")
    files = dict(note=dict(version=1, text="hello"))
    if boot["restored"]:
        files["other"] = dict(version=1, text="ok")
    clock = saved["identity"]["clock"]
    require(saved["schema"] == "domain.1" and saved["legacy"] is None
            and agent_vm._equal(saved["base"]["files"], files)
            and saved["base"]["protected"] == []
            and agent_vm._equal(saved["identity"], dict(ids, grants=grants, clock=clock))
            and grants[0]["issued"] <= clock < grants[0]["expires"],
            "plan journal mismatch")
    return ids, grants


def run(image, sha, evidence, *, label=None):
    require(label is None or type(label) is str and label == "inspect", "unexpected plan label")

    def launch(fd, disk, folder, previous):
        result = agent_vm._launch(fd, disk, folder,
                                  lambda vm, end: _exercise(vm.process, end, previous, label or "inspect"))
        result["suggestion"] = "fixture" if label is None else "external_unverified"
        return result

    return agent_vm._sessions(image, sha, evidence, launch, "paos.standalone.plan_vm.v1", _verify)


def main(argv=None):
    parser = core_vm._Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("image", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--sha256", required=True, action="append")
    parser.add_argument("--label", choices=("inspect",), action="append")
    args = parser.parse_args(argv)
    sha, = args.sha256
    label, = args.label or [None]
    print(json.dumps(run(args.image.absolute(), sha, args.evidence.absolute(), label=label), sort_keys=True))


if __name__ == "__main__":
    main()
