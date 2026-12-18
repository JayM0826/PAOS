"""WP-033B synchronous fixture only / 仅离线模拟同意，不授予调用权限。

The harness supplies (use, spend) independently of the directory. Handles
live only in this process. The ledger owns retries and terminal outcomes.
"""

import re
from weakref import WeakKeyDictionary

from tools.service_directory import Client, Directory
from tools.service_directory.capture import _PIN, _checked_snapshot, _digest
from tools.service_directory.selection import PlacementReview


class _Approval:
    __slots__ = ("__weakref__",)


_issued = WeakKeyDictionary()


def _current(review, client, now, invocation, consent):
    if type(review) is not PlacementReview or type(review.directory) is not Directory:
        raise ValueError("expected fixture review")
    if client is not Client.BUILTIN and client is not Client.THIRD_PARTY:
        raise PermissionError("unknown client")
    if type(invocation) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", invocation):
        raise ValueError("invalid fixture invocation")
    if (type(consent) is not tuple or len(consent) != 2
            or consent[0] is not True or consent[1] is not True):
        raise PermissionError("use and spend consent required")

    # Pin the actual registry read, listing mapping, policy and all profiles.
    # Time gates eligibility but must not change an otherwise identical retry.
    with _checked_snapshot() as request:
        decision = review.select(client, now=now)
    if decision["result"] != "SELECTED":
        raise PermissionError("no current placement")
    binding = _digest([_PIN, request, client.name, invocation, decision,
                       sorted(review._unavailable), sorted(review._no_transfer)])
    return binding, decision["max_charge"]


def approve(review, client, *, now, invocation, consent):
    plan = _current(review, client, now, invocation, consent)
    handle = _Approval()
    _issued[handle] = review, review.directory, plan
    return handle


def reserve(ledger, review, client, approval, *, now, invocation, consent):
    issued = _issued.get(approval) if type(approval) is _Approval else None
    if not issued or issued[0] is not review or issued[1] is not review.directory:
        raise PermissionError("unknown approval")
    plan = issued[2]
    if _current(review, client, now, invocation, consent) != plan:
        raise PermissionError("approval no longer matches")
    return ledger.hold(invocation, *plan)
