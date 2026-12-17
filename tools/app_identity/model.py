"""ADR-030 offline comparison of fictional records. No credentials, I/O or dispatch."""

from dataclasses import dataclass
from datetime import datetime, timezone
import re


@dataclass(frozen=True)
class Subject:
    user: str
    device: str
    application: str
    deployment: str
    release: str
    harness: str
    actor: str
    domain: str


@dataclass(frozen=True)
class Peer:
    subject: Subject
    uid: int
    boot: str
    process: str
    service: str
    session: str


@dataclass(frozen=True)
class Scope:
    subject: Subject
    grant: str
    task: str
    run: str
    provider: str
    instance: str
    capability: str
    version: str
    epoch: int
    term: int


@dataclass(frozen=True)
class Grant:
    scope: Scope
    not_before: int
    expires: int
    revoked: bool
    may_invoke: bool
    may_read_receipt: bool
    calls_remaining: int


@dataclass(frozen=True)
class Binding:
    scope: Scope
    invocation: str
    key: str
    unit: str


@dataclass(frozen=True)
class Context:
    """Hypothetical trusted inputs for ONE decision, never decoded from a request."""

    admitted: Peer | None
    writer: Peer | None  # independent observation for the complete current message
    current: bool  # authority, session, installation, membership and run checks succeeded
    now: int
    epoch: int
    term: int
    run_task: str
    grant: Grant | None
    seen: frozenset[str]
    prior: Binding | None  # authoritative lookup by invocation OR scoped key


HEADER = {
    "kind": "envelope", "schema_version": "0.1", "protocol_version": "0.1",
    "message_type": "request", "method": "capability.invoke",
}
OUTER_IDS = {"id", "domain_id", "correlation_id", "sender_id", "recipient_id"}
BODY_IDS = {"invocation_id", "idempotency_key", "run_id", "grant_id", "instance_id", "capability_id"}
MOCK_TARGET = ("principal:mock-sensor", "instance:mock-temperature", "cap:mock-temperature", "1.0.0")
REQUEST_LIMIT = 16


def identifier(value):
    return type(value) is str and re.fullmatch(r"[A-Za-z0-9:._-]{1,96}", value) is not None


def outer_id(value):
    return (type(value) is str and len(value) <= 128
            and re.fullmatch(r"[a-z][a-z0-9_-]*:[A-Za-z0-9._-]+", value) is not None)


def capability_version(value):
    return (type(value) is str and len(value) <= 64
            and re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:-[A-Za-z0-9.-]+)?", value) is not None)


def valid_peer(peer):
    if type(peer) is not Peer or type(peer.subject) is not Subject:
        return False
    subject = peer.subject
    return (type(peer.uid) is int and 0 < peer.uid < 2**32 - 1
            and outer_id(subject.actor) and outer_id(subject.domain)
            and all(map(identifier, (subject.user, subject.device, subject.application,
                                     subject.deployment, subject.release, subject.harness,
                                     peer.boot, peer.process, peer.service, peer.session))))


def valid_generation(scope):
    # Dataclass equality alone equates True, 1 and 1.0, including in saved bindings.
    return type(scope) is Scope and all(type(n) is int and n > 0 for n in (scope.epoch, scope.term))


def decide(message, *, trusted: Context):
    """Only the whole-second WP-002 Celsius fixture. A result never grants authority."""
    if type(trusted) is not Context or not valid_peer(trusted.admitted) or not valid_peer(trusted.writer):
        return "UNAUTHENTICATED"
    if trusted.admitted != trusted.writer:
        return "UNAUTHENTICATED"
    if trusted.current is not True or type(trusted.now) is not int or trusted.now < 0:
        return "UNAVAILABLE"
    if type(message) is not dict or message.keys() != HEADER.keys() | OUTER_IDS | {"sent_at", "body"}:
        return "INVALID_ARGUMENT"
    body = message["body"]
    if (type(body) is not dict or body.keys() != BODY_IDS | {"capability_version", "arguments"}
            or any(message[k] != v for k, v in HEADER.items())
            or not all(outer_id(message[k]) for k in OUTER_IDS)
            or not identifier(message["correlation_id"])
            or type(message["sent_at"]) is not str or len(message["sent_at"]) != 20
            or not all(identifier(body[k]) for k in BODY_IDS)
            or not capability_version(body["capability_version"])
            or type(body["arguments"]) is not dict
            or body["arguments"] != {"unit": "celsius"}):
        return "INVALID_ARGUMENT"
    if type(trusted.seen) is not frozenset or len(trusted.seen) > REQUEST_LIMIT or not all(map(outer_id, trusted.seen)):
        return "UNAVAILABLE"
    if len(trusted.seen) == REQUEST_LIMIT:
        return "RESOURCE_EXHAUSTED"
    if message["id"] in trusted.seen:
        return "CONFLICT"
    try:
        stamp = datetime.strptime(message["sent_at"], "%Y-%m-%dT%H:%M:%SZ")
        if stamp.isoformat() + "Z" != message["sent_at"]:
            return "INVALID_ARGUMENT"
        sent = stamp.replace(tzinfo=timezone.utc).timestamp()
    except (ValueError, OverflowError, OSError):
        return "INVALID_ARGUMENT"
    if not trusted.now - 30 <= sent <= trusted.now + 2:
        return "INVALID_ARGUMENT"

    principal = trusted.writer.subject
    grant = trusted.grant
    if type(grant) is not Grant or type(grant.scope) is not Scope:
        return "PERMISSION_DENIED"
    scope = grant.scope
    if (scope.subject != principal or message["sender_id"] != principal.actor
            or message["domain_id"] != principal.domain or message["recipient_id"] != scope.provider
            or not identifier(trusted.run_task) or trusted.run_task != scope.task
            or body["run_id"] != scope.run or body["grant_id"] != scope.grant
            or body["instance_id"] != scope.instance or body["capability_id"] != scope.capability
            or body["capability_version"] != scope.version):
        return "PERMISSION_DENIED"
    if (scope.provider, scope.instance, scope.capability, scope.version) != MOCK_TARGET:
        return "UNSUPPORTED"
    if grant.revoked is not False:
        return "REVOKED"
    if grant.may_invoke is not True:
        return "PERMISSION_DENIED"
    if (not valid_generation(scope) or type(trusted.epoch) is not int or type(trusted.term) is not int
            or (scope.epoch, scope.term) != (trusted.epoch, trusted.term)):
        return "STALE_EPOCH"
    if (type(grant.not_before) is not int or type(grant.expires) is not int
            or not 0 <= grant.not_before <= trusted.now < grant.expires):
        return "EXPIRED"
    if type(grant.calls_remaining) is not int or not 0 <= grant.calls_remaining <= 100:
        return "RESOURCE_EXHAUSTED"

    # Session/process changes require fresh admission, but do not change a logical call.
    if trusted.prior is not None:
        if grant.may_read_receipt is not True:
            return "PERMISSION_DENIED"
        binding = Binding(scope, body["invocation_id"], body["idempotency_key"], "celsius")
        if (type(trusted.prior) is not Binding or not valid_generation(trusted.prior.scope)
                or trusted.prior != binding):
            return "CONFLICT"
        return "WOULD_REPLAY"
    return "WOULD_INVOKE" if grant.calls_remaining else "RESOURCE_EXHAUSTED"
