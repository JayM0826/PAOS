"""Read-only planning, without grants or I/O. / 只读规划，不授权，不执行 I/O。"""
import re


# Match whole clauses so a negation, write request or unknown tail is never ignored.
# 整句匹配，拒绝忽略否定、写入要求或未知的后半句。
_NOUNS = {
    "resources.read": r"(?:system )?resources?|(?:available |free |system )?memory(?: usage)?|cpu|storage|disk space|系统资源|资源|可用内存|内存(?:使用情况)?|磁盘空间",
    "documents.read": r"documents?|document collection|文档(?:集合)?",
    "files.read": r"(?:single |selected )?file|file size|(?:单个|指定)?文件(?:大小)?",
    "process.read": r"(?:running )?process(?:es)?|process count|(?:运行中(?:的)?)?进程(?:数(?:量)?)?",
    "network.read": r"network(?: interfaces?| status)?|interfaces?|网卡|网络(?:接口|状态)?",
    "devices.read": r"(?:block )?devices?|(?:块)?设备",
    "events.read": r"(?:write )?events?|(?:写入)?事件",
}
_SEPARATOR = re.compile(r"\s*(?:[,，、]\s*(?:(?:and |then )|然后)?|\band then\b|\bthen\b|\band\b|然后|以及|和|并且|并|再)\s*")
_PREFIX = re.compile(
    r"^(?:(?:please )?(?:show(?: me)?|inspect|check|read|report|count|list|measure|get|monitor|how many|how much) (?:the )?(?:number of )?"
    r"|(?:请)?(?:帮我)?(?:查看|查询|显示|检查|统计|读取|列出|看看|监测|获取)(?:一下)?)"
)
_SUFFIX = re.compile(r"(?: are (?:there|running)| is available| count|数量|有多少|有几个)$")


def _local(goal):
    clauses = _SEPARATOR.split(" ".join(goal.lower().split()).rstrip(".。?？"))
    result = []
    for clause in clauses:
        noun = _SUFFIX.sub("", _PREFIX.sub("", clause))
        matches = [cap for cap, pattern in _NOUNS.items() if re.fullmatch(pattern, noun)]
        if len(matches) != 1:
            raise ValueError("unsupported read request")
        result.append(matches[0])
    return result


def _index(catalog):
    if type(catalog) is not list or not 1 <= len(catalog) <= 256:
        raise ValueError("expected a nonempty bounded tool catalog")
    ids, tools, pins = set(), set(), set()
    rows = {}
    for item in catalog:
        if (type(item) is not dict or item.keys() != {"id", "tool", "cap", "pin"}
                or not all(type(v) is str for v in item.values())
                or not re.fullmatch(r"[a-z]{1,24}(?:\.[a-z]{1,24}){2}", item["id"])
                or not re.fullmatch(r"[a-z]{1,24}\.[a-z]{1,24}", item["tool"])
                or not re.fullmatch(r"[a-f0-9]{64}", item["pin"])
                or item["cap"] not in _NOUNS):
            raise ValueError("invalid tool metadata")
        if item["id"] in ids or item["tool"] in tools or item["pin"] in pins:
            raise ValueError("duplicate tool metadata")
        ids.add(item["id"])
        tools.add(item["tool"])
        pins.add(item["pin"])
        rows.setdefault(item["cap"], []).append(item.copy())
    return rows


def plan(catalog, goal, choose=None):
    """Return ordered proposals. Guest must recheck each pin and grant on dispatch.
    按顺序返回建议。来宾执行前必须重新核验每个摘要与授权。
    """
    if type(goal) is not str or not 1 <= len(goal) <= 512 or not goal.strip() or not goal.isprintable():
        raise ValueError("expected a short printable goal")
    rows = _index(catalog)
    choices = tuple(sorted(cap for cap, entries in rows.items() if len(entries) == 1))
    if not choices:
        raise ValueError("no unambiguous tools")
    selected = _local(goal) if choose is None else choose(goal, choices)
    if (type(selected) is not list or not 1 <= len(selected) <= len(choices)
            or any(type(cap) is not str or cap not in choices for cap in selected)
            or len(set(selected)) != len(selected)):
        raise ValueError("unsupported or ambiguous plan")
    if _index(catalog) != rows:
        raise ValueError("catalog changed during planning")
    return [rows[cap][0] for cap in selected]
