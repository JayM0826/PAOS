"""Offline ADR-030 examples. No system CTS, peer inspection or credential checks."""

from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.app_identity.__main__ import example
from tools.app_identity.model import decide


class IdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[2] / "spec/contract.json"
        cls.errors = set(json.loads(path.read_text(encoding="utf-8"))["error_codes"])

    def setUp(self):
        self.message, self.ctx, self.prior = example()
        self.peer = self.ctx.admitted
        self.grant = self.ctx.grant
        self.retry = replace(self.ctx, prior=self.prior, seen=frozenset({"msg:earlier"}),
                             grant=replace(self.grant, calls_remaining=0))

    def check(self, expected, context, message=None):
        if expected not in ("WOULD_INVOKE", "WOULD_REPLAY"):
            self.assertIn(expected, self.errors)
        self.assertEqual(decide(self.message if message is None else message, trusted=context), expected)

    def test_matching_subject_new_call_then_fresh_message_and_no_double_charge(self):
        self.check("WOULD_INVOKE", self.ctx)
        self.check("WOULD_REPLAY", self.retry)
        self.check("RESOURCE_EXHAUSTED", replace(self.retry, prior=None))
        self.check("CONFLICT", self.retry, self.message | {"id": "msg:earlier"})

    def test_duplicate_sender_is_rejected_before_selecting_the_example(self):
        body = '{"sender_id":"principal:impostor",' + json.dumps(self.message)[1:]
        duplicate = '{"messages":{"invoke-request":' + body + '}}'
        with patch.object(Path, "read_text", return_value=duplicate):
            with self.assertRaisesRegex(ValueError, "duplicate WP-002 field"):
                example()

    def test_outer_ids_and_correlation_have_separate_limits(self):
        longest = {"id": "msg:" + "a" * 124, "correlation_id": "corr:" + "c" * 91}
        for ctx, expected in ((self.ctx, "WOULD_INVOKE"), (self.retry, "WOULD_REPLAY")):
            self.check(expected, ctx, self.message | longest)
            self.check(expected, ctx, self.message | {"id": "a1_-:X.0-y_"})
            for field, valid in longest.items():
                self.check("INVALID_ARGUMENT", ctx, self.message | {field: valid + "a"})
            for field in ("id", "correlation_id", "sender_id", "recipient_id", "domain_id"):
                for bad in ("x", ":a", "a:", "A:b", "a:b:c", "0:x", "a.b:c", "a:é", "a:b\n", None):
                    with self.subTest(field=field, bad=bad):
                        self.check("INVALID_ARGUMENT", ctx, self.message | {field: bad})

    def test_session_checks_all_prior_message_ids_and_enforces_its_bound(self):
        long_id = "msg:" + "a" * 124
        for ctx, expected in ((self.ctx, "WOULD_INVOKE"), (self.retry, "WOULD_REPLAY")):
            admitted = replace(ctx, seen=frozenset({long_id}))
            self.check(expected, admitted)
            self.check("CONFLICT", admitted, self.message | {"id": long_id})
            for bad in ("x", "a:b:c", long_id + "x", True):
                self.check("UNAVAILABLE", replace(ctx, seen=frozenset({long_id, bad})))
            self.check(expected, replace(ctx, seen=frozenset(f"msg:{n}" for n in range(15))))
            self.check("RESOURCE_EXHAUSTED", replace(ctx, seen=frozenset(f"msg:{n}" for n in range(16))))
            self.check("UNAVAILABLE", replace(ctx, seen=frozenset(f"msg:{n}" for n in range(17))))

    def test_body_limits_version_and_unknown_nonce(self):
        body = self.message["body"]
        for ctx in (self.ctx, self.retry):
            for key in ("invocation_id", "idempotency_key", "run_id", "grant_id", "instance_id", "capability_id"):
                for bad in ("", "x" * 97, "a/b", False):
                    self.check("INVALID_ARGUMENT", ctx, self.message | {"body": body | {key: bad}})
            for bad in ("1", "1.0-", "1.0.0.0", "1.0-" + "x" * 61, "１.０", None):
                self.check("INVALID_ARGUMENT", ctx, self.message | {"body": body | {"capability_version": bad}})
            self.check("INVALID_ARGUMENT", ctx, self.message | {"nonce": "n"})
            self.check("INVALID_ARGUMENT", ctx, self.message | {"body": body | {"nonce": "n"}})
        ids = {"invocation_id": "a" * 96, "idempotency_key": "b" * 96}
        valid = self.message | {"body": body | ids}
        self.check("WOULD_INVOKE", self.ctx, valid)
        prior = replace(self.prior, invocation=ids["invocation_id"], key=ids["idempotency_key"])
        self.check("WOULD_REPLAY", replace(self.retry, prior=prior), valid)

    def test_matching_claim_grant_and_receipt_cannot_expand_the_mock_target(self):
        for field, key, value in (("provider", "recipient_id", "principal:other"),
                                  ("instance", "instance_id", "instance:other"),
                                  ("capability", "capability_id", "cap:other"),
                                  ("version", "capability_version", "2.0.0"),
                                  ("version", "capability_version", "1.0-" + "a" * 60)):
            update = {key: value}
            if field != "provider":
                update = {"body": self.message["body"] | update}
            changed = replace(self.grant.scope, **{field: value})
            for ctx in (self.ctx, self.retry):
                grant = replace(ctx.grant, scope=changed)
                prior = replace(ctx.prior, scope=changed) if ctx.prior else None
                self.check("UNSUPPORTED", replace(ctx, grant=grant, prior=prior), self.message | update)

    def test_self_asserted_identity_or_authority_never_fills_missing_evidence(self):
        for field in ("admitted", "writer"):
            self.check("UNAUTHENTICATED", replace(self.ctx, **{field: None}))
        self.check("PERMISSION_DENIED", replace(self.retry, grant=None))
        for key in ("uid", "application_id", "grant", "writer", "is_verified"):
            self.check("INVALID_ARGUMENT", self.ctx, self.message | {key: True})
            body = self.message["body"] | {key: True}
            self.check("INVALID_ARGUMENT", self.ctx, self.message | {"body": body})

    def test_handoff_exec_restart_or_different_channel_invalidates_session(self):
        for name, value in (("process", "process:child"), ("process", "process:exec"),
                            ("uid", 1002), ("boot", "boot:new"), ("service", "daemon:new"),
                            ("session", "session:new")):
            with self.subTest(change=name, value=value):
                writer = replace(self.peer, **{name: value})
                for context in (self.ctx, self.retry):
                    self.check("UNAUTHENTICATED", replace(context, writer=writer))

    def test_reconnect_only_after_fresh_admission_with_current_authority(self):
        fresh = replace(self.peer, process="process:new", session="session:new",
                        boot="boot:new", service="daemon:new")
        reconnect = replace(self.retry, admitted=fresh, writer=fresh, seen=frozenset())
        self.check("UNAVAILABLE", replace(reconnect, current=False))
        self.check("WOULD_REPLAY", reconnect, self.message | {"id": "msg:reconnected"})

    def test_new_admission_under_same_uid_cannot_inherit_another_subjects_grant(self):
        for name in vars(self.peer.subject):
            with self.subTest(field=name):
                subject = replace(self.peer.subject, **{name: "other:identity"})
                other = replace(self.peer, subject=subject)
                self.check("UNAUTHENTICATED", replace(self.ctx, writer=other))
                admitted = replace(self.retry, admitted=other, writer=other)
                self.check("PERMISSION_DENIED", admitted)

    def test_reinstall_cannot_rebind_an_old_receipt_even_with_new_authorization(self):
        subject = replace(self.peer.subject, deployment="deploy:new")
        peer = replace(self.peer, subject=subject, session="session:new")
        scope = replace(self.grant.scope, subject=subject, grant="grant:new")
        grant = replace(self.grant, scope=scope)
        context = replace(self.retry, admitted=peer, writer=peer, grant=grant)
        updated = self.message | {"body": self.message["body"] | {"grant_id": "grant:new"}}
        self.check("CONFLICT", context, updated)

    def test_current_grant_and_attenuation_precede_receipt_lookup(self):
        for context in (self.ctx, self.retry):
            for update, reason in [({"revoked": True}, "REVOKED"),
                                   ({"may_invoke": False}, "PERMISSION_DENIED"),
                                   ({"expires": context.now}, "EXPIRED"),
                                   ({"not_before": context.now + 1}, "EXPIRED")]:
                grant = replace(context.grant, **update)
                self.check(reason, replace(context, grant=grant))
            self.check("STALE_EPOCH", replace(context, epoch=2))
            self.check("STALE_EPOCH", replace(context, term=2))
            self.check("PERMISSION_DENIED", replace(context, run_task="task:other"))
        narrowed = replace(self.retry.grant, may_read_receipt=False)
        self.check("PERMISSION_DENIED", replace(self.retry, grant=narrowed))
        revoked = replace(self.retry.grant, revoked=True)
        self.check("REVOKED", replace(self.retry, grant=revoked, prior=replace(self.prior, key="other")))

    def test_scope_and_receipt_binding_are_exact(self):
        for key in ("domain_id", "sender_id", "recipient_id"):
            self.check("PERMISSION_DENIED", self.retry, self.message | {key: "other:id"})
        body = self.message["body"]
        for key in ("grant_id", "run_id", "instance_id", "capability_id"):
            self.check("PERMISSION_DENIED", self.retry, self.message | {"body": body | {key: "other"}})
        self.check("PERMISSION_DENIED", self.retry, self.message | {"body": body | {"capability_version": "2.0"}})
        for key in ("invocation_id", "idempotency_key"):
            self.check("CONFLICT", self.retry, self.message | {"body": body | {key: "other"}})
        self.check("CONFLICT", replace(self.retry, prior=replace(self.prior, unit="other")))
        self.check("INVALID_ARGUMENT", self.ctx, self.message | {"body": body | {"arguments": {}}})

    def test_transport_time_never_sets_grant_time(self):
        for stamp in ("22:13:30Z", "22:14:02Z"):
            self.check("WOULD_INVOKE", self.ctx, self.message | {"sent_at": "2023-11-14T" + stamp})
        for stamp in ("22:13:29Z", "22:14:03Z"):
            self.check("INVALID_ARGUMENT", self.retry, self.message | {"sent_at": "2023-11-14T" + stamp})
        expired = replace(self.grant, expires=self.ctx.now)
        self.check("EXPIRED", replace(self.ctx, grant=expired),
                   self.message | {"sent_at": "2023-11-14T22:13:59Z"})

    def test_legacy_or_ambiguous_receipt_has_no_application_authority(self):
        for invalid in (None, replace(self.prior.scope, term=True), replace(self.prior.scope, epoch=1.0)):
            self.check("CONFLICT", replace(self.retry, prior=replace(self.prior, scope=invalid)))

    def test_malformed_context_fails_closed(self):
        for context in (replace(self.ctx, current=1), replace(self.ctx, now=True),
                        replace(self.ctx, seen=None)):
            self.check("UNAVAILABLE", context)
        for uid in (True, 0, 2**32 - 1):
            peer = replace(self.peer, uid=uid)
            self.check("UNAUTHENTICATED", replace(self.ctx, admitted=peer, writer=peer))
        self.check("STALE_EPOCH", replace(self.ctx, term=True))
        self.check("RESOURCE_EXHAUSTED", replace(self.ctx, grant=replace(self.grant, calls_remaining=True)))
