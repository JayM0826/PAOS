"""Compare fictional plans with the reviewed WP-033 snapshot. No side effects."""

import json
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


# These are the three fictional observations for the single published rating.
RUNS = ({"coding": 105, "reasoning": 80}, {"coding": 100, "reasoning": 84},
        {"coding": 102, "reasoning": 81})
RATED_INPUTS = {
    "configuration": "a-v1-fast", "model_revision": "a-v1", "quantization": "int8",
    "runtime": "rt-1", "hardware": "board-1", "settings_sha256": "a" * 64,
    "dataset_sha256": "b" * 64, "evaluator": "lab-1", "evidence": "E2",
}


def _rating_matches(report, observations, now):
    if (not valid("rating", report) or report["protocol"] != "min-of-three"
            or any(report[k] != value for k, value in RATED_INPUTS.items())
            or not report["issued_at"] <= now < report["expires_at"]
            or report["repeats"] != 3 or len(observations) != 3):
        return False
    dimensions = report["lower"].keys()
    if dimensions != {"coding", "reasoning"} or any(
            not valid("vector", row) or row.keys() != dimensions for row in observations):
        return False
    return report["lower"] == {k: min(row[k] for row in observations) for k in dimensions}


def _review():
    listing = EXCHANGE["listing"]
    if (FIXTURE["fixture_only"] is not True or FIXTURE["status"] != "proposed"
            or not valid("listing", listing)
            or (listing["listing"], listing["revision"], listing["publisher"], listing["audience"])
            != ("dev-tools", "r3", "dev", "team")
            or listing["operations"] != FIXTURE["operations"]
            or not all(map(_declaration, FIXTURE["operations"].values()))):
        raise ValueError("invalid fixture or listing")
    rating = EXCHANGE["rating"]
    fast = FIXTURE["profiles"]["a-v1-fast"]
    if (not _rating_matches(rating, RUNS, now=150)
            or any(rating[k] != fast[k] for k in ("evidence", "standard", "lower"))):
        raise ValueError("inconsistent fixture rating")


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


def _select(op, request, policy, profiles):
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

    eligible = (k for k, p in profiles.items()
                if _eligible(k, p, policy, op["standard"], target or op["minimum"]))
    winner = min(eligible, key=order, default=None)
    if winner is None:
        return {"result": "NO_MODEL" if mode == "optional" else "NO_MATCH"}
    return {"result": "SELECTED", "configuration": winner,
            "max_charge": profiles[winner]["max_charge"],
            "reason": "pinned" if policy["mode"] == "pinned" else policy["ranking"]}


def _decide(request, policy, policy_revision):
    _review()
    listing = EXCHANGE["listing"]
    if (not valid("request", request) or request["listing"] != listing["listing"]
            or request["revision"] != listing["revision"]
            or request["operation"] not in listing["operations"]):
        raise ValueError("unavailable fixture operation")
    op = listing["operations"][request["operation"]]
    decision = {k: request[k] for k in ("listing", "revision", "operation")}
    decision["policy_revision"] = policy_revision
    decision.update(_select(op, request, policy, FIXTURE["profiles"]))
    if not valid("decision", decision):
        raise ValueError("invalid fixture decision")
    return decision


def _request(operation):
    listing = EXCHANGE["listing"]
    return {"listing": listing["listing"], "revision": listing["revision"], "operation": operation}


def plan(operation, coding=None):
    """Select an operation and optional target. No caller-provided policy."""
    request = _request(operation)
    if coding is not None:
        request["target"] = {"coding": coding}
    return _decide(request, FIXTURE["policy"], "p1")


def replay(number):
    """Replay a one-based scenario. Never read its expected outcome."""
    if type(number) is not int or not 1 <= number <= len(FIXTURE["cases"]):
        raise ValueError("unavailable fixture case")
    case = FIXTURE["cases"][number - 1]
    request = _request(case["op"])
    if "target" in case:
        request["target"] = case["target"]
    overrides = case.get("policy", {})
    return _decide(request, FIXTURE["policy"] | overrides, f"p1-c{number}" if overrides else "p1")
