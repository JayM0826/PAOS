#!/usr/bin/env python3
"""Static checks for the WP-053 draft. No geography, policy, network or provider execution."""

import json
import re
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SPEC = Path(__file__).resolve().parents[1] / "spec"


def load(name):
    return json.loads((SPEC / name).read_text(encoding="utf-8"))


def check(condition, reason):
    if not condition:
        raise SystemExit(reason)


def check_docs(operations):
    adr = (SPEC / "adr/ADR-027-service-discovery.md").read_text(encoding="utf-8")
    contract = load("contract.json")
    known = {r["id"] for r in contract["requirements"]}
    known.update(t["id"] for t in load("tests/acceptance.json")["cases"])
    methods = {m for service in contract["services"].values() for m in service}
    check(len(set(operations)) == len(operations) == 8, "Expected eight distinct proposals")
    check(not methods.intersection(operations), "Review any promotion into the canonical catalog")
    cases = re.findall(r"^\| (SD-\d+) \| .*? \| ([^|]+) \|$", adr, re.M)
    expected = [f"SD-{i:02}" for i in range(1, 9)]
    check([case for case, _ in cases] == expected * 2, "Missing EN/ZH review case")
    check(cases[:8] == cases[8:], "EN/ZH baseline references differ")
    for case, refs in cases:
        ids = set(re.findall(r"(?:REQ|CTS)-\d+", refs))
        check("REQ-" in refs and "CTS-" in refs and ids <= known, f"Check references for {case}")
    for language, section in zip(("en", "zh"), adr.split('<a id="zh"></a>'), strict=True):
        names = re.findall(r"^\| `(service\.\w+)` \|", section, re.M)
        check(names == operations, f"Operation table differs in {language}")
        doc = SPEC / language / f"PAOS-Architecture-v0.3-{language}.md"
        text = doc.read_text(encoding="utf-8")
        check('id="service-discovery"' in text and "ADR-027-service-discovery.md" in text, str(doc))


def check_examples(examples, validator):
    for case in examples.values():
        req, rep = case["request"], case["response"]
        validator.validate(req)
        validator.validate(rep)
        params, page = req["params"], rep["result"]
        check(req["method"] == rep["method"], "Method mismatch")
        check(page["directory_ref"] == params["directory_ref"], "Wrong directory")
        check(len(page["items"]) <= params["limit"], "Too many items")
        for item in page["items"]:
            check(item["category"] == params["category"], "Wrong category")
            # jsonschema's RFC 3339 format checker is an optional dependency.
            datetime.strptime(item["expires_at"], "%Y-%m-%dT%H:%M:%SZ")
    first, last = examples["manual-area"], examples["last-page"]
    params = dict(first["request"]["params"], cursor=first["response"]["result"]["next_cursor"])
    check(last["request"]["params"] == params, "Continuation changed query or cursor")
    check(last["request"]["method"] == first["request"]["method"], "Continuation changed method")
    check("next_cursor" not in last["response"]["result"], "Expected final page")


def main():
    draft = load("proposals/wp-053-service-discovery.json")
    check(draft["status"] == "proposed" and draft["fixture_only"] is True, "Draft metadata")
    check_docs(draft["operations"])
    schema = load("proposals/wp-053-service-discovery.schema.json")
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    cases = {case["name"]: case for case in draft["examples"]}
    check(len(cases) == len(draft["examples"]), "Duplicate fixture name")
    check(cases["local-category"]["request"]["method"] == "service.search", "Missing category search")
    check(cases["manual-area"]["request"]["method"] == "service.nearby", "Missing area lookup")
    check_examples(cases, validator)

    nearby = cases["manual-area"]["request"]
    search = cases["local-category"]["request"]
    reply = cases["manual-area"]["response"]
    rejected = []
    for field in ("area_ref", "radius_m", "directory_ref"):
        candidate = deepcopy(nearby)
        del candidate["params"][field]
        rejected.append(candidate)
    for field, value in [
        ("latitude", 0), ("longitude", 0), ("actor_id", "user:demo"),
        ("domain_id", "domain:demo"), ("grant_id", "grant:demo"),
        ("radius_m", 0), ("radius_m", 50001), ("radius_m", 1.5),
        ("limit", 0), ("limit", 33), ("area_ref", "area:invalid\n"),
    ]:
        rejected.append(dict(nearby, params={**nearby["params"], field: value}))
    rejected.extend([
        dict(search, params=dict(search["params"], area_ref="area:demo")),
        dict(search, params=dict(search["params"], radius_m=5)),
        dict(nearby, method="service.publish"),
        dict(nearby, result=reply["result"]),
    ])
    for field in ("provider_identity", "sponsored", "expires_at", "revision"):
        candidate = deepcopy(reply)
        del candidate["result"]["items"][0][field]
        rejected.append(candidate)
    for index, bad in enumerate(rejected):
        check(not validator.is_valid(bad), f"Unexpectedly valid example {index}")
    print(f"PASS WP-053 static draft: {len(cases)} exchanges, {len(rejected)} invalid bodies rejected.")
    print("Eight SD cases and all system CTS remain not_run.")


if __name__ == "__main__":
    main()
