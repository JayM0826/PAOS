"""Run a fixed local comparison. No caller-supplied paths, messages or authority."""

from dataclasses import replace
import json
from pathlib import Path

from .model import Authority, Binding, Context, Grant, Peer, Scope, Subject, Trace


def unique_fields(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            raise ValueError("duplicate WP-002 field")
        record[key] = value
    return record


def observations():
    # Independently specified expectations. Never learn identity or permission
    # from the envelope, even when the request looks like the reviewed example.
    subject = Subject("user:one", "device:one", "app:reader", "deploy:one",
                      "release:one", "harness:one", "principal:demo-agent", "domain:demo")
    peer = Peer(subject, 1001, "boot:one", "process:one", "daemon:one", "session:one")
    scope = Scope(subject, "grant:review-demo", "task:demo", "run:review-demo",
                  "principal:mock-sensor", "instance:mock-temperature",
                  "cap:mock-temperature", "1.0.0", 1, 1)
    grant = Grant(scope, 1700000000, 1700000100, False, True, True, 1)
    authority = Authority(True, 1700000040, 1, 1, "task:demo", grant, None)
    prior = Binding(scope, "inv:review-demo", "key:invoke-demo", "celsius")
    return peer, authority, prior


def example_request():
    path = Path(__file__).resolve().parents[2] / "spec/proposals/wp-002-envelope-examples.json"
    fixtures = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    return fixtures["messages"]["invoke-request"]


def example():
    peer, authority, prior = observations()
    context = Context(**vars(authority), admitted=peer, writer=peer, seen=frozenset())
    return example_request(), context, prior


def main():
    request = example_request()
    peer, first, prior = observations()
    retry = replace(first, prior=prior, grant=replace(first.grant, calls_remaining=0))
    child = replace(peer, process="process:child")
    fresh = replace(peer, session="session:two")
    revoked = replace(retry, grant=replace(retry.grant, revoked=True))
    trace = Trace()
    results = {}

    def send(name, writer, authority):
        results[name] = trace.receive(request | {"id": f"msg:{name}"},
                                      writers=(writer,), authority=authority)

    trace.admit(peer=peer, approved=True)
    send("first", peer, first)
    send("retry", peer, retry)
    send("inherited", child, retry)
    send("returned", peer, retry)
    trace.admit(peer=fresh, approved=True)
    send("reconnected", fresh, retry)
    send("revoked", fresh, revoked)
    print(json.dumps({"scope": "offline-proposal-only", "decisions": results}))


if __name__ == "__main__":
    main()
