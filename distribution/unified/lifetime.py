"""Pure validity policy for the verified lab pair. / 已验证实验卷对的有效期策略。"""
from dataclasses import dataclass
from datetime import datetime
import re


# Keep the existing provision floor even for short runs. The collector's
# deadline starts after the control channels open. Reserve time on both sides.
# 短任务沿用既有配发下限。采集计时始于控制通道建立之后，另留启动和退出时间。
FLOOR_SECONDS = 8 * 3600
STARTUP_SECONDS = 120
COLLECT_MARGIN_SECONDS = 900
SHUTDOWN_SECONDS = 60
ENDURANCE_SECONDS = 8 * 3600
_MODES = ("once", "smoke", "reconnect", "endurance")
_ROLES = ("ca", "desktop", "edge")
_LAST_UTC = 253402300799  # 9999-12-31 23:59:59 UTC


class LifetimeError(ValueError):
    """Deny admission. / 拒绝准入。"""


@dataclass(frozen=True, slots=True)
class Budget:
    expires_at: int
    remaining_seconds: int
    required_seconds: int

    @property
    def surplus_seconds(self):
        return self.remaining_seconds - self.required_seconds


class RenewalRequired(LifetimeError):
    """Still valid, but insufficient for launch. / 当前有效，余量不足，禁止启动。"""
    def __init__(self, budget):
        super().__init__("insufficient credential lifetime")
        self.budget = budget


def utc_second(value):
    if type(value) is not int or not 0 < value <= _LAST_UTC:
        raise LifetimeError("invalid UTC second")
    return value


def certificate_dates(raw):
    """Parse only OpenSSL 3's UTC ISO output. / 仅接受 OpenSSL 3 的 ISO 格式 UTC 输出。"""
    stamp = rb"([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}Z)"
    pattern = rb"notBefore=" + stamp + rb"\nnotAfter=" + stamp + rb"\n"
    match = re.fullmatch(pattern, raw) if type(raw) is bytes else None
    if match:
        try:
            start, end = (int(datetime.fromisoformat(item.decode("ascii")).timestamp())
                          for item in match.groups())
        except ValueError:
            pass
        else:
            if utc_second(start) < utc_second(end):
                return start, end
    raise LifetimeError("invalid credential dates")


def required_seconds(mode, *, task_seconds=0):
    """Count extra persistent work once, outside the mode's scheduled span.
    额外持久任务耗时只计一次，独立于模式的计划时长。
    """
    if type(mode) is not str or mode not in _MODES:
        raise LifetimeError("unknown launch mode")
    if type(task_seconds) is not int or not 0 <= task_seconds <= _LAST_UTC:
        raise LifetimeError("invalid task duration")
    duration = ENDURANCE_SECONDS if mode == "endurance" else 0
    required = STARTUP_SECONDS + COLLECT_MARGIN_SECONDS + duration + task_seconds + SHUTDOWN_SECONDS
    if required > _LAST_UTC:
        raise LifetimeError("unrepresentable duration")
    return max(FLOOR_SECONDS, required)


def preflight(mode, validity, *, now, previous, task_seconds=0):
    """Require the common CA and both leaves to outlive the entire launch.
    共同 CA 和双方叶证书都必须覆盖完整启动周期，截止点不包含在有效期内。
    """
    required = required_seconds(mode, task_seconds=task_seconds)
    if utc_second(now) < utc_second(previous) or now + required >= _LAST_UTC:
        raise LifetimeError("clock rollback or invalid deadline")
    if (type(validity) is not dict or len(validity) != len(_ROLES)
            or any(type(role) is not str or role not in _ROLES for role in validity)):
        raise LifetimeError("invalid credential set")
    expires_at = _LAST_UTC
    for role in _ROLES:
        window = validity[role]
        if type(window) is not tuple or len(window) != 2:
            raise LifetimeError("invalid validity interval")
        start, end = window
        if not utc_second(start) <= now < utc_second(end):
            raise LifetimeError("credential not currently valid")
        expires_at = min(expires_at, end)

    # Report insufficient time only after all three are currently valid.
    # 只有三张证书全部当前有效，才能将失败归类为余量不足。
    budget = Budget(expires_at, expires_at - now, required)
    if budget.surplus_seconds <= 0:
        raise RenewalRequired(budget)
    return budget
