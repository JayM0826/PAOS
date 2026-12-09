#!/usr/bin/env python3
"""Check the review-only WP-002 payload schema against fictional examples."""

import copy
import json
from itertools import chain
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
PROPOSALS = ROOT / "spec" / "proposals"
METHODS = {"grant.issue", "grant.revoke", "capability.invoke"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, description):
    if not condition:
        raise SystemExit(description)


def changed(payload, edit):
    candidate = copy.deepcopy(payload)
    edit(candidate)
    return candidate


def main():
    schema = load(PROPOSALS / "wp-002-local-methods.schema.json")
    suite = load(PROPOSALS / "wp-002-local-method-examples.json")
    require(suite["status"] == "proposed", "WP-002 examples must be marked proposed")
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    contract = load(ROOT / "spec" / "contract.json")
    draft_codes = set(schema["$defs"]["error"]["properties"]["code"]["enum"])
    require(draft_codes <= set(contract["error_codes"]), "Draft contains a noncanonical error code")
    catalog = set(chain.from_iterable(contract["services"].values()))
    require(METHODS <= catalog, "A draft method is missing from the canonical service catalog")

    samples = {}
    ids = set()
    for case in suite["cases"]:
        name = case["id"]
        payload = case["payload"]
        require(name not in ids, f"Duplicate example identifier: {name}")
        ids.add(name)
        validator.validate(payload)
        part = next(key for key in ("params", "result", "error") if key in payload)
        samples[payload["method"], part] = payload

    expected = {(method, part) for method in METHODS for part in ("params", "result")}
    require(expected <= samples.keys(), "Missing a request or success example for a WP-002 method")
    error = next((payload for (_, part), payload in samples.items() if part == "error"), None)
    require(error is not None, "Missing a structured error example")

    issue = samples["grant.issue", "params"]
    issue_result = samples["grant.issue", "result"]
    revoke = samples["grant.revoke", "params"]
    invoke = samples["capability.invoke", "params"]
    invoke_result = samples["capability.invoke", "result"]
    negatives = [
        ("unknown method", changed(revoke, lambda p: p.update(method="grant.unknown"))),
        ("claimed actor", changed(issue, lambda p: p["params"].update(actor_id="principal:claimed"))),
        ("duplicate domain scope", changed(revoke, lambda p: p["params"].update(domain_id="domain:demo"))),
        ("empty identifier", changed(revoke, lambda p: p["params"].update(grant_id=""))),
        ("oversized identifier", changed(revoke, lambda p: p["params"].update(grant_id="x" * 97))),
        ("invalid identifier alphabet", changed(revoke, lambda p: p["params"].update(grant_id="grant:/bad"))),
        ("mismatched body", changed(revoke, lambda p: p.update(method="capability.invoke"))),
        ("duration beyond pilot bound", changed(issue, lambda p: p["params"].update(ttl_seconds=3601))),
        ("quota beyond pilot bound", changed(issue, lambda p: p["params"].update(max_calls=101))),
        ("zero quota", changed(issue, lambda p: p["params"].update(max_calls=0))),
        ("boolean quota", changed(issue, lambda p: p["params"].update(max_calls=True))),
        ("timestamp beyond U53", changed(issue_result, lambda p: p["result"]["scope"].update(expires_at=1 << 53))),
        ("negative timestamp", changed(issue_result, lambda p: p["result"]["scope"].update(not_before=-1))),
        ("missing idempotency key", changed(invoke, lambda p: p["params"].pop("idempotency_key"))),
        ("unsupported unit", changed(invoke, lambda p: p["params"]["arguments"].update(unit="fahrenheit"))),
        ("unknown argument", changed(invoke, lambda p: p["params"]["arguments"].update(extra=True))),
        ("unmarked simulated receipt", changed(invoke_result, lambda p: p["result"]["result"].update(simulated=False))),
        ("mixed success and failure", changed(invoke_result, lambda p: p.update(error=error["error"]))),
        ("noncanonical error", changed(error, lambda p: p["error"].update(code="MADE_UP"))),
        ("untyped retry hint", changed(error, lambda p: p["error"].update(retryable="true"))),
        ("missing correlation id", changed(error, lambda p: p["error"].pop("correlation_id"))),
    ]
    for name, payload in negatives:
        require(not validator.is_valid(payload), f"Invalid proposed payload unexpectedly accepted: {name}")

    print(f"PASS proposed WP-002 payload shapes: {len(ids)} examples, {len(negatives)} negative cases")
    print("Scope: JSON Schema structure only. No wire, authority, transport or system CTS verification.")


if __name__ == "__main__":
    main()
