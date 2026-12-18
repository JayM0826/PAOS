"""Single-threaded offline history / 单线程离线历史，仅供复核。"""

from weakref import WeakKeyDictionary, ref

from tools.placement.reservation import Ledger
from tools.service_directory.preflight import checked_record
from tools.service_directory.settlement_view import project


class _Handle:
    __slots__ = ("__weakref__",)


# The ledger keeps the handle alive. History must not keep the ledger alive.
_history = WeakKeyDictionary()


def _original(ledger, invocation, handle, viewer):
    entry = _history.get(handle) if type(handle) is _Handle else None
    if (not entry or type(ledger) is not Ledger or entry[0]() is not ledger
            or type(invocation) is not str or entry[1] != invocation
            or entry[4].client is not viewer):
        raise PermissionError("history unavailable")
    return entry[2:]


def reserve_tracked(ledger, review, client, approval, *, now, invocation, consent):
    if type(ledger) is not Ledger:
        raise PermissionError("expected fixture ledger")
    binding, ceiling, record = checked_record(
        review, client, approval, now=now, invocation=invocation, consent=consent,
    )
    candidate = _Handle()
    handle = ledger.hold_linked(invocation, binding, ceiling, candidate)
    if handle is candidate:
        _history[handle] = ref(ledger), invocation, binding, ceiling, record
    elif _original(ledger, invocation, handle, client)[:2] != (binding, ceiling):
        raise PermissionError("history unavailable")
    return handle


def visible_settlement(ledger, invocation, handle, viewer):
    binding, ceiling, record = _original(ledger, invocation, handle, viewer)
    try:
        state, amount = ledger.status(invocation, binding, ceiling, handle)
        return project(record, viewer, state, amount)
    except (ValueError, PermissionError):
        raise PermissionError("history unavailable") from None
