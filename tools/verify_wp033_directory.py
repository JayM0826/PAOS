"""Offline WP-053 → WP-033 reference comparison. No identity, grants or dispatch."""

import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

PROPOSALS = Path(__file__).resolve().parents[1] / "spec" / "proposals"


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate fixture key: {key}")
        obj[key] = value
    return obj


def read(name):
    return json.loads((PROPOSALS / name).read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def snapshot(obj):
    # Distinguish JSON numbers, booleans and strings even where Python compares them equal.
    return json.dumps(obj, sort_keys=True, allow_nan=False)


def index(rows):
    """One active revision and destination per directory, listing and operation."""
    active = {}
    for directory, ref, revision, operation, listing, version in rows:
        if not all(type(v) is str and v for v in (directory, ref, operation, listing, version)):
            raise ValueError("invalid binding identifier")
        key = directory, ref, operation
        if type(revision) is not int or revision < 1 or key in active:
            raise ValueError("invalid or ambiguous active binding")
        active[key] = revision, listing, version
    return active


# This fixed test snapshot models a separate, reviewed source. Neither discovery
# nor the planning request can supply a table, an approval flag or a clock.
ROW = ("dir:offline", "listing:editor", 1, "patch", "dev-tools", "r3")
ACTIVE = index([ROW])
NOW = datetime(2029, 1, 1, tzinfo=timezone.utc)
EXPIRES = datetime(2030, 1, 1, tzinfo=timezone.utc)
APPROVED = snapshot({
    "listing": "dev-tools", "revision": "r3", "publisher": "dev", "audience": "team",
    "operations": read("wp-033-intelligence.json")["operations"],
})
LOOKUP = Draft202012Validator(read("wp-053-service-discovery.schema.json"))
PLANNING = Draft202012Validator(read("wp-033-intelligence.schema.json"))
LISTING = PLANNING.evolve(schema=PLANNING.schema["$defs"]["listing"])
REQUEST = PLANNING.evolve(schema=PLANNING.schema["$defs"]["request"])


def matches(query, reply, listing, request):
    """Compare one complete, single-item search and one fixed-operation request."""
    if not (LOOKUP.is_valid(query) and LOOKUP.is_valid(reply)
            and LISTING.is_valid(listing) and REQUEST.is_valid(request)):
        return False
    if (query["method"] != "service.search" or reply["method"] != query["method"]
            or "params" not in query or "result" not in reply or "target" in request):
        return False
    params, page = query["params"], reply["result"]
    if ("cursor" in params or "next_cursor" in page or len(page["items"]) != 1
            or params["directory_ref"] != page["directory_ref"]):
        return False
    item = page["items"][0]
    operation = request["operation"]
    key = page["directory_ref"], item["listing_ref"], operation
    if (type(item["revision"]) is not int or params["category"] != item["category"]
            or item["category"] != "code.edit" or item["provider_ref"] != "provider:dev"
            or item["provider_identity"] != "unverified"):
        return False
    try:
        expiry = datetime.strptime(item["expires_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return (NOW < expiry <= EXPIRES
            and ACTIVE.get(key) == (item["revision"], request["listing"], request["revision"])
            and (listing["listing"], listing["revision"]) == (request["listing"], request["revision"])
            and operation in listing["operations"] and snapshot(listing) == APPROVED)


def main():
    draft = read("wp-053-service-discovery.json")
    if draft["fixture_only"] is not True or draft["status"] != "proposed":
        raise ValueError("expected proposed discovery fixtures")
    search, = [case for case in draft["examples"] if case["name"] == "local-category"]
    original_query, original_reply = search["request"], search["response"]
    LOOKUP.validate(original_query)
    LOOKUP.validate(original_reply)
    exchange = read("wp-033-exchange.json")
    listing, request = exchange["listing"], exchange["request"]
    # The original PDF provider has no binding. Derive a distinct editor example.
    query, reply = deepcopy(original_query), deepcopy(original_reply)
    params, page = query["params"], reply["result"]
    item, = page["items"]
    params["category"] = "code.edit"
    item.update(category="code.edit", label="Example editor", listing_ref="listing:editor",
                provider_ref="provider:dev")
    if not matches(query, reply, listing, request):
        raise ValueError("reviewed editor example did not match")

    def result(**changes):
        return dict(reply, result=dict(page, **changes))

    other = dict(query, params=dict(params, directory_ref="dir:other"))
    other_page = result(directory_ref="dir:other")
    changed = deepcopy(listing)
    changed["operations"]["patch"]["minimum"]["coding"] -= 1
    negatives = [
        (original_query, original_reply, listing, request),
        (other, other_page, listing, request),
        (query, other_page, listing, request),
        (reply, query, listing, request),
        (query, result(items=[item, item]), listing, request),
        (query, result(items=[]), listing, request),
        (query, result(next_cursor="page:more"), listing, request),
        (query, reply, changed, request),
        (query, reply, dict(listing, audience="other"), request),
        (query, reply, dict(listing, publisher="other"), request),
        (query, reply, dict(listing, revision="r2"), dict(request, revision="r2")),
    ]
    for delta in ({"listing_ref": "listing:other"}, {"provider_ref": "provider:other"},
                  {"revision": True}, {"revision": 1.0}, {"revision": "1"}, {"revision": 2},
                  {"expires_at": "2029-01-01T00:00:00Z"}, {"expires_at": "2028-02-31T00:00:00Z"},
                  {"expires_at": "2031-01-01T00:00:00Z"}, {"binding": ROW}):
        negatives.append((query, result(items=[item | delta]), listing, request))
    for delta in ({"revision": "r2"}, {"revision": 3}, {"listing": "other"},
                  {"operation": "suggest"}, {"operation": "unknown"}, {"operation": 1},
                  {"binding": ROW}, {"target": {"coding": 100}}):
        negatives.append((query, reply, listing, request | delta))
    for number, args in enumerate(negatives, 1):
        if matches(*args):
            raise ValueError(f"unexpected match in negative case {number}")
    conflicts = [ROW, ROW[:-1] + ("r4",), ROW[:2] + (2,) + ROW[3:]]
    for row in conflicts:
        try:
            index([ROW, row])
        except ValueError:
            continue
        raise ValueError("ambiguous binding table accepted")
    print(f"PASS WP-053 -> WP-033: 1 synthetic match, {len(negatives)} mismatches, "
          f"{len(conflicts)} ambiguous tables rejected. No live authorization or CTS.")


if __name__ == "__main__":
    main()
