"""Select one eligible status-v1 candidate without I/O. / 无副作用地选择合格候选。"""

from dataclasses import dataclass
import re
from types import MappingProxyType

from . import hardware, ratings


_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_DIMENSIONS = ("en", "zh", "overall")


def _identifier(value):
    return type(value) is str and _ID.fullmatch(value) is not None


def _amount(value):
    return type(value) is int and 0 <= value < 2**63


@dataclass(frozen=True, slots=True, repr=False)
class Candidate:
    config: str
    revision: str
    location: str
    report: ratings.Report
    expected: int
    ceiling: int
    available: bool = True

    def __post_init__(self):
        if (not _identifier(self.config) or not _identifier(self.revision)
                or type(self.location) is not str or self.location not in ("cloud", "local")
                or type(self.report) is not ratings.Report or type(self.available) is not bool
                or not _amount(self.expected) or not _amount(self.ceiling)
                or self.expected > self.ceiling):
            raise ValueError("invalid inference candidate")


@dataclass(frozen=True, slots=True, repr=False)
class Policy:
    execute: bool
    spend: bool
    transfers: tuple[str, ...]
    local_opt_in: bool
    minimum: dict[str, int]
    cap: int
    revision: str
    ranking: str = "economy"
    evaluate: bool = False

    def __post_init__(self):
        if type(self.minimum) is not dict:
            raise ValueError("expected minimum score map")
        # Freeze a private copy. Editing the caller's mapping cannot lower a threshold.
        # 冻结私有副本，调用方修改原字典不能降低门槛。
        object.__setattr__(self, "minimum", MappingProxyType(self.minimum.copy()))
        self._validate()

    def _validate(self):
        flags = (self.execute, self.spend, self.local_opt_in, self.evaluate)
        if (any(type(flag) is not bool for flag in flags)
                or type(self.transfers) is not tuple
                or not all(_identifier(dest) for dest in self.transfers)
                or len(set(self.transfers)) != len(self.transfers)
                or type(self.minimum) is not MappingProxyType
                or not _amount(self.cap) or not _identifier(self.revision)
                or type(self.ranking) is not str or self.ranking not in ("economy", "online-first")):
            raise ValueError("invalid inference policy")
        if not self.minimum or any(
            type(key) is not str or key not in _DIMENSIONS
            or type(value) is not int or not 0 <= value <= 100
            for key, value in self.minimum.items()
        ):
            raise ValueError("invalid minimum scores")


def select(candidates: tuple[Candidate, ...], policy: Policy, remaining: int,
           hw: hardware.Hardware | None, now: int) -> Candidate | None:
    """Use a trusted snapshot only. Recheck before reservation and dispatch.
    仅使用受信快照，预留和派发前仍须复核。
    """
    if (type(policy) is not Policy or type(candidates) is not tuple
            or any(type(c) is not Candidate for c in candidates)
            or not _amount(remaining) or not _amount(now)
            or (hw is not None and type(hw) is not hardware.Hardware)):
        raise ValueError("invalid selection snapshot")
    try:
        policy._validate()
        if hw is not None:
            hw.__post_init__()
        for candidate in candidates:
            candidate.__post_init__()
    except AttributeError:
        raise ValueError("incomplete selection snapshot") from None
    if len({c.config for c in candidates}) != len(candidates):
        raise ValueError("ambiguous configuration")
    if not policy.execute:
        return None

    permitted = set(policy.transfers)
    limit = min(policy.cap, remaining)
    eligible = []
    for c in candidates:
        if not c.available or c.ceiling > limit or (c.ceiling > 0 and not policy.spend):
            continue
        if c.location == "cloud":
            if c.config not in permitted:
                continue
        elif not policy.local_opt_in or hw is None or not hardware.admits(hw):
            continue
        try:
            scores = ratings.verify(c.report, c.config, c.revision, now)
        except ValueError:
            continue  # Stale or inconsistent evidence excludes only this candidate.
        if all(scores[dim] >= score for dim, score in policy.minimum.items()):
            eligible.append(c)

    def order(c):
        local_last = policy.ranking == "online-first" and c.location == "local"
        return local_last, c.expected, c.ceiling, c.config

    return min(eligible, key=order, default=None)
