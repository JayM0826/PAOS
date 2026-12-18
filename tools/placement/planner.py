"""Compare fictional plans with the reviewed WP-033 snapshot. No side effects."""

import hashlib
import json
from enum import Enum
from pathlib import Path

from jsonschema import Draft202012Validator, validators
from referencing import Registry

PROPOSALS = Path(__file__).resolve().parents[2] / "spec" / "proposals"
LOCATIONS = {"local-v1": "local", "a-v1-high": "personal_domain", "a-v1-fast": "cloud"}
TIERS = ("E1", "E2", "E3")
MAX_PRICE = 2**53 - 1


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key in example")
        result[key] = value
    return result


def _read(name):
    return json.loads((PROPOSALS / name).read_text(encoding="utf-8"), object_pairs_hook=_unique)


# Require actual integers even for JSON numbers like 100.0. Only local references resolve.
Strict = validators.extend(Draft202012Validator, type_checker=(
    Draft202012Validator.TYPE_CHECKER.redefine("integer", lambda _, value: type(value) is int)
))
SCHEMA = _read("wp-033-intelligence.schema.json")
VALIDATOR = Strict(SCHEMA, registry=Registry())
FIXTURE = _read("wp-033-intelligence.json")
EXCHANGE = _read("wp-033-exchange.json")


def valid(kind, body):
    return VALIDATOR.evolve(schema=SCHEMA["$defs"][kind]).is_valid(body)


def _declaration(operation):
    if not valid("operation", operation):
        return False
    if operation["dependency"] != "dynamic":
        return True
    lo, hi = operation["minimum"], operation["maximum"]
    return lo.keys() == hi.keys() and all(value <= hi[key] for key, value in lo.items())


# Review pins cover the entire fictional record, including the ordered observations
# and endpoint. They detect drift within this exercise and authenticate no one.
RECORD_SHA256 = {
    "local-v1": "3c89a4ae2df94ecc0dd3c8f146f3dd6dcd9a690831267fca4e5d5af3934ce60d",
    "a-v1-high": "067d46431bca4c53c8dad3c794a7a0f1722718339b5dd4fff6ed9df3aa5a6424",
    "a-v1-fast": "95bdf15ac01c75a05479fc8c0116f96672be988ed0315f8f5fce9e8ea5b44eff",
}


# A different fictional evaluation, with its own observations and clock.
# Never change the time on the standalone exchange to make it eligible.
DIRECTORY_SHA256 = {
    "local-v1": "aeb5a169e447af66752e0770b485f801accc75cac89c4d5da1c7fbff1f15f208",
    "a-v1-high": "bb5761e5db9e1253ac8ae3841018aa8841641336984e57a9b14053bb382afaa8",
    "a-v1-fast": "135aa4c151ff7441e94934639f978366fb4d50992ae6b7fcb216e4f96da61ce4",
}


class RegistryFixture(Enum):
    STANDALONE = "evidence.json"
    DIRECTORY = "directory-evidence.json"


def _pins(registry):
    if registry is RegistryFixture.STANDALONE:
        return RECORD_SHA256
    if registry is RegistryFixture.DIRECTORY:
        return DIRECTORY_SHA256
    raise ValueError("unknown evidence fixture")


def load_evidence(*, registry=RegistryFixture.STANDALONE):
    """Read a fresh copy of one of the two fixed offline inputs."""
    pins = _pins(registry)
    path = Path(__file__).with_name(registry.value)
    try:
        records = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    except OSError as exc:
        raise ValueError("unavailable evidence registry") from exc
    if not isinstance(records, dict) or records.keys() - pins.keys():
        raise ValueError("unexpected evidence registry")
    return records


def recompute(name, record, *, now=150, registry=RegistryFixture.STANDALONE):
    """Reproduce the reviewed min-of-three result or reject the individual record."""
    pins = _pins(registry)
    if (type(name) is not str or name not in pins or not isinstance(record, dict)
            or record.keys() != {"rating", "runs", "endpoint"} or type(record["endpoint"]) is not str):
        raise ValueError("invalid evidence record")
    report, runs = record["rating"], record["runs"]
    if (not valid("rating", report) or report["configuration"] != name
            or report["protocol"] != "min-of-three" or report["repeats"] != 3):
        raise ValueError("incompatible rating")
    if type(now) is not int or not report["issued_at"] <= now < report["expires_at"]:
        raise ValueError("outside rating interval")
    dimensions = ("coding", "reasoning")
    if (not isinstance(runs, list) or len(runs) != 3
            or any(not valid("vector", row) or row.keys() != set(dimensions) for row in runs)):
        raise ValueError("incomplete observation")
    lower = {key: min(row[key] for row in runs) for key in dimensions}
    if report["lower"] != lower:
        raise ValueError("lower bounds disagree")
    payload = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if hashlib.sha256(payload).hexdigest() != pins[name]:
        raise ValueError("changed evidence or endpoint")
    if (registry is RegistryFixture.STANDALONE and name == "a-v1-fast"
            and (not valid("rating", EXCHANGE.get("rating")) or report != EXCHANGE["rating"])):
        raise ValueError("exchange rating differs")
    return lower


def _rated_profiles(profiles, now, registry):
    records = load_evidence(registry=registry)
    for name, profile in profiles.items():
        if not isinstance(profile, dict) or profile.keys() != {
                "location", "standard", "evidence", "current", "lower", "expected_total", "max_charge"}:
            continue
        record = records.get(name)
        try:
            lower = recompute(name, record, now=now, registry=registry)
        except ValueError:
            continue
        report = record["rating"]
        if (valid("vector", profile["lower"]) and lower == profile["lower"]
                and all(report[k] == profile[k] for k in ("standard", "evidence"))):
            yield name, profile | {"lower": lower}


def valid_listing(listing):
    """Validate an entire revision before checking its separate publication approval."""
    return valid("listing", listing) and all(map(_declaration, listing["operations"].values()))


def _review():
    listing = EXCHANGE["listing"]
    if (FIXTURE["fixture_only"] is not True or FIXTURE["status"] != "proposed"
            or not valid_listing(listing)
            or (listing["listing"], listing["revision"], listing["publisher"], listing["audience"])
            != ("dev-tools", "r3", "dev", "team")
            or listing["operations"] != FIXTURE["operations"]):
        raise ValueError("invalid fixture or listing")


def _policy_valid(policy):
    if policy.keys() - {"authorized", "egress", "allowed_locations", "cap", "evidence_floor",
                        "ranking", "mode", "pin"}:
        return False
    for name, known in (("authorized", LOCATIONS), ("egress", LOCATIONS),
                        ("allowed_locations", LOCATIONS.values())):
        entries = policy.get(name, [])
        if not isinstance(entries, list) or any(type(x) is not str or x not in known for x in entries):
            return False
    cap = policy.get("cap")
    pin = policy.get("pin")
    return (type(cap) is int and 0 <= cap <= MAX_PRICE
            and policy.get("ranking") in ("economy", "local_first")
            and policy.get("evidence_floor") in TIERS
            and ((policy.get("mode") == "auto" and "pin" not in policy)
                 or (policy.get("mode") == "pinned" and type(pin) is str and pin in LOCATIONS)))


def _eligible(name, profile, policy, standard, thresholds):
    location = profile.get("location")
    if (name not in LOCATIONS or location != LOCATIONS[name]
            or location not in policy.get("allowed_locations", [])
            or name not in policy.get("authorized", [])
            or (location != "local" and name not in policy.get("egress", []))
            or (policy["mode"] == "pinned" and policy["pin"] != name)):
        return False
    tier, lower = profile.get("evidence"), profile.get("lower")
    total, ceiling = profile.get("expected_total"), profile.get("max_charge")
    return (profile.get("current") is True and profile.get("standard") == standard
            and tier in TIERS and TIERS.index(tier) >= TIERS.index(policy["evidence_floor"])
            and valid("vector", lower) and all(lower.get(k, -1) >= v for k, v in thresholds.items())
            and type(total) is int and type(ceiling) is int and 0 <= total <= ceiling <= policy["cap"])


def _select(op, request, policy, profiles, *, now=150, registry=RegistryFixture.STANDALONE):
    mode = op["dependency"]
    target = request.get("target")
    if mode == "dynamic":
        if (not isinstance(target, dict) or target.keys() != op["minimum"].keys()
                or any(type(v) is not int or not op["minimum"][k] <= v <= op["maximum"][k]
                       for k, v in target.items())):
            return {"result": "INVALID_TARGET"}
    elif "target" in request:
        return {"result": "INVALID_TARGET"}
    if mode == "none":
        return {"result": "NO_MODEL"}
    if mode == "embedded":
        return {"result": "SEPARATE_SERVICE_REVIEW"}
    if not _policy_valid(policy):
        return {"result": "NO_MATCH"}

    def order(name):
        item = profiles[name]
        remote = policy["ranking"] == "local_first" and item["location"] != "local"
        return remote, item["expected_total"], item["max_charge"], name

    eligible = (k for k, p in _rated_profiles(profiles, now, registry)
                if _eligible(k, p, policy, op["standard"], target or op["minimum"]))
    winner = min(eligible, key=order, default=None)
    if winner is None:
        return {"result": "NO_MODEL" if mode == "optional" else "NO_MATCH"}
    return {"result": "SELECTED", "configuration": winner,
            "max_charge": profiles[winner]["max_charge"],
            "reason": "pinned" if policy["mode"] == "pinned" else policy["ranking"]}


def _decide(request, policy, policy_revision, *, now=150, unavailable=(),
            registry=RegistryFixture.STANDALONE):
    _review()
    listing = EXCHANGE["listing"]
    if (not valid("request", request) or request["listing"] != listing["listing"]
            or request["revision"] != listing["revision"]
            or request["operation"] not in listing["operations"]):
        raise ValueError("unavailable fixture operation")
    op = listing["operations"][request["operation"]]
    decision = {k: request[k] for k in ("listing", "revision", "operation")}
    decision["policy_revision"] = policy_revision
    available = {k: v for k, v in FIXTURE["profiles"].items() if k not in unavailable}
    decision.update(_select(op, request, policy, available, now=now, registry=registry))
    if not valid("decision", decision):
        raise ValueError("invalid fixture decision")
    return decision


def _request(operation):
    listing = EXCHANGE["listing"]
    return {"listing": listing["listing"], "revision": listing["revision"], "operation": operation}


def evaluate_request(request, *, now):
    """The fixture clock is supplied by the test harness, never by a request."""
    if type(now) is not int or now < 0:
        raise ValueError("invalid fixture clock")
    return _decide(request, FIXTURE["policy"], "p1", now=now)


def plan(operation, coding=None):
    """Select an operation and optional target. No caller-provided policy."""
    request = _request(operation)
    if coding is not None:
        request["target"] = {"coding": coding}
    return evaluate_request(request, now=150)


def _restricted(request, policy, revision, now, revoked, denied_egress, offline, registry):
    if type(now) is not int or now < 0:
        raise ValueError("invalid fixture clock")
    for group in (revoked, denied_egress, offline):
        if (not isinstance(group, (tuple, list))
                or any(type(name) is not str or name not in LOCATIONS for name in group)):
            raise ValueError("unknown fixture restriction")
    if denied_egress:
        if not _policy_valid(policy):
            raise ValueError("invalid fixture policy")
        allowed = [k for k in policy.get("egress", []) if k not in denied_egress]
        policy = policy | {"egress": allowed}
        # Keep the test policy label deterministic without returning the permission list.
        fingerprint = hashlib.sha256(json.dumps(sorted(allowed)).encode()).hexdigest()
        revision += "-e" + fingerprint[:12]
    return _decide(request, policy, revision, now=now, unavailable=set(revoked) | set(offline),
                   registry=registry)


def evaluate_directory_request(request, *, now, revoked=(), denied_egress=(), offline=()):
    """Only the mapped patch operation has a shared-clock exercise."""
    if request != EXCHANGE["request"] or request != _request("patch"):
        raise ValueError("unreviewed directory fixture")
    return _restricted(request, FIXTURE["policy"], "p1-dir", now, revoked, denied_egress,
                       offline, RegistryFixture.DIRECTORY)


def replay(number, *, now=150, revoked=(), denied_egress=(), offline=()):
    """Replay one scenario. Test restrictions can only remove eligibility."""
    if type(number) is not int or not 1 <= number <= len(FIXTURE["cases"]):
        raise ValueError("unavailable fixture case")
    case = FIXTURE["cases"][number - 1]
    request = _request(case["op"])
    if "target" in case:
        request["target"] = case["target"]
    overrides = case.get("policy", {})
    revision = f"p1-c{number}" if overrides else "p1"
    return _restricted(request, FIXTURE["policy"] | overrides, revision, now, revoked,
                       denied_egress, offline, RegistryFixture.STANDALONE)
