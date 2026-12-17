"""Run a fixed local comparison. No caller-supplied paths, messages or authority."""

from dataclasses import replace
import json
from pathlib import Path

from .model import Binding, Context, Grant, Peer, Scope, Subject, decide


def unique_fields(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            raise ValueError("duplicate WP-002 field")
        record[key] = value
    return record


def example():
    # Independently specified expectations. Never learn identity or permission
    # from the envelope, even when the request looks like the reviewed example.
    subject = Subject("user:one", "device:one", "app:reader", "deploy:one",
                      "release:one", "harness:one", "principal:demo-agent", "domain:demo")
    peer = Peer(subject, 1001, "boot:one", "process:one", "daemon:one", "session:one")
    scope = Scope(subject, "grant:review-demo", "task:demo", "run:review-demo",
                  "principal:mock-sensor", "instance:mock-temperature",
                  "cap:mock-temperature", "1.0.0", 1, 1)
    grant = Grant(scope, 1700000000, 1700000100, False, True, True, 1)
    context = Context(peer, peer, True, 1700000040, 1, 1, "task:demo", grant, frozenset(), None)
    prior = Binding(scope, "inv:review-demo", "key:invoke-demo", "celsius")
    path = Path(__file__).resolve().parents[2] / "spec/proposals/wp-002-envelope-examples.json"
    fixtures = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    request = fixtures["messages"]["invoke-request"]
    return request, context, prior


def main():
    request, context, prior = example()
    retry = replace(context, prior=prior, seen=frozenset({"msg:first"}),
                    grant=replace(context.grant, calls_remaining=0))
    cases = {
        "first": context,
        "retry": retry,
        "inherited": replace(retry, writer=replace(retry.writer, process="process:child")),
        "revoked": replace(retry, grant=replace(retry.grant, revoked=True)),
    }
    print(json.dumps({
        "scope": "offline-proposal-only",
        "decisions": {name: decide(request | {"id": f"msg:{name}"}, trusted=case)
                      for name, case in cases.items()},
    }, sort_keys=True))


if __name__ == "__main__":
    main()
