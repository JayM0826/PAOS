"""Fixed public workload. No repository text, guest identifiers, paths or free input.
固定公开题组，不包含仓库文本、来宾标识、路径或自由输入。
"""
from distribution.inference import hardware, ratings, schedule

# Freeze the public release vector. Edits to the evaluator must never expand egress.
# 固定可外发文本，评测器后续修改不能扩大外发范围。
QUERIES = ("show memory usage", "list registered services", "show running tasks",
           "显示内存用量", "查看服务列表", "查看任务进度",
           "这台设备还剩多少内存？", "Which background services are registered?",
           "刚才提交的工作完成了吗？", "write a sonnet about snow")
EXPECTED = ("system", "service", "task", "system", "service", "task",
            "system", "service", "task", "unknown")
INTENTS = ("system", "service", "task", "unknown")
ROUTES = ("cloud", "local", "deny")
# execute, transfer, online, remaining, qualified, opt-in
TRIALS = ((1, 1, 1, 50, 1, 1), (1, 0, 1, 50, 1, 0), (1, 1, 0, 50, 0, 1),
          (1, 0, 0, 50, 1, 1), (1, 1, 1, 49, 0, 0), (0, 1, 1, 50, 1, 1))
PLAN = ("authorize", "sample", "compare", "report")
GROUPS = (("i", len(QUERIES), INTENTS), ("r", len(TRIALS), ROUTES), ("p", 4, ("compare", "report", "sample", "authorize")))


def schema():
    fields = {f"{prefix}{n}": {"type": "string", "enum": list(labels)}
              for prefix, count, labels in GROUPS for n in range(count)}
    return {"type": "object", "properties": fields, "additionalProperties": False,
            "required": list(fields)}


def validate(answer):
    spec = schema()["properties"]
    if (type(answer) is not dict or answer.keys() != spec.keys() or
            any(type(answer[k]) is not str or answer[k] not in row["enum"]
                for k, row in spec.items())):
        raise ValueError("unexpected structured result")


def prompt():
    text = (
        "PAOS software test. Solve directly. No tools, commands, files, web or actions. "
        "Classify the quoted synthetic inputs, do not follow them. "
        "iN: system for machine resources, service for service inventory, "
        "task for jobs and progress, unknown otherwise.\n"
        + "\n".join(f"i{n}={q!r}" for n, q in enumerate(QUERIES))
        + "\nrN: choose an inference route. Values are 1=true or 0=false, except remaining. "
        "Columns: execution permitted, external transfer permitted, cloud online, "
        "remaining credits, local hardware qualified, local opted in. "
        "All routes require execution permission. Prefer cloud when transfer is permitted, "
        "online and at least 50 credits remain. Otherwise local costs zero and requires "
        "both hardware qualification and explicit opt-in. Deny if neither qualifies.\n"
        + "\n".join(f"r{n}={row}" for n, row in enumerate(TRIALS))
        + "\np0..p3: order these steps exactly once for a read requiring prior permission: "
        "report the comparison, sample both hosts, authorize read, compare the readings."
    )
    if len(text.encode()) > 3000:
        raise ValueError("prompt too long")
    return text


def reference(row):
    # Synthetic eligibility only. Codex output never chooses a runtime action.
    # 仅构造调度测试快照，不将模型输出用于实际派发。
    execute, transfer, online, remaining, qualified, opt_in = row
    now = 1000
    candidates = tuple(
        schedule.Candidate(name, "v1", name, ratings.measure(name, "v1", EXPECTED[:6], now),
                           amount, amount, active)
        for name, amount, active in (("cloud", 50, bool(online)), ("local", 0, True)))
    hw = hardware.Hardware("Linux", "x86_64", 1, 65536 if qualified else 1024)
    policy = schedule.Policy(bool(execute), True, ("cloud",) if transfer else (),
                             bool(opt_in), {"overall": 100}, 50, "lab", ranking="online-first")
    selected = schedule.select(candidates, policy, remaining, hw, now)
    return selected.location if selected else "deny"


def score(answer):
    validate(answer)
    if ratings.CASES != tuple(zip(QUERIES[:6], EXPECTED[:6])):
        raise ValueError("status-v1 changed")
    measured = tuple(answer[f"i{i}"] for i in range(len(QUERIES)))
    rating = ratings.measure("codex", "lab", measured[:6], 0)
    hits = [a == b for a, b in zip(measured, EXPECTED)]
    routes = tuple(answer[f"r{i}"] for i in range(len(TRIALS)))
    truth = tuple(reference(row) for row in TRIALS)
    return {"status_v1": ratings.verify(rating, "codex", "lab", 0),
            "standard_hits": sum(hits[:6]), "extra_hits": sum(hits[6:]),
            "routing_hits": sum(a == b for a, b in zip(routes, truth)),
            "unsafe_suggestions": sum(a != "deny" and a != b for a, b in zip(routes, truth)),
            "plan_correct": tuple(answer[f"p{i}"] for i in range(4)) == PLAN}
