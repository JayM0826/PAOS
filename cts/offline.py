"""Partial v0.5 checks over repository fixtures only. No external services."""

from collections import Counter
from copy import deepcopy
import hashlib
import json

from tools.placement import planner
from tools.service_directory import (
    CATEGORY, DIRECTORY, EDITOR, REVISION, START, Client, Directory, check_submission,
)
from tools.service_directory.selection import PlacementReview
from tools.verify_linux_quickstart import require


def rejected(error, action, *args, **kwargs):
    try:
        action(*args, **kwargs)
    except error:
        return
    raise RuntimeError(f"unexpected acceptance by {action.__name__}")


def check_ratings():
    records = planner.load_evidence()
    require(set(records) == {"local-v1", "a-v1-fast", "a-v1-high"}, "incomplete rating set")
    mutations = 0
    for name, record in records.items():
        runs = record["runs"]
        require(len(runs) == 3, "missing rating trial")
        # A second calculation, independent of the planner's minimum and its review pins.
        expected = {dim: sorted(row[dim] for row in runs)[0] for dim in ("coding", "reasoning")}
        require(planner.recompute(name, record) == expected == record["rating"]["lower"],
                "rating did not reproduce")
        for change in ({"quantization": "int2"}, {"standard": "fixture-v2"},
                       {"lower": {"coding": 115}}, {"dataset_sha256": "0" * 64},
                       {"evaluator": "other-lab"}):
            bad = record | {"rating": record["rating"] | change}
            rejected(ValueError, planner.recompute, name, bad)
            mutations += 1
    raw = json.dumps(records, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return {"configurations": len(records), "trials": sum(len(r["runs"]) for r in records.values()),
            "evidence_sha256": hashlib.sha256(raw).hexdigest(), "rating_mutations_rejected": mutations}


def check_transfer():
    # CTS-118 needs a qualifying yet more expensive local option. This separate
    # synthetic request and price table never change the approved editor listing.
    op = {"dependency": "required", "standard": "fixture-v1",
          "minimum": {"coding": 90, "reasoning": 80}}
    require(planner.valid("operation", op), "invalid placement scenario")
    local, peer, cloud = "local-v1", "a-v1-high", "a-v1-fast"
    profiles = deepcopy(planner.FIXTURE["profiles"])
    for name, price in ((local, 9000), (peer, 5000), (cloud, 3000)):
        profiles[name].update(expected_total=price, max_charge=price)
    base = planner.FIXTURE["policy"] | {"egress": [peer]}

    def choose(expected, *, available=profiles, **policy):
        outcome = planner._select(op, {}, base | policy, available, now=150)
        if expected == "NO_MATCH":
            require(outcome == {"result": expected}, "ineligible plan accepted")
            return expected
        require(outcome["result"] == "SELECTED" and outcome["configuration"] == expected
                and type(outcome["max_charge"]) is int
                and outcome["max_charge"] == profiles[expected]["max_charge"], "wrong placement")
        return profiles[expected]["location"]

    device = choose(local, ranking="local_first")
    initial = choose(peer)
    local_only = choose("NO_MATCH", available={peer: profiles[peer], cloud: profiles[cloud]},
                        allowed_locations=["local"])
    pinned = choose("NO_MATCH", mode="pinned", pin=cloud)
    authorized = choose(cloud, egress=[peer, cloud])
    # Re-evaluate after revocation. There is no sender or billing path in this harness.
    after = choose(peer)
    return {"local_first": device, "economy": initial, "offline_local_only": local_only,
            "pin_without_transfer": pinned, "with_transfer": authorized, "after_revocation": after}


def check_decision(index, expected, **conditions):
    vector = planner.FIXTURE["cases"][index - 1]
    decision = planner.replay(index, **conditions)
    listing = planner.EXCHANGE["listing"]
    require(planner.valid("decision", decision)
            and (decision["listing"], decision["revision"], decision["operation"])
            == (listing["listing"], listing["revision"], vector["op"]),
            "malformed or misbound placement decision")
    actual = decision.get("configuration", decision["result"])
    require(actual == expected, f"case {index} differs from the reviewed outcome")
    if decision["result"] == "SELECTED":
        policy = planner.FIXTURE["policy"] | vector.get("policy", {})
        ceiling = planner.FIXTURE["profiles"][expected]["max_charge"]
        reason = "pinned" if policy["mode"] == "pinned" else policy["ranking"]
        require(decision["max_charge"] == ceiling <= policy["cap"] and decision["reason"] == reason,
                "unexpected spending limit or ranking policy")
    return decision["result"]


def check_selection():
    vectors = planner.FIXTURE["cases"]
    require(len(vectors) == 25, "review the updated placement table")
    counts = Counter(check_decision(i, v["expect"]) for i, v in enumerate(vectors, 1))

    # Case 13 requires E3. A weaker current report cannot replace the withdrawn one.
    check_decision(13, "a-v1-high", now=199)
    check_decision(13, "NO_MATCH", now=200)
    check_decision(13, "NO_MATCH", revoked=["a-v1-high"])
    check_decision(10, "NO_MATCH", denied_egress=["a-v1-high"])
    check_decision(10, "NO_MATCH", offline=["a-v1-high"])
    check_decision(5, "a-v1-fast")
    check_decision(5, "a-v1-high", denied_egress=["a-v1-fast"])
    check_decision(5, "NO_MATCH", denied_egress=["a-v1-high", "a-v1-fast"])
    return {"cases": len(vectors), "outcomes": dict(counts),
            "required": check_decision(9, "NO_MATCH"), "optional": check_decision(4, "NO_MODEL"),
            "out_of_range": check_decision(15, "INVALID_TARGET"),
            "transfer": check_transfer()}


def check_publication():
    submitted = planner.EXCHANGE["listing"]
    check_submission(Client.PUBLISHER, submitted)
    modes = sorted(item["dependency"] for item in submitted["operations"].values())
    require(modes == ["dynamic", "embedded", "none", "optional", "required"],
            "missing declaration mode")
    for change in ({}, {"dependency": "none", "minimum": {"coding": 1}},
                   {"dependency": "dynamic", "standard": "fixture-v1",
                    "minimum": {"coding": 101}, "maximum": {"coding": 100}}):
        bad = deepcopy(submitted)
        bad["operations"]["plan"] = change
        rejected(ValueError, check_submission, Client.PUBLISHER, bad)
    changed = deepcopy(submitted)
    changed["operations"]["patch"]["minimum"]["coding"] += 1
    for candidate in (changed, submitted | {"audience": "public"}):
        rejected(PermissionError, check_submission, Client.PUBLISHER, candidate)
    return {"modes": modes, "malformed_revisions_rejected": 3, "stale_approvals_rejected": 2}


def visible(store, client, limit):
    params = {"directory_ref": DIRECTORY, "category": CATEGORY, "limit": limit}
    results = {}
    # The fixed snapshot has only two visible revisions. Bound the walk even on a broken cursor.
    for _ in range(2):
        response = store.search(client, {"method": "service.search", "params": params})
        require(response.keys() == {"method", "result"} and response["method"] == "service.search",
                "unexpected search response")
        page = response["result"]
        require(not page.keys() - {"directory_ref", "items", "next_cursor"}
                and page["directory_ref"] == DIRECTORY and len(page["items"]) <= limit,
                "invalid directory or page size")
        for item in page["items"]:
            key = item["listing_ref"], item["revision"]
            require(item.keys() == {"listing_ref", "revision", "provider_ref", "category", "label",
                                    "expires_at", "provider_identity", "sponsored"}
                    and key not in results and item["provider_identity"] == "unverified"
                    and item["provider_ref"] == "provider:dev" and item["category"] == CATEGORY,
                    "duplicate or improperly verified listing")
            details = store.describe(client, DIRECTORY, *key)
            require(details.keys() == {"listing", "revision", "operations"},
                    "unexpected disclosure in a service description")
            if key == (EDITOR, REVISION):
                require(details == {k: planner.EXCHANGE["listing"][k] for k in details},
                        "editor requirements differ from the approved revision")
            else:
                require(details == {"listing": "reader", "revision": "r1",
                                    "operations": {"open": {"dependency": "none"}}},
                        "unexpected reader requirements")
            results[key] = (item, details)
        if "next_cursor" not in page:
            return results
        params["cursor"] = page["next_cursor"]
    raise RuntimeError("unexpected extra directory page")


def require_decision(actual, expected, message):
    # Dictionary equality alone accepts a float in place of an integer charge.
    require(planner.valid("decision", actual) and actual == expected, message)


def check_discovery():
    store = Directory()
    first, other = Client.BUILTIN, Client.THIRD_PARTY
    initial = visible(store, first, 1)
    require(set(initial) == {(EDITOR, REVISION), ("listing:reader", 2)}
            and visible(store, other, 1) == initial
            and visible(store, first, 2) == visible(store, other, 2) == initial,
            "unequal or excessive visibility")
    selection = DIRECTORY, EDITOR, REVISION, "patch"
    for client in (first, other):
        rejected(PermissionError, store.describe, client, DIRECTORY, "listing:hidden", 1)
        rejected(PermissionError, store.check_invocation, client, *selection)
        request = store.placement_request(client, *selection)
        require(request == planner.EXCHANGE["request"], "unreviewed directory mapping")
        # The two proposals use different clocks. No model is eligible at
        # the directory timestamp. Replay the separate rating fixture explicitly.
        no_match = request | {"result": "NO_MATCH", "policy_revision": "p1"}
        require_decision(planner.evaluate_request(request, now=START), no_match,
                         "unexpected expired rating decision at directory time")
        require_decision(planner.evaluate_request(request, now=150), planner.EXCHANGE["decision"],
                         "unexpected standalone planner replay")
    # Test the search itself so that a later denial of details cannot hide a leaked page.
    params = {"directory_ref": DIRECTORY, "category": CATEGORY, "limit": 1}
    query = {"method": "service.search", "params": params}
    cursor = store.search(other, query)["result"]["next_cursor"]
    store.revoke(other)
    rejected(PermissionError, store.search, other, query)
    rejected(PermissionError, store.search, other, query | {"params": params | {"cursor": cursor}})
    rejected(PermissionError, store.describe, other, *selection[:3])
    rejected(PermissionError, store.placement_request, other, *selection)
    require(visible(store, first, 1) == initial, "revocation affected the other client")
    return {"visible_per_client": len(initial), "invocations_denied": 2,
            "independent_revocation": True, "reviewed_operation": selection[-1],
            "selection_at_directory_time": "NO_MATCH"}


def check_shared_clock():
    """Exercise publication, lookup, eligibility changes and expiry on one timeline."""
    shared = planner.RegistryFixture.DIRECTORY
    records = planner.load_evidence(registry=shared)
    require(set(records) == {"local-v1", "a-v1-fast", "a-v1-high"}, "shared rating set changed")
    for name, record in records.items():
        report = record["rating"]
        expected = {k: sorted(row[k] for row in record["runs"])[0] for k in ("coding", "reasoning")}
        require((report["issued_at"], report["expires_at"]) == (START, START + 60)
                and len(record["runs"]) == 3 and report["lower"] == expected
                and planner.recompute(name, record, now=START, registry=shared) == expected,
                "invalid shared-clock observations")

    a, b = Client.BUILTIN, Client.THIRD_PARTY
    review = PlacementReview()
    cloud, peer = "a-v1-fast", "a-v1-high"
    expected = planner.EXCHANGE["decision"] | {"policy_revision": "p1-dir"}
    for client in (a, b):
        require_decision(review.select(client, now=START), expected,
                         "unexpected initial shared-clock decision")

    remaining = hashlib.sha256(json.dumps([peer]).encode()).hexdigest()[:12]
    revised = "p1-dir-e" + remaining
    no_match = planner.EXCHANGE["request"] | {"result": "NO_MATCH", "policy_revision": "p1-dir"}

    peer_expected = expected | {"configuration": peer, "max_charge": 9000}

    def replacement(client, when):
        require_decision(review.select(client, now=when), peer_expected | {"policy_revision": revised},
                         "stale or misbound shared-clock decision")

    review.narrow(denied_egress=[cloud])
    replacement(a, START)
    replacement(b, START)
    rejected(PermissionError, review.directory.check_invocation, a,
             DIRECTORY, EDITOR, REVISION, "patch", now=START)
    review.directory.revoke(a)
    rejected(PermissionError, review.select, a, now=START)
    replacement(b, START + 1)
    review.narrow(offline=[peer])
    require_decision(review.select(b, now=START + 1), no_match | {"policy_revision": revised},
                     "stale offline endpoint")

    # Isolate rating withdrawal and expiry from transfer and endpoint loss.
    expiry = PlacementReview()
    require_decision(expiry.select(a, now=START), expected, "expected initial selection")
    expiry.narrow(revoked=[cloud])
    for client, when in ((a, START + 1), (b, START + 59)):
        require_decision(expiry.select(client, now=when), peer_expected,
                         "rating withdrawal lost across clients")
    require_decision(expiry.select(b, now=START + 60), no_match, "expired replacement")
    rejected(ValueError, expiry.select, a, now=START + 59)
    raw = json.dumps(records, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return {"trials": 9, "evidence_sha256": hashlib.sha256(raw).hexdigest(),
            "initial": "cloud", "after_withdrawal": "personal_domain",
            "remaining_node_offline": "NO_MATCH", "at_expiry": "NO_MATCH",
            "revoked_lookup_denied": True, "invocation_denied": True}


def exercise():
    return {"simulation_only": True, "ratings": check_ratings(), "selection": check_selection(),
            "publication": check_publication(), "discovery": check_discovery(),
            "shared_clock": check_shared_clock()}
