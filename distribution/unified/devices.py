"""Read-only device summary from a validated resident snapshot. / 从已校验快照生成只读设备摘要。"""


def lines(state):
    # Discovery does not establish trust or Micro health. / 发现不能证明可信或 Micro 健康。
    status = state["status"]
    if status in ("panel", "worker"):
        status += " reset"
    edge = "seen" if state["edge"] else "unseen"
    grant = "on" if state["allowed"] else "off"
    guard = "  Blocked" if state["blocked"] else ""
    if not state["remaining"] or state["credit"] < 320:
        hint = "Esc twice then 6 to review budget"
    elif state["blocked"]:
        hint = "Esc twice then 5 to check guard"
    elif not state["worker"]:
        hint = "Esc twice then 4 to check services"
    elif not state["edge"]:
        hint = "Check Edge power and network"
    elif not state["allowed"]:
        hint = "Esc twice then 5 to review access"
    else:
        hint = "Esc twice then 3 to view assistant"
    return (
        f"Full {status}  Edge {edge}{guard}",
        "Micro via Edge  No live status here",
        f"Grant {grant}  Core runs left {state['remaining']}",
        f"Simulated uUSD left {state['credit']}",
        hint,
    )
