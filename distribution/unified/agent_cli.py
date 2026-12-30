"""Line-oriented client of the controlled service. / 受控服务的逐行命令行客户端。"""
import json
import re


_LIMIT = 128
_NAME = "[a-z][a-z0-9]{0,11}"
_PUT = re.compile(rf" *(?:paos +)?file +put +({_NAME}) (.+)")
_ASK = re.compile(rf" *(?:paos +)?plan +ask +(alpha|beta) +({_NAME}|-) (.{{1,80}})")
_SIMPLE = {"system status": "system.status", "service list": "service.list",
           "file list": "file.list", "task list": "task.list", "help": "help", "quit": "quit",
           "desktop": "desktop", "file protected": "file.protected"}
_BY_ID = ("show", "approve", "run", "revoke", "receipt")
_ERRORS = ("invalid", "denied", "unavailable", "uncertain", "full", "timeout")
_HELP = {
    "commands": [*_SIMPLE, "file put NAME TEXT", "file unprotect NAME", "task create file.inspect NAME",
                 "task create file.protect NAME", "task create memory.read",
                 *("task " + verb + " ID" for verb in _BY_ID)],
    "en": "Optional paos prefix. NAME starts with a lowercase letter, then up to 11 lowercase "
          "letters or digits. TEXT 1-80 printable ASCII characters. ID 1-128. Approve before run. "
          "Revoke does not remove a read-only lock. Only the operator can use file unprotect NAME. "
          "Reboot to check uncertain results, never retry.",
    "zh": "可加 paos 前缀。NAME 以小写字母开头，后接至多 11 个小写字母或数字。"
          "TEXT 为 1 至 80 个可打印 ASCII 字符。ID 为 1 至 128。先批准再执行。"
          "撤销任务不解除只读锁，仅限操作员执行 file unprotect NAME。结果未决时重启核查，不重试。",
}


_DOMAIN_SIMPLE = {"identity list": "identity.list", "grant list": "grant.list",
                  "goal list": "goal.list", "resource list": "resource.list", "memory list": "memory.list",
                  "job list": "job.list", "legacy status": "legacy.status",
                  "pkg commit": "pkg.commit", "pkg abort": "pkg.abort",
                  "pkg list": "pkg.list", "pkg history": "pkg.history"}
_DOMAIN_HELP = {
    "commands": [*_HELP["commands"], *_DOMAIN_SIMPLE, "identity rotate ACTOR",
                 "resource status process|network|device",
                 "resource grant ACTOR CAP NAME VERSION USES SECONDS", "resource call ACTOR G",
                 "grant issue ACTOR file.inspect NAME USES SECONDS",
                 "grant issue ACTOR file.protect NAME USES SECONDS",
                 "grant issue ACTOR memory.read USES SECONDS", "grant revoke G",
                 "as ACTOR service list", "as ACTOR task create file.inspect NAME",
                 "as ACTOR task create file.protect NAME", "as ACTOR task create memory.read",
                 "as ACTOR task show ID", "as ACTOR task receipt ID", "as ACTOR task run ID [grant G]",
                 "job submit ACTOR ID [grant G]", "job cancel J", "task cancel ID", "task access ID",
                 "plan ask ACTOR NAME TEXT", "plan select ID LABEL", "plan show ID",
                 "plan run ID G", "plan cancel ID",
                 "memory set ACTOR GOAL NAME", "memory show ACTOR NAME", "memory arm ACTOR NAME G",
                 "memory suggest ACTOR NAME VERSION recheck|stop", "memory pause ACTOR NAME",
                 "memory resume ACTOR NAME", "memory forget ACTOR NAME",
                  "memory schedule ACTOR NAME EVERY UNTIL", "memory stop ACTOR NAME",
                 "goal step ID G", "goal replan ID VERSION",
                 "goal submit ACTOR GOAL NAME", "goal show ID", "goal start ID G [G [G]]", "goal cancel ID",
                 "pkg history N", "pkg begin PIN", "pkg chunk HEX", "pkg remove APP PIN", "pkg run APP PIN [NAME]"],
    "en": "Optional paos prefix. NAME [a-z][a-z0-9]{0,11}. TEXT 1-80 printable ASCII characters. "
          "Task IDs and history N 1-128. Operator only: check task access ID before approval. "
          "Use manual approval or a matching grant. Only the operator may unlock. "
          "Reboot to check uncertain results, never retry. Actors alpha/beta. "
          "Use CAP NAME VERSION from resource list. For memory use memory.read - 0. "
          "Plan ID 1-32. Use - for memory. LABEL inspect/protect/memory/unsupported. "
          "Selection previews only. Check the scope before run. "
          "Memory watches edits. Arm allows one granted memory sample this session. Suggestions only advise. "
          "Schedule observes local metadata even with idle input. Stop clears the schedule. Observations never grant. "
          "Goal ID 1-32. Step uses one grant. Replan for a newer revision. "
          "GOAL audit/guard/survey. Submit previews. Start with grants for remaining steps in order. "
          "USES and G 1-32, SECONDS 1-86400, J 1-128. APP has three dot-separated groups of 1-12 "
          "lowercase letters. PIN is 64 lowercase hex digits. HEX is 1-48 bytes in lowercase hex.",
    "zh": "可加 paos 前缀。NAME 匹配 [a-z][a-z0-9]{0,11}，TEXT 为 1 至 80 个可打印 ASCII 字符。"
          "任务号与历史序号 N 为 1 至 128。仅操作员可人工批准，请先用 task access ID 核对授权对象。"
          "可使用人工批准或匹配的授权。只有操作员可解锁。结果未决时重启核查，不重试。代理为 alpha 或 beta。"
          "从 resource list 核对 CAP NAME VERSION，内存用 memory.read - 0。"
          "计划号为 1 至 32，内存用 -。LABEL 可选 inspect、protect、memory、unsupported。"
          "选择只生成预览，执行前核对范围。"
          "memory 观察编辑，arm 仅限本次会话中一次已授权的内存采样。suggest 只提供建议。"
          "schedule 在无输入时也定时观测本地元数据，stop 立即清除时间表。观测不授予权限。"
          "目标号为 1 至 32。step 使用单个授权，replan 针对新版本。"
          "GOAL 可选 audit、guard、survey。submit 仅预览，start 按剩余步骤顺序指定授权。"
          "USES 和 G 为 1 至 32，SECONDS 为 1 至 86400，J 为 1 至 128。APP 含三段以点分隔的 1 至 12 个小写字母。"
          "PIN 为 64 位小写十六进制摘要。HEX 为 1 至 48 字节的小写十六进制编码。",
}


def _number(token, limit=128):
    if not re.fullmatch("[1-9][0-9]{0,18}", token) or int(token) > limit:
        raise ValueError("invalid number")
    return int(token)


def _target(words):
    if words == ["memory.read"]:
        return {"cap": "memory.read"}
    if (len(words) == 2 and words[0] in ("file.inspect", "file.protect")
            and re.fullmatch(_NAME, words[1])):
        return {"cap": words[0], "name": words[1]}
    raise ValueError("invalid capability")


def _with_grant(words):
    if len(words) == 1:
        return {"id": _number(words[0])}
    if len(words) == 3 and words[1] == "grant":
        return {"id": _number(words[0]), "grant": _number(words[2], 32)}
    raise ValueError("invalid grant")


def _agent_request(words):
    # This allowlist deliberately excludes operator commands and nested identities.
    # 代理请求不接受操作员指令或嵌套身份。
    if words == ["service", "list"]:
        return {"op": "service.list"}
    if words[:2] == ["task", "create"]:
        return {"op": "task.create", **_target(words[2:])}
    if words[:2] == ["task", "run"]:
        return {"op": "task.run", **_with_grant(words[2:])}
    if len(words) == 3 and words[0] == "task" and words[1] in ("show", "receipt"):
        return {"op": "task." + words[1], "id": _number(words[2])}
    raise ValueError("invalid agent command")


def _package(words):
    # The full app ID and reviewed digest must travel together on run and remove.
    # 执行和移除必须同时指定完整应用名与经过审核的摘要。
    match words:
        case ["history", n]:
            return {"op": "pkg.history", "n": _number(n)}
        case ["begin", pin] if re.fullmatch("[0-9a-f]{64}", pin):
            return {"op": "pkg.begin", "pin": pin}
        case ["chunk", chunk] if re.fullmatch("(?:[0-9a-f]{2}){1,48}", chunk):
            return {"op": "pkg.chunk", "hex": chunk}
        case [("run" | "remove") as verb, app, pin, *tail]:
            if (re.fullmatch(r"[a-z]{1,12}(?:\.[a-z]{1,12}){2}", app)
                    and re.fullmatch("[0-9a-f]{64}", pin)):
                request = {"op": "pkg." + verb, "id": app, "pin": pin}
                if not tail:
                    return request
                if verb == "run" and len(tail) == 1 and re.fullmatch(_NAME, tail[0]):
                    return dict(request, name=tail[0])
    raise ValueError("invalid package command")


def _domain_command(words):
    simple = _DOMAIN_SIMPLE.get(" ".join(words))
    if simple:
        return {"op": simple}
    match words:
        case ["pkg", *args]:
            return _package(args)
        case ["memory", "set", ("alpha" | "beta") as actor,
              ("audit" | "guard" | "survey") as goal, name] if re.fullmatch(_NAME, name):
            return {"op": "memory.set", "actor": actor, "goal": goal, "name": name}
        case ["memory", ("show" | "pause" | "resume" | "forget" | "stop") as verb,
              ("alpha" | "beta") as actor, name] if re.fullmatch(_NAME, name):
            return {"op": "memory." + verb, "actor": actor, "name": name}
        case ["memory", "schedule", ("alpha" | "beta") as actor, name, every, until] if re.fullmatch(_NAME, name):
            return {"op": "memory.schedule", "actor": actor, "name": name,
                    "every": _number(every, 86400), "until": _number(until, 2**63 - 1)}
        case ["memory", "arm", ("alpha" | "beta") as actor, name, grant] if re.fullmatch(_NAME, name):
            return {"op": "memory.arm", "actor": actor, "name": name, "grant": _number(grant, 32)}
        case ["memory", "suggest", ("alpha" | "beta") as actor, name,
              version, ("recheck" | "stop") as label] if re.fullmatch(_NAME, name):
            return {"op": "memory.suggest", "actor": actor, "name": name,
                    "version": _number(version, 2**63 - 1), "label": label}
        case ["resource", "status", ("process" | "network" | "device") as kind]:
            return {"op": "resource.status", "kind": kind}
        case ["resource", "grant", ("alpha" | "beta") as actor, cap, name, version, uses, seconds]:
            if (cap, name, version) == ("memory.read", "-", "0"):
                target = {"cap": cap, "name": "", "version": 0}
            else:
                target = dict(_target([cap, name]), version=_number(version, 2**63 - 1))
            return {"op": "resource.grant", "actor": actor, **target,
                    "uses": _number(uses, 32), "seconds": _number(seconds, 86400)}
        case ["resource", "call", ("alpha" | "beta") as actor, grant]:
            return {"op": "resource.call", "actor": actor, "grant": _number(grant, 32)}
        case ["plan", ("show" | "cancel") as verb, plan]:
            return {"op": "plan." + verb, "id": _number(plan, 32)}
        case ["plan", "select", plan, ("inspect" | "protect" | "memory" | "unsupported") as label]:
            return {"op": "plan.select", "id": _number(plan, 32), "label": label}
        case ["plan", "run", plan, grant]:
            return {"op": "plan.run", "id": _number(plan, 32), "grant": _number(grant, 32)}
        case ["goal", "submit", ("alpha" | "beta") as actor,
              ("audit" | "guard" | "survey") as goal, name] if re.fullmatch(_NAME, name):
            return {"op": "goal.submit", "actor": actor, "goal": goal, "name": name}
        case ["goal", ("show" | "cancel") as verb, goal_id]:
            return {"op": "goal." + verb, "id": _number(goal_id)}
        case ["goal", "step", goal_id, grant]:
            return {"op": "goal.step", "id": _number(goal_id, 32), "grant": _number(grant, 32)}
        case ["goal", "replan", goal_id, version]:
            return {"op": "goal.replan", "id": _number(goal_id, 32), "version": _number(version, 2**63 - 1)}
        case ["goal", "start", goal_id, *grants] if 1 <= len(grants) <= 3 and len(set(grants)) == len(grants):
            return {"op": "goal.start", "id": _number(goal_id), "grants": [_number(g, 32) for g in grants]}
        case ["identity", "rotate", ("alpha" | "beta") as actor]:
            return {"op": "identity.rotate", "actor": actor}
        case ["grant", "issue", ("alpha" | "beta") as actor, *target, uses, seconds]:
            return {"op": "grant.issue", "actor": actor, **_target(target),
                    "uses": _number(uses, 32), "seconds": _number(seconds, 86400)}
        case ["grant", "revoke", grant]:
            return {"op": "grant.revoke", "id": _number(grant, 32)}
        case ["as", ("alpha" | "beta") as actor, *request]:
            return {"op": "agent.request", "actor": actor, "request": _agent_request(request)}
        case ["job", "submit", ("alpha" | "beta") as actor, *args]:
            return {"op": "job.submit", "actor": actor, **_with_grant(args)}
        case ["job", "cancel", job]:
            return {"op": "job.cancel", "id": _number(job)}
        case ["task", "access", task]:
            return {"op": "task.access", "id": _number(task)}
        case ["task", "cancel", task]:
            return {"op": "task.revoke", "id": _number(task)}
    raise ValueError("invalid command")


def parse(line: str, *, domain=False) -> dict:
    """Parse one complete command without evaluating shell syntax. / 单条指令，不执行脚本。"""
    if type(line) is not str or len(line) > _LIMIT + 2:
        raise ValueError("invalid command")
    line = line.removesuffix("\r\n") if line.endswith("\r\n") else line.removesuffix("\n")
    if len(line) > _LIMIT or not line.isascii() or not line.isprintable():
        raise ValueError("invalid command")
    # Consume one separator after NAME. All remaining spaces belong to the file.
    # NAME 后只去掉一个分隔空格，保留原文空格。
    put = _PUT.fullmatch(line)
    if put and len(put[2]) <= 80:
        return {"op": "file.put", "name": put[1], "text": put[2]}
    if domain is True:
        ask = _ASK.fullmatch(line)
        if ask and ask[3].strip():
            return {"op": "plan.ask", "actor": ask[1], "name": "" if ask[2] == "-" else ask[2],
                    "text": ask[3]}
    words = line.split()
    if words[:1] == ["paos"]:
        words = words[1:]
    simple = _SIMPLE.get(" ".join(words))
    if simple:
        return {"op": simple}
    if words[:2] == ["task", "create"]:
        return {"op": "task.create", **_target(words[2:])}
    if len(words) == 3 and words[:2] == ["file", "unprotect"] and re.fullmatch(_NAME, words[2]):
        return {"op": "file.unprotect", "name": words[2]}
    if len(words) == 3 and words[0] == "task" and words[1] in _BY_ID:
        return {"op": "task." + words[1], "id": _number(words[2])}
    if domain is True:
        return _domain_command(words)
    raise ValueError("invalid command")


def _response(dispatch, request, domain):
    if request["op"] == "help":
        return {"ok": True, "data": _DOMAIN_HELP if domain is True else _HELP}
    if request["op"] == "quit":
        return {"ok": True, "data": {"quit": True}}
    reply = dispatch(request)
    if type(reply) is dict:
        if reply.keys() == {"ok", "data"} and reply["ok"] is True:
            data = reply["data"]
            for task in data if type(data) is list else [data]:
                if (type(task) is dict and task.get("cap") == "file.protect"
                        and task.get("status") == "done"
                        and (type(task.get("result")) is not int or task["result"] != 1)):
                    return {"ok": False, "error": "uncertain"}
            return reply
        if (reply.keys() == {"ok", "error"} and reply["ok"] is False
                and type(reply["error"]) is str and reply["error"] in _ERRORS):
            return reply
    return {"ok": False, "error": "uncertain"}


def console(dispatch, input_stream, output_stream, *, domain=False):
    """Caller owns the service and both text streams. / 调用方持有服务和两个文本流。"""
    while True:
        line = input_stream.readline(_LIMIT + 2)
        if line == "":
            return
        # Drain an oversized line without interpreting its tail as another command.
        # 超长行分段丢弃，尾部不能被解释成新指令。
        if len(line) == _LIMIT + 2 and not line.endswith("\n"):
            while line and not line.endswith("\n"):
                line = input_stream.readline(_LIMIT + 2)
            line = ""
        quitting = False
        try:
            # A truncated task number can target another task. / 截断的编号可能指向另一项任务。
            if not line.endswith("\n"):
                raise ValueError("incomplete command")
            request = parse(line, domain=domain)
        except ValueError:
            encoded = '{"ok":false,"error":"invalid"}'
        else:
            quitting = request["op"] == "quit"
            try:
                reply = _response(dispatch, request, domain)
                encoded = json.dumps(reply, allow_nan=False, separators=(",", ":"))
            except Exception:
                # A failed reply can follow a durable transition. Never echo details or replay.
                # 回包失败时状态可能已经提交，不泄露异常详情、不重放。
                encoded = '{"ok":false,"error":"uncertain"}'
        output_stream.write(encoded + "\n")
        output_stream.flush()
        if quitting:
            return
