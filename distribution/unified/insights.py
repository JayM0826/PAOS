"""Read-only available memory trends. / 只读可用内存趋势。"""

_FIELDS = {"number", "winner", "desktop_mib", "edge_mib", "desktop_low", "edge_low"}


def validate(rows):
    """Accept only a contiguous public window. / 只接受连续的公开报告窗口。"""
    if type(rows) is not list or len(rows) > 8:
        raise ValueError("invalid report window")
    previous = None
    for row in rows:
        if type(row) is not dict or row.keys() != _FIELDS:
            raise ValueError("invalid report fields")
        number = row["number"]
        if (type(number) is not int or not 1 <= number <= 512
                or previous is not None and number != previous + 1):
            raise ValueError("invalid report sequence")
        previous = number
        desktop, edge = row["desktop_mib"], row["edge_mib"]
        if (any(type(n) is not int or not 0 <= n <= 768 for n in (desktop, edge))
                or any(type(row[k]) is not bool for k in ("desktop_low", "edge_low"))):
            raise ValueError("invalid memory reading")
        # KiB determines the winner even if the displayed MiB match.
        # 即使显示的 MiB 相同，仍按 KiB 判定优胜方。
        winner = row["winner"]
        if (type(winner) is not str or winner not in ("desktop", "edge", "equal")
                or desktop != edge and winner != ("desktop" if desktop > edge else "edge")):
            raise ValueError("invalid memory comparison")


def lines(rows):
    """Summarize saved values only. / 仅汇总已保存的读数。"""
    validate(rows)
    if not rows:
        return ("No saved reports to compare.", "Open Files to check saved reports.")

    first, last = rows[0], rows[-1]
    count = len(rows)

    def reading(role):
        start, end = first[role + "_mib"], last[role + "_mib"]
        low = sum(row[role + "_low"] for row in rows)
        value = f"{end} MiB"
        if count > 1:
            delta = end - start
            change = f"{delta:+d}" if delta else "0"
            value = f"{start} to {value} ({change})"
        return f"{role.title()} {value}  Low {low}/{count}"

    heading = (f"Available MiB - report {last['number']} - no trend yet" if count == 1
               else f"Available MiB in saved reports {first['number']} to {last['number']}")
    affected = [role.title() for role in ("desktop", "edge") if last[role + "_low"]]
    if affected:
        warning = "Last report low on " + " and ".join(affected)
        advice = "Check memory use before adding work."
    else:
        warning = "No low memory alert in last report."
        if any(row["desktop_low"] or row["edge_low"] for row in rows):
            advice = "Review earlier alerts in Files."
        else:
            advice = "Open Files to inspect each reading."
    return heading, reading("desktop"), reading("edge"), warning, advice


def standalone_lines(state):
    """Use the guest's latest displayed MiB sample, without requesting a new task.
    仅用来宾最近一次显示的 MiB 采样，不发起新任务。
    """
    if (type(state) is not dict or type(state.get("core")) is not bool
            or any(type(state.get(k)) is not int or not 0 <= state[k] < 10**10
                   for k in ("total", "available", "tasks"))
            or not state["total"] or state["available"] > state["total"]):
        raise ValueError("invalid guest sample")

    if not state["core"]:
        sample = "Core unavailable - sample may be stale."
        action = ("No comparison reports on this device." if state.get("local_disk") is True
                  else "No comparison reports in RAM mode.")
    else:
        # Rounded MiB are the only inputs available on this screen. Do not
        # infer a saved KiB alert or a comparison with an absent peer.
        # 这里只能使用取整的 MiB，不能推断 KiB 告警或生成对端比较结果。
        source = "Last Enter sample" if state["tasks"] else "Boot sample"
        percent = state["available"] * 100 // state["total"]
        sample = f"{source} - {percent}% available"
        action = ("Low memory - check usage before work." if percent < 20
                  else "At least 20% available - monitor usage.")

    return (sample, action, "Offline - no model called.",
            "Online needs transfer consent and budget.",
            "Local needs capable hardware and opt-in.")
