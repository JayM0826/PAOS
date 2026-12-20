"""Recompute bilingual status-v1 accuracy. / 复算双语 status-v1 准确率。

The evaluator supplies ordered labels under a trusted registry binding.
This is a consistency check, never a credential or WP-033 certification.
受信评测器按配置登记顺序提供标签。此处只校验一致性，不授予权限或 WP-033 认证。
"""

from dataclasses import dataclass
import hashlib
import json
import re

STANDARD = "status-v1"
TTL = 3600
# Kept in lockstep with the Rust evaluator by test_ratings.py.
# 六个公开留出样例的顺序由测试与 Rust 评测器交叉核对。
CASES: tuple[tuple[str, str], ...] = (
    ("show memory usage", "system"),
    ("list registered services", "service"),
    ("show running tasks", "task"),
    ("显示内存用量", "system"),
    ("查看服务列表", "service"),
    ("查看任务进度", "task"),
)
_LABELS = ("system", "service", "task", "unknown")
_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")


@dataclass(frozen=True, slots=True, repr=False)
class Report:
    config: str
    revision: str
    measured_at: int
    answers: tuple[str, ...]
    en: int
    zh: int
    overall: int
    standard: str
    digest: str


def _timestamp(value: int) -> None:
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("invalid rating time")


def measure(config: str, revision: str, answers: tuple[str, ...], now: int) -> Report:
    """Score all six observations. / 六次观察均计入分母。"""
    _timestamp(now)
    if any(type(value) is not str or not _ID.fullmatch(value) for value in (config, revision)):
        raise ValueError("invalid rating identity")
    if (type(answers) is not tuple or len(answers) != len(CASES)
            or any(type(label) is not str or label not in _LABELS for label in answers)):
        raise ValueError("invalid rating observations")

    hits = tuple(answer == expected for answer, (_, expected) in zip(answers, CASES))
    en = 100 * sum(hits[:3]) // 3
    zh = 100 * sum(hits[3:]) // 3
    overall = 100 * sum(hits) // len(CASES)
    # A public checksum catches mixed observations even at equal scores.
    # 公开校验和可检出同分记录的误混，不认证来源。
    data = json.dumps((STANDARD, CASES, config, revision, now, answers), separators=(",", ":"))
    digest = hashlib.sha256(data.encode("ascii")).hexdigest()
    return Report(config, revision, now, answers, en, zh, overall, STANDARD, digest)


def verify(report: Report, config: str, revision: str, now: int) -> dict[str, int]:
    """Recompute in the current registry context. / 用当前登记配置复算。"""
    _timestamp(now)
    if type(report) is not Report:
        raise ValueError("invalid rating report")
    try:
        current = measure(config, revision, report.answers, report.measured_at)
        if not 0 <= now - current.measured_at < TTL:
            raise ValueError("rating outside validity window")
        # Exact types before equality. Python considers False == 0.
        # 先逐项核对类型，避免把布尔值当作整数分数。
        if (any(type(v) is not str for v in (report.config, report.revision,
                                             report.standard, report.digest))
                or any(type(v) is not int for v in (report.en, report.zh, report.overall))
                or report != current):
            raise ValueError("inconsistent rating report")
    except AttributeError:
        raise ValueError("incomplete rating report") from None
    return {"en": current.en, "zh": current.zh, "overall": current.overall}
