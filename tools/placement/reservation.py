"""WP-033B offline micro-USD holds, one in-memory ledger per synthetic domain.

Identifiers are 1–64 ASCII tokens. Bindings and receipts authenticate nothing.
Unknown outcomes retain funds until settlement. Terminal records and receipt
ownership last for this ledger's lifetime. No dispatch, billing or persistence.
仅供离线模拟。结果未知时保留预留，结算后仅退回未用额度。
"""

from dataclasses import dataclass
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
        _identifier(invocation)
        _money(ceiling)
        if not ceiling or type(binding) is not str or not re.fullmatch("[0-9a-f]{64}", binding):
            raise ValueError("invalid ceiling or binding")
        with self._lock:
            entry = self._entries.get(invocation)
            if entry is not None:
                if entry != _Entry(binding, ceiling):
                    raise PermissionError("conflicting or inactive hold")
            else:
                if ceiling > self._available:
                    raise PermissionError("insufficient budget")
                self._entries[invocation] = _Entry(binding, ceiling)
                self._available -= ceiling
                self._held += ceiling
            return "HELD"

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
