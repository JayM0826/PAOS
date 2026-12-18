"""Offline examples only. No evaluation, grant validation, dispatch or billing."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator

SPEC = Path(__file__).resolve().parents[1] / "spec"
MAX_CHARGE = 2**53 - 1  # Same integer limit as the SELECTED decision schema.
EVIDENCE_TIERS = ("E1", "E2", "E3")
# One fictional endpoint per configuration. Keep its approved location independent
# of candidate data so a replacement cannot inherit consent or claim to be local.
FIXTURE_LOCATIONS = {
    "local-v1": "local",
    "a-v1-high": "personal_domain",
    "a-v1-fast": "cloud",
}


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
    floor = policy.get("evidence_floor")
    cap = policy.get("cap")
    authorized = policy.get("authorized", [])
    egress = policy.get("egress", [])
    if (ranking not in placement["ranking"]
            or any(not isinstance(group, list) or not all(isinstance(v, str) for v in group)
                   for group in (allowed, authorized, egress))
            or not set(allowed) <= set(placement["locations"])
            or floor not in EVIDENCE_TIERS or type(cap) is not int or not 0 <= cap <= MAX_CHARGE
            or policy.get("mode") not in ("auto", "pinned")):
        return "NO_MATCH"
    candidates = []
    for key, p in profiles.items():
        if key not in authorized or p.get("current") is not True:
            continue
        if policy["mode"] == "pinned" and key != policy.get("pin"):
            continue
        location = p.get("location")
        if location not in allowed or location != FIXTURE_LOCATIONS.get(key):
            continue
        if location != "local" and key not in egress:
            continue
        tier = p.get("evidence")
        if (p.get("standard") != op["standard"] or tier not in EVIDENCE_TIERS
                or EVIDENCE_TIERS.index(tier) < EVIDENCE_TIERS.index(floor)):
            continue
        total, ceiling = p.get("expected_total"), p.get("max_charge")
        if (type(total) is not int or type(ceiling) is not int
                or not 0 <= total <= ceiling <= cap):
            continue
        lower = p.get("lower")
        if not vector.is_valid(lower) or any(type(v) is not int for v in lower.values()):
            continue
        if all(lower.get(k, -1) >= v for k, v in (target or op["minimum"]).items()):
            penalty = int(ranking == "local_first" and location != "local")
            candidates.append((penalty, total, ceiling, key))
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
vector = validator.evolve(schema=schema["$defs"]["vector"])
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
assert {key: p["location"] for key, p in profiles.items()} == FIXTURE_LOCATIONS
config = decision["configuration"]
assert rating["configuration"] == config == choose({"op": request["operation"]}, profiles)
assert all(rating[k] == profiles[config][k] for k in ("lower", "standard", "evidence"))
assert decision["max_charge"] == profiles[config]["max_charge"]
for case in fixture["cases"]:
    assert choose(case, profiles) == case["expect"], case
patch = {"op": "patch"}
for delta in ({"current": False}, {"standard": "other"}, {"lower": {"coding": 999}}):
    assert choose(patch, {config: profiles[config] | delta}) == "NO_MATCH"
for field in ("expected_total", "max_charge", "evidence"):
    incomplete = {k: v for k, v in profiles[config].items() if k != field}
    assert choose(patch, {config: incomplete}) == "NO_MATCH"
for delta in ({"expected_total": False}, {"expected_total": 3000.5}, {"expected_total": -1},
              {"max_charge": None}, {"max_charge": 6000.0}, {"max_charge": 2999},
              {"evidence": "E9"}, {"evidence": None}, {"current": 1}):
    assert choose(patch, {config: profiles[config] | delta}) == "NO_MATCH", delta
for policy in ({"evidence_floor": "E0"}, {"cap": 9000.0},
               {"egress": "not-" + config}, {"authorized": "not-" + config}):
    assert choose(patch | {"policy": policy}, profiles) == "NO_MATCH"
for lower in (None, {"coding": 1001, "reasoning": 1001}, {"coding": 999.0, "reasoning": 990}):
    assert choose(patch, {config: profiles[config] | {"lower": lower}}) == "NO_MATCH"
oversized = {config: profiles[config] | {"max_charge": MAX_CHARGE + 1}}
assert choose(patch | {"policy": {"cap": MAX_CHARGE + 1}}, oversized) == "NO_MATCH"
tied = {k: profiles[config] | {"location": FIXTURE_LOCATIONS[k]} for k in ("a-v1-high", config)}
assert all(choose(patch, {k: p}) == k for k, p in tied.items())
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
for replacement in ("cloud", "local"):
    moved = {"a-v1-high": profiles["a-v1-high"] | {"location": replacement}}
    assert choose(patch | {"policy": peer_only}, moved) == "NO_MATCH"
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
