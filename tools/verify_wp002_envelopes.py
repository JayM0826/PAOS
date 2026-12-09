#!/usr/bin/env python3
"""Verify fictional WP-002 envelope shapes and request/response pairing."""

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SPEC = Path(__file__).resolve().parents[1] / "spec"
PROPOSALS = SPEC / "proposals"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def exchange_check(request, response, outer, inner):
    if not outer.is_valid(request):
        return "request_envelope"
    if not outer.is_valid(response):
        return "response_envelope"
    if request["message_type"] != "request" or response["message_type"] != "response":
        return "direction"
    if request["method"] != response["method"]:
        return "method"
    if request["domain_id"] != response["domain_id"]:
        return "domain"
    if request["correlation_id"] != response["correlation_id"]:
        return "correlation"
    if (request["sender_id"], request["recipient_id"]) != (
        response["recipient_id"],
        response["sender_id"],
    ):
        return "participants"

    if not inner.is_valid({"method": request["method"], "params": request["body"]}):
        return "request_payload"
    body = response["body"]
    if set(body) not in ({"result"}, {"error"}):
        return "response_body"
    if not inner.is_valid({"method": response["method"], **body}):
        return "response_payload"
    if "error" in body and body["error"]["correlation_id"] != response["correlation_id"]:
        return "error_correlation"
    if request["method"] == "capability.invoke" and "result" in body:
        for key in ("invocation_id", "run_id"):
            if body["result"][key] != request["body"][key]:
                return "receipt_binding"
    return "valid"


def apply_edit(messages, edit):
    target = messages[edit["target"]]
    *parents, key = edit["path"]
    for parent in parents:
        target = target[parent]
    if "value" in edit:
        target[key] = edit["value"]
    else:
        del target[key]


def main():
    canonical = load(SPEC / "schemas" / "paos-core.schema.json")
    method = load(PROPOSALS / "wp-002-local-methods.schema.json")
    vectors = load(PROPOSALS / "wp-002-envelope-examples.json")
    if vectors["status"] != "proposed":
        raise SystemExit("Envelope exchange examples must remain marked proposed")

    Draft202012Validator.check_schema(canonical)
    Draft202012Validator.check_schema(method)
    outer = Draft202012Validator(canonical, format_checker=FormatChecker()).evolve(
        schema={"$ref": "#/$defs/envelope"}
    )
    inner = Draft202012Validator(method)

    names = set()
    accepted = set()
    rejected = 0
    for case in vectors["cases"]:
        name = case["id"]
        if name in names:
            raise SystemExit(f"Duplicate envelope example identifier: {name}")
        names.add(name)
        messages = copy.deepcopy(
            {
                "request": vectors["messages"]["invoke-request"],
                "response": vectors["messages"][case["response"]],
            }
        )
        if "edit" in case:
            apply_edit(messages, case["edit"])
        actual = exchange_check(messages["request"], messages["response"], outer, inner)
        if actual != case["expected"]:
            raise SystemExit(f"{name}: expected {case['expected']}, got {actual}")
        if actual == "valid":
            accepted.add(case["response"])
        else:
            rejected += 1

    if accepted != {"invoke-success", "invoke-revoked"} or rejected == 0:
        raise SystemExit("Expected both valid response alternatives and negative vectors")
    print(f"PASS proposed WP-002 envelope exchanges: {len(accepted)} valid, {rejected} rejected")
    print("Scope: envelope shape and pairing only. No peer authentication, authority or transport is tested.")


if __name__ == "__main__":
    main()
