"""Offline patch history / 离线复核. MATCH means reproducible, never authenticated."""

from contextlib import contextmanager
from dataclasses import dataclass, fields
from hashlib import sha256
from threading import RLock, get_ident

from tools.placement import planner
from tools.service_directory import Client, EXPIRES_AT, ROW, START, snapshot
from tools.service_directory.selection import PlacementReview

# directory patch v1, including every candidate even if expired or excluded
_PIN = "7706c1dc178f0ccc4bb3df0b5bdb869c8f28e04de01218b76452fd7685314491"


@dataclass(frozen=True, slots=True)
class Record:
    client: Client
    now: int
    unavailable: tuple[str, ...]
    denied_egress: tuple[str, ...]
    fixture: str
    policy_revision: str
    result: str
    configuration: str | None
    max_charge: int | None
    reason: str | None
    checksum: str


def _digest(data):
    return sha256(snapshot(data).encode()).hexdigest()


def _check_fixture(request, evidence):
    if _digest([
        ROW, START, EXPIRES_AT, planner.EXCHANGE["listing"], request,
        planner.FIXTURE["policy"], planner.FIXTURE["profiles"], planner.LOCATIONS,
        planner.TIERS, planner.DIRECTORY_SHA256, evidence,
    ]) != _PIN:
        raise ValueError("unreviewed patch inputs")


# The fixed planner has no evidence parameter. Guard its actual read only
# during this synchronous simulation, leaving unrelated readers untouched.
_read_lock = RLock()


@contextmanager
def _checked_snapshot():
    with _read_lock:
        owner = get_ident()
        original = planner.load_evidence
        request = planner.EXCHANGE["request"].copy()
        checked = False

        def load(*, registry=planner.RegistryFixture.STANDALONE):
            nonlocal checked
            evidence = original(registry=registry)
            if get_ident() == owner and registry is planner.RegistryFixture.DIRECTORY:
                if checked:
                    raise ValueError("repeated registry read")
                _check_fixture(request, evidence)
                checked = True
            return evidence

        planner.load_evidence = load
        try:
            yield request
            if not checked:
                raise ValueError("missing registry read")
        finally:
            planner.load_evidence = original


def _record(client, now, unavailable, denied, decision):
    # Detect accidental changes even when another time or restriction gives
    # the same winner. Anyone can recompute this checksum. It grants no rights.
    checksum = _digest([client.name, now, unavailable, denied, _PIN, decision])
    return Record(client, now, unavailable, denied, _PIN, decision["policy_revision"],
                  decision["result"], decision.get("configuration"),
                  decision.get("max_charge"), decision.get("reason"), checksum)


def capture(review: PlacementReview, client, *, now):
    """Only a successful current lookup can create a historical decision."""
    with _checked_snapshot():
        decision = review.select(client, now=now)
    return _record(client, now, tuple(sorted(review._unavailable)),
                   tuple(sorted(review._no_transfer)), decision)


def _matches(record):
    if (type(record) is not Record
            or (record.client is not Client.BUILTIN and record.client is not Client.THIRD_PARTY)
            or type(record.now) is not int or not START <= record.now < EXPIRES_AT
            or type(record.fixture) is not str or record.fixture != _PIN):
        return False
    for group in (record.unavailable, record.denied_egress):
        if (type(group) is not tuple or len(group) > len(planner.LOCATIONS)
                or any(type(k) is not str or k not in planner.LOCATIONS for k in group)
                or group != tuple(sorted(set(group)))):
            return False
    with _checked_snapshot() as request:
        decision = planner.evaluate_directory_request(
            request, now=record.now, revoked=record.unavailable,
            denied_egress=record.denied_egress,
        )
    expected = _record(record.client, record.now, record.unavailable,
                       record.denied_egress, decision)
    # Dataclass equality alone accepts numeric aliases such as True and 1.
    return all(type(getattr(record, f.name)) is type(getattr(expected, f.name))
               for f in fields(Record)) and record == expected


def replay(record):
    """Recompute without a current lookup, grant, clock update or invocation."""
    try:
        if _matches(record):
            return "MATCH"
    except (AttributeError, LookupError, TypeError, ValueError, RecursionError, OSError):
        pass
    return "UNVERIFIABLE"
