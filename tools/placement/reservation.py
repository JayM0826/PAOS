"""WP-033B offline micro-USD holds, one in-memory ledger per synthetic domain.

Identifiers are 1–64 ASCII tokens. Bindings and receipts authenticate nothing.
Unknown outcomes retain funds until settlement. Terminal records and receipt
ownership last for this ledger's lifetime. No dispatch, billing or persistence.
仅供离线模拟。结果未知时保留预留，结算后仅退回未用额度。
"""

from dataclasses import dataclass, field
import re
from threading import Lock


def _identifier(value: str) -> None:
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}", value):
        raise ValueError("invalid synthetic identifier")


def _money(value: int) -> None:
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("expected nonnegative signed 64-bit integer micro-USD")


@dataclass
class _Entry:
    binding: str
    ceiling: int
    uncertain: bool = False
    settlement: tuple[str, int] | None = None
    link: object | None = field(default=None, compare=False, repr=False)


def _validate_hold(invocation: str, binding: str, ceiling: int) -> None:
    _identifier(invocation)
    _money(ceiling)
    if not ceiling or type(binding) is not str or not re.fullmatch("[0-9a-f]{64}", binding):
        raise ValueError("invalid ceiling or binding")


class Ledger:
    def __init__(self, cap: int):
        _money(cap)
        self._available = cap
        self._held = 0
        self._entries: dict[str, _Entry] = {}
        self._receipts: set[str] = set()
        self._lock = Lock()

    @property
    def available(self) -> int:
        with self._lock:
            return self._available

    @property
    def held(self) -> int:
        with self._lock:
            return self._held

    def hold(self, invocation: str, binding: str, ceiling: int) -> str:
        self._hold(invocation, binding, ceiling, None)
        return "HELD"

    def hold_linked(self, invocation: str, binding: str, ceiling: int, link: object) -> object:
        """Return the first active link. / 返回首次预留的关联对象。"""
        if link is None:
            raise ValueError("missing link")
        return self._hold(invocation, binding, ceiling, link)

    def _hold(self, invocation: str, binding: str, ceiling: int, link: object | None) -> object:
        _validate_hold(invocation, binding, ceiling)
        with self._lock:
            entry = self._entries.get(invocation)
            if entry is not None:
                if entry != _Entry(binding, ceiling):
                    raise PermissionError("conflicting or inactive hold")
                if link is not None and entry.link is None:
                    raise PermissionError("unlinked hold")
            else:
                if ceiling > self._available:
                    raise PermissionError("insufficient budget")
                entry = _Entry(binding, ceiling, link=link)
                self._entries[invocation] = entry
                self._available -= ceiling
                self._held += ceiling
            return entry.link

    def status(self, invocation: str, binding: str, ceiling: int,
               link: object) -> tuple[str, int | None]:
        """Read synthetic state without receipts. / 仅读取模拟状态，不返回回执。"""
        _validate_hold(invocation, binding, ceiling)
        with self._lock:
            entry = self._lookup(invocation)
            if (link is None or entry.link is not link
                    or entry.binding != binding or entry.ceiling != ceiling):
                raise PermissionError("invalid hold reference")
            if entry.settlement is not None:
                return "SETTLED", entry.settlement[1]
            return ("UNKNOWN" if entry.uncertain else "HELD"), None

    def _lookup(self, invocation: str) -> _Entry:
        entry = self._entries.get(invocation)
        if entry is None:
            raise PermissionError("missing hold")
        return entry

    def unknown(self, invocation: str) -> None:
        """Repeated uncertainty is harmless. Block all further hold attempts for this key."""
        _identifier(invocation)
        with self._lock:
            entry = self._lookup(invocation)
            if entry.settlement is not None:
                raise PermissionError("already settled")
            entry.uncertain = True

    def settle(self, invocation: str, receipt: str, amount: int) -> None:
        """Accept an exact replay, including after reconciliation, without mutation."""
        _identifier(invocation)
        _identifier(receipt)
        _money(amount)
        with self._lock:
            entry = self._lookup(invocation)
            if entry.settlement == (receipt, amount):
                return
            if entry.settlement is not None or receipt in self._receipts or amount > entry.ceiling:
                raise PermissionError("conflicting or excessive settlement")
            self._receipts.add(receipt)
            entry.settlement = (receipt, amount)
            self._held -= entry.ceiling
            self._available += entry.ceiling - amount
