"""Offline examples only. No evaluation, grant validation, dispatch or billing."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator

SPEC = Path(__file__).resolve().parents[1] / "spec"


def read(name):
    return json.loads((SPEC / name).read_text(encoding="utf-8"))


def valid_operation(op):
    if not operation.is_valid(op):
        return False
    if op["dependency"] != "dynamic":
        return True
    lo, hi = op["minimum"], op["maximum"]
    return lo.keys() == hi.keys() and all(lo[k] <= hi[k] for k in lo)


def valid_report(report, now, runs):
    """Only the fictional min-of-three rule. No evidence authentication."""
    if not validator.evolve(schema=schema["$defs"]["rating"]).is_valid(report):
        return False
    if not report["issued_at"] <= now < report["expires_at"]:
        return False
    if report["protocol"] != "min-of-three" or report["repeats"] != len(runs) or len(runs) != 3:
        return False
    vector = validator.evolve(schema=schema["$defs"]["vector"])
    return (all(vector.is_valid(run) and run.keys() == report["lower"].keys() for run in runs)
            and all(min(run[k] for run in runs) == v for k, v in report["lower"].items()))


def matches_revision(body, approved):
    return (body["listing"] == approved["listing"] and body["revision"] == approved["revision"]
            and body["operation"] in approved["operations"])


def choose(case, profiles):
    """Single-step fixture oracle with fictional trusted inputs."""
    op = fixture["operations"][case["op"]]
    mode = op["dependency"]
    target = case.get("target")
    if mode == "dynamic":
        lo, hi = op["minimum"], op["maximum"]
        if (not isinstance(target, dict) or target.keys() != lo.keys()
                or not all(type(v) is int and lo[k] <= v <= hi[k] for k, v in target.items())):
            return "INVALID_TARGET"
    elif "target" in case:
        return "INVALID_TARGET"
    if mode == "none":
        return "NO_MODEL"
    if mode == "embedded":
        return "SEPARATE_SERVICE_REVIEW"

    policy = fixture["policy"] | case.get("policy", {})
    allowed = policy.get("allowed_locations", [])
    ranking = policy.get("ranking")
    if (ranking not in placement["ranking"] or not isinstance(allowed, list)
            or not set(allowed) <= set(placement["locations"])
            or policy.get("mode") not in ("auto", "pinned")):
        return "NO_MATCH"
    candidates = []
    for key, p in profiles.items():
        if key not in policy["authorized"] or not p["current"]:
            continue
        if policy["mode"] == "pinned" and key != policy["pin"]:
            continue
        location = p.get("location")
        if location not in allowed:
            continue
        if location != "local" and key not in policy.get("egress", []):
            continue
        if p["standard"] != op["standard"] or p["evidence"] < policy["evidence_floor"]:
            continue
        if not 0 <= p["expected_total"] <= p["max_charge"] <= policy["cap"]:
            continue
        if all(p["lower"].get(k, -1) >= v for k, v in (target or op["minimum"]).items()):
            penalty = int(ranking == "local_first" and location != "local")
            candidates.append((penalty, p["expected_total"], p["max_charge"], key))
    if candidates:
        return min(candidates)[-1]
    return "NO_MODEL" if mode == "optional" else "NO_MATCH"


strategy = read("contract.json")["intelligence_strategy"]
assert strategy["status"] == "proposed" and strategy["adr"] == "ADR-029"
assert strategy["dispatch_enabled"] is strategy["declaration_grants_authority"] is False
placement = strategy["placement"]
assert placement["locations"] == ["local", "personal_domain", "cloud"]
assert placement["ranking"] == ["economy", "local_first"]
assert placement["allowed_locations_source"] == "trusted_policy"
assert placement["default_remote_access"] is False
assert placement["require_destination_grant_for_nonlocal"] is True
schema = read(strategy["schema"])
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
operation = validator.evolve(schema=schema["$defs"]["operation"])
fixture = read(strategy["fixtures"])
assert fixture["fixture_only"] is True and fixture["status"] == "proposed"
assert len(fixture["invalid_operations"]) >= 10 and len(fixture["cases"]) >= 25
assert all(map(valid_operation, fixture["operations"].values()))
assert not any(map(valid_operation, fixture["invalid_operations"]))
dynamic = fixture["operations"]["plan"]
assert not valid_operation(dynamic | {"maximum": {"reasoning": 115}})
assert not valid_operation(dynamic | {"maximum": {"coding": 89}})
exchange = read("proposals/wp-033-exchange.json")
for kind, body in exchange.items():
    validator.validate(body)
    validator.evolve(schema=schema["$defs"][kind]).validate(body)
    assert not validator.is_valid(body | {"grant": "forged"})
rating, listing, request, decision = (exchange[k] for k in ("rating", "listing", "request", "decision"))
assert listing["operations"] == fixture["operations"]
validator.validate(decision | {"reason": "local_first"})
assert not validator.is_valid(request | {"allowed_locations": ["cloud"]})
assert all(listing[k] == request[k] == decision[k] for k in ("listing", "revision"))
assert request["operation"] == decision["operation"]
assert matches_revision(request, listing)
assert not matches_revision(request | {"revision": "r2"}, listing)
assert not matches_revision(request | {"operation": "unknown"}, listing)
runs = [{"coding": 105, "reasoning": 80}, {"coding": 100, "reasoning": 84},
        {"coding": 102, "reasoning": 81}]
assert valid_report(rating, 100, runs)
assert not valid_report(rating, 99, runs)
assert not valid_report(rating, 200, runs)
assert not valid_report(rating, 150, runs[:2])
assert not valid_report(rating, 150, runs[:2] + [{"coding": 100}])
assert not valid_report(rating | {"lower": {"coding": 101, "reasoning": 80}}, 150, runs)
profiles = fixture["profiles"]
config = decision["configuration"]
assert rating["configuration"] == config == choose({"op": request["operation"]}, profiles)
assert all(rating[k] == profiles[config][k] for k in ("lower", "standard", "evidence"))
assert decision["max_charge"] == profiles[config]["max_charge"]
for case in fixture["cases"]:
    assert choose(case, profiles) == case["expect"], case
patch = {"op": "patch"}
for delta in ({"current": False}, {"standard": "other"}, {"lower": {"coding": 999}}):
    assert choose(patch, {config: profiles[config] | delta}) == "NO_MATCH"
tied = {k: profiles[config] for k in ("a-v1-high", "a-v1-fast")}
assert choose(patch, tied) == choose(patch, dict(reversed(tied.items()))) == config
assert choose(patch | {"target": {"coding": 100}}, profiles) == "INVALID_TARGET"
# CTS-118 selection boundaries only. No dispatch, revocation service or money.
# Use three qualified configurations with local > peer > cloud prices.
options = {
    "local-v1": profiles[config] | {"location": "local", "expected_total": 7000, "max_charge": 8000},
    "a-v1-high": profiles["a-v1-high"],
    config: profiles[config],
}
peer_only = {"egress": ["a-v1-high"]}
assert choose(patch | {"policy": peer_only | {"ranking": "local_first"}}, options) == "local-v1"
assert choose(patch | {"policy": peer_only}, options) == "a-v1-high"
offline = options | {"local-v1": options["local-v1"] | {"current": False}}
assert choose(patch | {"policy": {"allowed_locations": ["local"]}}, offline) == "NO_MATCH"
pin = peer_only | {"mode": "pinned", "pin": config}
assert choose(patch | {"policy": pin}, offline) == "NO_MATCH"
assert choose(patch, offline) == config
assert choose(patch | {"policy": peer_only}, offline) == "a-v1-high"
assert choose(patch, {config: profiles[config] | {"location": "unknown"}}) == "NO_MATCH"
print(f"PASS WP-033 / WP-053A: 4 bodies, {len(fixture['cases'])} fictional decisions, "
      f"{len(fixture['invalid_operations'])} invalid declarations plus boundary checks.")
print("No real ratings, scheduler, billing or system CTS executed.")
