"""Host-only memory scheduling checks. / 仅在宿主验证内存调度。"""

from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
import pickle
import unittest
from unittest.mock import patch

from distribution.forge import policy
from distribution.mesh import schedule as m

A, B = "server-a", "server-b"
OFFERS = {A: (786432, 30000), B: (64000, 20000)}


class Alias(str):
    pass


def services(**changes):
    a, b = m.SERVICES
    return a._replace(**changes), b


def running():
    session = m.Session()
    peer = session.reserve(OFFERS)
    session.dispatch(peer, OFFERS)
    return session


class SelectionTests(unittest.TestCase):
    def test_matches_forge_and_guest_limits(self):
        self.assertEqual(m.PEERS, (A, B))
        self.assertEqual(m.CAPABILITY, policy.ROUTE[2].capability)
        self.assertEqual(m.MAX_KIB, 768 * 1024)
        self.assertEqual(m.choose({B: (8192, 8192)}), B)
        self.assertEqual(m.choose({A: (786432, 786432)}), A)
        self.assertEqual(m.choose({A: (1, 0), B: (8192, 8192)}), B)
        for available in (0, 4096, 8191):
            with self.assertRaisesRegex(ValueError, "NO_MATCH"):
                m.choose({A: (786432, available)})

    def test_rank_absolute_available_then_peer_not_total_or_fraction(self):
        for available, chosen, reason in (
            (20001, A, "AVAILABLE_KIB"), (20000, A, "PEER_ID"),
            (19999, B, "AVAILABLE_KIB"), (8191, B, "ONLY_ELIGIBLE"),
        ):
            offers = {A: (786432, available), B: (64000, 20000)}
            for sample in (offers, dict(reversed(offers.items()))):
                with self.subTest(sample=sample):
                    self.assertEqual(m.choose(sample), chosen)
                    session = m.Session(services=m.SERVICES[::-1])
                    self.assertEqual(session.reserve(sample), chosen)
                    self.assertEqual(session.audit().reason, reason)
                    self.assertEqual(session.audit().revision, "mesh-memory-v1")
                    self.assertEqual(tuple(c.peer for c in session.audit().candidates), (A, B))

    def test_reject_entire_malformed_offer_set(self):
        invalid = [None, (), [], {}, {A: OFFERS[A], B: OFFERS[B], "edge": (9000, 9000)},
                   {Alias(A): OFFERS[A]}, {"other": OFFERS[A]}, {1: OFFERS[A]}]
        invalid.extend({A: sample, B: OFFERS[B]} for sample in (
            None, [], [8192, 8192], (), (8192,), (8192, 8192, 1), (0, 0), (1, -1),
            (786433, 0), (2**64, 1), (1, 2), (True, 0), (1, True),
            (8192.0, 8192), (8192, 8192.0), ("8192", 8192),
        ))
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "INVALID_OFFER"):
                    m.choose(value)
                session = m.Session()
                with self.assertRaises(ValueError):
                    session.reserve(value)
                self.assertEqual(session.audit().state, "REJECTED")
                self.assertEqual(session.audit().candidates, ())
                with self.assertRaises(ValueError):
                    session.reserve(OFFERS)

    def test_restrict_service_before_ranking(self):
        cases = {
            "DENIED": (dict(execute=False), dict(transfer=False)),
            "PLACEMENT": (dict(location="local"), dict(location="cloud")),
            "UNSUPPORTED": (dict(profile="edge"), dict(capability="SAMPLE/route-standard@2"),
                            dict(listing=2), dict(dependency="optional"), dict(dependency="")),
            "RATING": (dict(current=False), dict(evidence="claim"), dict(standard="other"),
                       dict(score=33), dict(score=49), dict(score=51), dict(score=101)),
            "COST": (dict(expected=-1), dict(ceiling=1), dict(expected=1)),
            "QUOTA": (dict(quota=0), dict(quota=2)),
            "PRIORITY": (dict(priority=0), dict(priority=256)),
        }
        for reason, variants in cases.items():
            for changed in variants:
                with self.subTest(changed=changed):
                    session = m.Session(services=services(**changed))
                    self.assertEqual(session.reserve(OFFERS), B)
                    self.assertEqual(session.audit().candidates[0].reason, reason)
                    session = m.Session(services=services(**changed))
                    with self.assertRaisesRegex(ValueError, "NO_MATCH"):
                        session.reserve({A: OFFERS[A]})
                    self.assertEqual(session.audit().candidates[0].reason, reason)
                    self.assertEqual((session.audit().held, session.audit().dispatches), (0, 0))
                    self.assertIsNone(session.audit().candidates[0].service)

    def test_priority_and_qualified_score_changes(self):
        for score in (50, 66, 83, 100):
            self.assertEqual(m.Session(services=services(score=score)).reserve(OFFERS), A)
        session = m.Session(services=services(priority=2))
        self.assertEqual(session.reserve(OFFERS), B)
        self.assertEqual(session.audit().reason, "PRIORITY")
        session = m.Session(services=(m.SERVICES[1],))
        self.assertEqual(session.reserve(OFFERS), B)
        self.assertEqual(session.audit().candidates[0].reason, "DENIED")

    def test_grants_cannot_be_widened_or_coerced(self):
        for change in (dict(requester="edge"), dict(domain="other"), dict(task=2),
                       dict(epoch=True), dict(term=1.0), dict(read_memory=False),
                       dict(sample_to_server=False), dict(status_to_micro=False),
                       dict(result_to_desktop=False), dict(reports=True)):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "DENIED"):
                m.Session(policy=m.LAB._replace(**change)).reserve(OFFERS)
        for reports in (-1, 0, 2):
            with self.assertRaisesRegex(ValueError, "BUDGET"):
                m.Session(policy=m.LAB._replace(reports=reports)).reserve(OFFERS)
        for grants in (None, tuple(m.LAB), tuple.__new__(policy.Policy, ())):
            with self.assertRaisesRegex(ValueError, "DENIED"):
                m.Session(policy=grants).require("NEW")
        a, b = m.SERVICES
        for records in ((), None, [a, b], (a, a), (a, b, a), (m.Service("other"),),
                        (tuple(a),), (tuple.__new__(m.Service, ()),), services(score=50.0),
                        services(transfer=1), services(quota=True), services(ceiling=False),
                        services(listing=1.0), services(peer=Alias(A))):
            with self.subTest(records=records), self.assertRaisesRegex(ValueError, "DENIED"):
                m.Session(services=records).reserve(OFFERS)


class SessionTests(unittest.TestCase):
    def test_one_report_remains_settled(self):
        session = m.Session()
        for peer in (B, A):
            session.require("NEW", peer)
        self.assertEqual(session.reserve(OFFERS), A)
        self.assertEqual((session.audit().held, session.audit().dispatches), (1, 0))
        session.require("RESERVED")
        session.dispatch(A, dict(reversed(OFFERS.items())), services=m.SERVICES[::-1])
        session.require("DISPATCHED", A)
        session.require("DISPATCHED")
        self.assertEqual((session.audit().held, session.audit().dispatches), (1, 1))
        session.settle(A)
        receipt = session.audit()
        self.assertEqual((receipt.state, receipt.held, receipt.charge), ("SETTLED", 0, 0))
        self.assertEqual((receipt.invocation, receipt.selected, receipt.ceiling), (1, A, 0))
        for method, args in ((session.settle, (A,)), (session.reserve, (OFFERS,)),
                             (session.dispatch, (A, OFFERS)), (session.require, ("SETTLED",))):
            with self.assertRaises(ValueError):
                method(*args)
        session.abort()
        session.revoke()
        self.assertEqual(session.audit(), receipt)

    def test_choice_never_grants_dispatch(self):
        session = m.Session()
        with self.assertRaisesRegex(ValueError, "OUT_OF_ORDER"):
            session.dispatch(m.choose(OFFERS), OFFERS)
        with self.assertRaises(ValueError):
            session.reserve(OFFERS)
        self.assertEqual(session.audit().dispatches, 0)

    def test_dispatch_revalidates_changed_snapshot_even_when_same_winner(self):
        for change in (dict(epoch=2), dict(term=2), dict(reports=0), dict(sample_to_server=False)):
            with self.subTest(change=change):
                self.block_dispatch(policy=m.LAB._replace(**change))
        for change in (dict(execute=False), dict(transfer=False), dict(listing=2), dict(score=83),
                       dict(score=33), dict(current=False), dict(ceiling=1), dict(quota=0)):
            with self.subTest(change=change):
                self.block_dispatch(services=services(**change))
        self.block_dispatch(services=None)
        self.block_dispatch(policy=None)
        for peer in (B, Alias(A), "", None):
            self.block_dispatch(peer=peer)
        for offers in ({A: OFFERS[A]}, {**OFFERS, B: (64000, 31000)}, {**OFFERS, A: (786432, 30001)}):
            self.block_dispatch(offers=offers)

    def block_dispatch(self, *, peer=A, offers=OFFERS, **changes):
        session = m.Session()
        session.reserve(OFFERS)
        with self.assertRaises(ValueError):
            session.dispatch(peer, offers, **changes)
        self.assertEqual(session.audit().state, "REJECTED")
        self.assertEqual((session.audit().held, session.audit().dispatches), (0, 0))
        with self.assertRaises(ValueError):
            session.dispatch(A, OFFERS)

    def test_mutating_input_never_rewrites_reserved_decision(self):
        offers = OFFERS.copy()
        session = m.Session()
        session.reserve(offers)
        offers[A] = (786432, 1)
        self.assertEqual(session.audit().candidates[0].available_kib, 30000)
        with self.assertRaisesRegex(ValueError, "STALE"):
            session.dispatch(B, offers)

    def test_relay_checks_before_and_after_dispatch(self):
        for phase, peer in (("NEW", "edge"), ("NEW", Alias(A)), ("RESERVED", None),
                            (Alias("NEW"), None), ("SETTLED", None)):
            with self.assertRaises(ValueError):
                m.Session().require(phase, peer)
        with self.assertRaises(ValueError):
            m.Session(services=services(transfer=False)).require("NEW", A)
        with self.assertRaises(ValueError):
            m.Session(policy=m.LAB._replace(epoch=2)).require("NEW")
        for field, changed in (("_policy", m.LAB._replace(epoch=2)),
                               ("_services", services(current=False))):
            session = running()
            with patch.object(session, field, changed), self.assertRaises(ValueError):
                session.require("DISPATCHED")
            self.assert_unknown(session)

    def test_wrong_or_unconfirmed_receipt_never_releases_credit(self):
        for peer, cost in ((B, 0), (Alias(A), 0), (None, 0), (A, 1), (A, False), (A, 0.0)):
            session = running()
            with self.assertRaisesRegex(ValueError, "UNCONFIRMED"):
                session.settle(peer, charge=cost)
            self.assert_unknown(session)
        session = running()
        with self.assertRaises(ValueError):
            session.require("DISPATCHED", B)
        self.assert_unknown(session)

    def assert_unknown(self, session):
        record = session.audit()
        self.assertEqual((record.state, record.held, record.dispatches), ("UNKNOWN", 1, 1))
        self.assertIsNone(record.charge)
        for method, args in ((session.settle, (A,)), (session.reserve, (OFFERS,)),
                             (session.dispatch, (B, OFFERS)), (session.dispatch, (A, OFFERS))):
            with self.assertRaises(ValueError):
                method(*args)
        self.assertEqual(record, session.audit())

    def test_abort_and_revoke_close_every_open_phase(self):
        for stop in ("abort", "revoke"):
            for phase in ("NEW", "RESERVED", "DISPATCHED"):
                session = m.Session()
                if phase != "NEW":
                    session.reserve(OFFERS)
                if phase == "DISPATCHED":
                    session.dispatch(A, OFFERS)
                getattr(session, stop)()
                with self.assertRaises(ValueError):
                    session.require(phase)
                if phase == "DISPATCHED":
                    self.assert_unknown(session)
                else:
                    self.assertEqual((session.audit().state, session.audit().held), ("REJECTED", 0))
                    with self.assertRaises(ValueError):
                        session.dispatch(A, OFFERS)

    @patch.object(m.time, "monotonic_ns")
    def test_expiry_while_evaluating_offers_cannot_create_a_hold(self, clock):
        clock.side_effect = (0, 239_999_999_999, 240_000_000_000)
        session = m.Session()
        with self.assertRaisesRegex(ValueError, "EXPIRED"):
            session.reserve(OFFERS)
        record = session.audit()
        self.assertEqual((record.state, record.held, record.dispatches), ("REJECTED", 0, 0))

    @patch.object(m.time, "monotonic_ns")
    def test_half_open_lease_and_session_expiry(self, clock):
        second = 1_000_000_000
        clock.return_value = 0
        first, second_session, late, expired = (m.Session() for _ in range(4))
        first.reserve(OFFERS)
        second_session.reserve(OFFERS)
        clock.return_value = 60 * second - 1
        first.dispatch(A, OFFERS)
        clock.return_value += 1
        with self.assertRaisesRegex(ValueError, "EXPIRED"):
            second_session.dispatch(A, OFFERS)
        clock.return_value = 240 * second - 1
        first.settle(A)
        late.reserve(OFFERS)
        late.dispatch(A, OFFERS)
        clock.return_value += 1
        with self.assertRaisesRegex(ValueError, "EXPIRED"):
            late.settle(A)
        self.assert_unknown(late)
        with self.assertRaisesRegex(ValueError, "EXPIRED"):
            expired.reserve(OFFERS)

    def test_replays_close_session_and_cannot_copy_credit(self):
        for session in (m.Session(), running()):
            for duplicate in (copy, deepcopy, pickle.dumps):
                with self.assertRaisesRegex(ValueError, "TRANSIENT_SESSION"):
                    duplicate(session)
        session = m.Session()
        session.reserve(OFFERS)
        with self.assertRaises(ValueError):
            session.reserve(OFFERS)
        with self.assertRaises(ValueError):
            session.dispatch(A, OFFERS)

    def test_concurrent_dispatch_has_only_one_winner(self):
        session = m.Session()
        session.reserve(OFFERS)

        def send(_):
            try:
                session.dispatch(A, OFFERS)
                return 1
            except ValueError:
                return 0

        with ThreadPoolExecutor(max_workers=4) as workers:
            self.assertEqual(sum(workers.map(send, range(8))), 1)
        self.assert_unknown(session)


if __name__ == "__main__":
    unittest.main()
