"""Serial ADR-030 exercises with independent, fictional per-message evidence."""

from dataclasses import replace
import unittest

from tools.app_identity.__main__ import example_request, observations
from tools.app_identity.model import REQUEST_LIMIT, Trace


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.message = example_request()
        self.peer, self.first, prior = observations()
        self.retry = replace(self.first, prior=prior, grant=replace(self.first.grant, calls_remaining=0))
        self.next_peer = replace(self.peer, session="session:two")
        self.trace = Trace()

    def send(self, name, writers, authority):
        return self.trace.receive(self.message | {"id": f"msg:{name}"}, writers=writers, authority=authority)

    def test_admission_is_separate_and_messages_cannot_supply_it(self):
        self.assertFalse(self.trace.admit(peer=self.peer, approved=1))
        self.assertFalse(self.trace.admit(peer=None, approved=True))
        self.assertEqual(self.send("before", (self.peer,), self.first), "UNAUTHENTICATED")
        self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
        forged = self.message | {"writers": [vars(self.peer)], "approved": True}
        self.assertEqual(self.trace.receive(forged, writers=(), authority=self.first), "UNAUTHENTICATED")
        self.assertEqual(self.send("after", (self.peer,), self.first), "UNAUTHENTICATED")

    def test_inheritance_mixed_writers_and_lost_evidence_permanently_close(self):
        child = replace(self.peer, process="process:child")
        other = replace(self.peer, subject=replace(self.peer.subject, application="app:other"))
        for writers in ((child,), (other,), (self.peer, child, self.peer),
                        (self.peer, None), (), (replace(self.peer, boot="boot:new"),),
                        (replace(self.peer, service="daemon:new"),)):
            with self.subTest(writers=writers):
                self.trace = Trace()
                self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
                self.assertEqual(self.send("first", (self.peer, self.peer), self.first), "WOULD_INVOKE")
                self.assertEqual(self.send("transfer", writers, self.retry), "UNAUTHENTICATED")
                self.assertEqual(self.send("back", (self.peer,), self.retry), "UNAUTHENTICATED")
                self.assertFalse(self.trace.admit(peer=self.peer, approved=True))
                self.assertFalse(self.trace.admit(peer=self.next_peer, approved=False))
                self.assertEqual(self.send("new", (self.next_peer,), self.retry), "UNAUTHENTICATED")
                self.assertTrue(self.trace.admit(peer=self.next_peer, approved=True))
                self.assertEqual(self.send("fresh", (self.next_peer,), self.retry), "WOULD_REPLAY")

    def test_duplicate_message_differs_from_receipt_retry_even_after_denial(self):
        for first, result in ((self.first, "WOULD_INVOKE"),
                              (replace(self.first, grant=None), "PERMISSION_DENIED")):
            with self.subTest(first=result):
                self.trace = Trace()
                self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
                self.assertEqual(self.send("one", (self.peer,), first), result)
                self.assertFalse(self.trace.admit(peer=self.peer, approved=True))
                self.assertEqual(self.send("one", (self.peer,), self.retry), "CONFLICT")
                self.assertEqual(self.send("other", (self.peer,), self.retry), "UNAUTHENTICATED")

    def test_revoked_receipt_stays_unreadable_across_reconnect_with_stale_grant(self):
        self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
        self.assertEqual(self.send("retry", (self.peer,), self.retry), "WOULD_REPLAY")
        narrowed = replace(self.retry, grant=replace(self.retry.grant, may_read_receipt=False))
        self.assertEqual(self.send("narrow", (self.peer,), narrowed), "PERMISSION_DENIED")
        revoked = replace(self.retry, grant=replace(self.retry.grant, revoked=True))
        self.assertEqual(self.send("revoked", (self.peer,), revoked), "REVOKED")
        self.assertEqual(self.send("stale", (self.peer,), self.retry), "UNAUTHENTICATED")
        self.assertTrue(self.trace.admit(peer=self.next_peer, approved=True))
        self.assertEqual(self.send("old-grant", (self.next_peer,), self.retry), "REVOKED")

    def test_loss_of_current_authority_requires_readmission(self):
        self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
        self.assertEqual(self.send("unknown", (self.peer,), replace(self.first, current=False)), "UNAVAILABLE")
        self.assertEqual(self.send("back", (self.peer,), self.first), "UNAUTHENTICATED")

    def test_rejected_frame_cannot_mask_expiry_or_stale_generation(self):
        stale_frame = self.message | {"sent_at": "2023-10-01T00:00:00Z"}
        expired = replace(self.first, grant=replace(self.first.grant, expires=self.first.now))
        for name, authority in (("expiry", expired), ("epoch", replace(self.first, epoch=2)),
                                ("term", replace(self.first, term=2))):
            with self.subTest(name=name):
                self.trace = Trace()
                self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
                # The transport error takes precedence without preserving the admission.
                self.assertEqual(self.trace.receive(stale_frame, writers=(self.peer,), authority=authority),
                                 "INVALID_ARGUMENT")
                self.assertEqual(self.send("new", (self.peer,), self.first), "UNAUTHENTICATED")
                self.assertFalse(self.trace.admit(peer=self.peer, approved=True))
                self.assertTrue(self.trace.admit(peer=self.next_peer, approved=True))
                self.assertEqual(self.send("retry", (self.next_peer,), self.retry), "WOULD_REPLAY")

    def test_stale_frame_alone_consumes_its_id_without_retiring_the_session(self):
        self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
        stale_frame = self.message | {"sent_at": "2023-10-01T00:00:00Z"}
        self.assertEqual(self.trace.receive(stale_frame, writers=(self.peer,), authority=self.first),
                         "INVALID_ARGUMENT")
        self.assertEqual(self.send("new", (self.peer,), self.first), "WOULD_INVOKE")
        self.assertEqual(self.trace.receive(self.message, writers=(self.peer,), authority=self.retry),
                         "CONFLICT")

    def test_handoff_cannot_hide_revocation_or_disclose_grant_state(self):
        self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
        revoked = replace(self.retry, grant=replace(self.retry.grant, revoked=True))
        child = replace(self.peer, process="process:child")
        self.assertEqual(self.send("handoff", (child,), revoked), "UNAUTHENTICATED")
        self.assertTrue(self.trace.admit(peer=self.next_peer, approved=True))
        self.assertEqual(self.send("retry", (self.next_peer,), self.retry), "REVOKED")

    def test_request_limit_and_trace_budget_do_not_evict_retired_sessions(self):
        self.assertTrue(self.trace.admit(peer=self.peer, approved=True))
        for n in range(REQUEST_LIMIT):
            self.assertEqual(self.send(str(n), (self.peer,), self.retry), "WOULD_REPLAY")
        self.assertEqual(self.send("extra", (self.peer,), self.retry), "UNAUTHENTICATED")
        for n in range(1, Trace.MAX_SESSIONS):
            peer = replace(self.peer, session=f"session:trial-{n}")
            self.assertTrue(self.trace.admit(peer=peer, approved=True))
            self.trace.close()
            self.assertFalse(self.trace.admit(peer=self.peer, approved=True))
        self.assertFalse(self.trace.admit(peer=self.next_peer, approved=True))
