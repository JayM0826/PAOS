"""Offline status-v1 policy replay / 离线复算评分和资格。

G3 WP-033A/B · ADR-029 · REQ-094/097/098
Synthetic predictions only. No provenance, authority or model dispatch.
仅使用模拟预测，不验证来源、不授权、不调用模型。
"""

# Frozen independently from crates/paos-cli/src/rating.rs. Never accept an
# answer key or a caller's correctness flag as evidence.
STATUS_V1 = (
    ("show memory usage", "system"),
    ("list registered services", "service"),
    ("show running tasks", "task"),
    ("显示内存用量", "system"),
    ("查看服务列表", "service"),
    ("查看任务进度", "task"),
)
PROFILES = ("compact", "context")


def _answers(rows):
    if type(rows) is not list or len(rows) != len(PROFILES) * len(STATUS_V1):
        raise ValueError("incomplete status-v1 evidence")
    predictions = {}
    for row in rows:
        if (type(row) is not dict or row.keys() != {"profile", "text", "label"}
                or any(type(value) is not str for value in row.values())):
            raise ValueError("invalid prediction fields")
        key = row["profile"], row["text"]
        if key in predictions or row["label"] not in ("system", "service", "task", "unknown"):
            raise ValueError("duplicate prediction or invalid label")
        predictions[key] = row["label"]
    try:
        return {
            profile: [predictions[profile, text] for text, _ in STATUS_V1]
            for profile in PROFILES
        }
    except KeyError:
        raise ValueError("missing profile or probe") from None


def replay(rows, operation, budget_kib, available):
    """Return a fixture decision. Availability is separate from complete evidence."""
    if (type(operation) is not str or operation not in ("standard", "precise")
            or type(budget_kib) is not int or not 0 <= budget_kib < 2**64
            or type(available) is not dict or available.keys() != set(PROFILES)
            or any(type(flag) is not bool for flag in available.values())):
        raise ValueError("invalid replay inputs")
    answers = _answers(rows)
    scores = {}
    for profile, labels in answers.items():
        hits = sum(label == expected for label, (_, expected) in zip(labels, STATUS_V1))
        scores[profile] = 100 * hits // len(STATUS_V1)

    # placement.rs priority order, not highest accuracy. / 按优先级选择。
    compact = (available["compact"] and operation == "standard"
               and budget_kib >= 4096 and scores["compact"] >= 50)
    context = (available["context"] and budget_kib >= 8192
               and scores["context"] >= (66 if operation == "precise" else 50))
    selected = "compact" if compact else "context" if context else None
    return dict(
        mode="OFFLINE_FIXTURE", standard="status-v1", operation=operation,
        budget_kib=budget_kib, compact_available=available["compact"],
        context_available=available["context"], compact_answers=answers["compact"],
        context_answers=answers["context"], compact_score=scores["compact"],
        context_score=scores["context"], compact_eligible=compact,
        context_eligible=context, selected=selected,
        reason="ELIGIBLE" if selected else "NO_MATCH", dispatches=0, charge=0,
    )


def verify(decision, rows, operation, budget_kib, available):
    """Recheck against current inputs, including changes that preserve accuracy."""
    current = replay(rows, operation, budget_kib, available)
    if (type(decision) is not dict or decision.keys() != current.keys()
            or any(type(decision[k]) is not type(v) or decision[k] != v
                   for k, v in current.items())):
        raise ValueError("forged or stale replay decision")
    return current
