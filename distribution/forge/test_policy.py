"""Synthetic fixtures only. / 仅使用合成样本。"""
from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from distribution.constellation.machines import MEMORY
from distribution.forge import policy


class PolicyTests(unittest.TestCase):
    def running(self):
        session = policy.Session()
        self.assertIsNone(session.start())
        return session

    def awaiting(self):
        session = self.running()
        self.assertEqual(session.decide(100, 19, "LOW"), "SHOW 1 LOW")
        return session

    def blocked(self, session):
        # Retry the next otherwise valid step first, before another call can close it.
        # 先重试原本应成功的一步，避免其他调用掩盖错误。
        with self.assertRaises(ValueError):
            session.decide(100, 19, "LOW")
        with self.assertRaises(ValueError):
            session.start()

    def test_select_exact_instances_independent_of_provider_order(self):
        pins = policy.ROUTE
        self.assertEqual([(p.endpoint, p.role, p.capability) for p in pins], [
            ("desktop", "desktop", "REQUEST@1"), ("edge", "collector", "READ@1"),
            ("server", "server", "SAMPLE/route-standard@1"), ("micro", "indicator", "SHOW@1"),
        ])
        other = pins[2]._replace(endpoint="other")
        self.assertEqual(policy.select((other,) + pins[::-1]), pins)
        for i, pin in enumerate(pins):
            remaining = pins[:i] + pins[i + 1:]
            for field in pin._fields:
                changed = pin._replace(**{field: getattr(pin, field) + "-other"})
                with self.subTest(pin=pin, field=field), self.assertRaisesRegex(ValueError, "NO_MATCH"):
                    policy.Session(services=remaining + (changed,)).start()
            with self.assertRaisesRegex(ValueError, "NO_MATCH"):
                policy.Session(services=remaining).start()

    def test_malformed_or_ambiguous_inventory_cannot_authorize(self):
        pins = policy.ROUTE
        decoys = tuple(pins[0]._replace(endpoint=str(i)) for i in range(5))
        for services in (None, list(pins), (), pins + decoys, pins + (pins[0],),
                         pins + (pins[2]._replace(target="other"),),
                         pins + (pins[3]._replace(role=None),), pins + (tuple(pins[1]),)):
            session = policy.Session(services=services)
            with self.assertRaisesRegex(ValueError, "NO_MATCH"):
                session.start()
            with self.assertRaisesRegex(ValueError, "OUT_OF_ORDER"):
                session.start()

    def test_preflight_requires_every_permission_and_current_scope(self):
        for field, wrong in (("requester", "server"), ("domain", "other"), ("task", 2),
                             ("epoch", 0), ("term", 2), ("read_memory", False),
                             ("sample_to_server", False), ("result_to_desktop", False),
                             ("status_to_micro", False), ("status_to_micro", 1), ("task", True),
                             ("reports", True), ("epoch", 1.0)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "DENIED"):
                policy.Session(policy=policy.LAB._replace(**{field: wrong})).start()
        for invalid in (None, tuple(policy.LAB), "allow"):
            with self.assertRaisesRegex(ValueError, "DENIED"):
                policy.Session(policy=invalid).start()
        for amount in (0, -1, 2):
            with self.assertRaisesRegex(ValueError, "BUDGET"):
                policy.Session(policy=policy.Policy(reports=amount)).start()

    def test_guest_bound_threshold_and_minimum_disclosure(self):
        self.assertEqual(policy.MAX_KIB, MEMORY * 1024)
        for total, available, status in ((1, 0, "LOW"), (100, 19, "LOW"), (100, 20, "NORMAL"),
                                         (101, 20, "LOW"), (101, 21, "NORMAL"),
                                         (786432, 157286, "LOW"), (786432, 157287, "NORMAL"),
                                         (786432, 786432, "NORMAL")):
            with self.subTest(total=total, available=available):
                session = self.running()
                self.assertEqual(session.decide(total, available, status), "SHOW 1 " + status)
                ack = "ACK 1 " + status
                receipt = session.confirm(ack)
                self.assertIs(type(receipt["task"]), int)
                self.assertEqual(json.loads(json.dumps(receipt)), {"task": 1, "status": status, "ack": ack})
                with self.assertRaises(ValueError):
                    session.confirm(ack)
                self.blocked(session)

    def test_invalid_samples_consume_the_only_attempt(self):
        for sample in ((0, 0), (-1, 0), (1, -1), (1, 2), (786433, 0), (2**64, 1),
                       (True, 0), (5, True), ("1", 0), (1, 0.0), (None, None)):
            session = self.running()
            with self.subTest(sample=sample), self.assertRaisesRegex(ValueError, "INVALID_SAMPLE"):
                session.decide(*sample, "LOW")
            self.blocked(session)

    def test_unknown_or_inconsistent_result_never_yields_command(self):
        for status in ("NORMAL", "UNKNOWN", "low", "LOW ", "LOW\nSTOP", None, b"LOW"):
            session = self.running()
            with self.assertRaisesRegex(ValueError, "INVALID_RESULT"):
                session.decide(100, 19, status)
            self.blocked(session)

    def test_exact_ack_only_without_repair_or_second_chance(self):
        for ack in ("", "ACK 1 NORMAL", "ACK 2 LOW", "ACK 01 LOW", "ACK 1 low", "ACK 1 LOW\n",
                    "ACK 1 LOW\0", "ACK 1 LOW 19", "ACK 1 LOW\nACK 1 LOW", b"ACK 1 LOW", None):
            session = self.awaiting()
            with self.assertRaisesRegex(ValueError, "UNCONFIRMED"):
                session.confirm(ack)
            with self.assertRaises(ValueError):
                session.confirm("ACK 1 LOW")

    def test_early_and_repeated_calls_burn_the_session(self):
        for build, action, args in ((policy.Session, "decide", (1, 0, "LOW")),
                                    (policy.Session, "confirm", ("ACK 1 LOW",)),
                                    (self.running, "start", ()),
                                    (self.running, "confirm", ("ACK 1 LOW",)),
                                    (self.awaiting, "decide", (100, 19, "LOW")),
                                    (self.awaiting, "decide", (100, 20, "NORMAL"))):
            session = build()
            with self.assertRaisesRegex(ValueError, "OUT_OF_ORDER"):
                getattr(session, action)(*args)
            if build == self.awaiting:
                with self.assertRaises(ValueError):
                    session.confirm("ACK 1 LOW")
            elif build == policy.Session:
                with self.assertRaises(ValueError):
                    session.start()
            else:
                self.blocked(session)

    def test_revoke_or_abort_before_each_step_including_late_ack(self):
        for build, action, args in ((policy.Session, "start", ()),
                                    (self.running, "decide", (100, 19, "LOW")),
                                    (self.awaiting, "confirm", ("ACK 1 LOW",))):
            session = build()
            session.revoke()
            with self.assertRaisesRegex(ValueError, "REVOKED"):
                getattr(session, action)(*args)
            with self.assertRaises(ValueError):
                getattr(session, action)(*args)
            session = build()
            session.abort()
            with self.assertRaises(ValueError):
                getattr(session, action)(*args)
            with self.assertRaises(ValueError):
                session.start()

    def test_one_deadline_survives_each_stage(self):
        for build, action, args in ((policy.Session, "start", ()),
                                    (self.running, "decide", (100, 19, "LOW")),
                                    (self.awaiting, "confirm", ("ACK 1 LOW",))):
            with patch.object(policy.time, "monotonic_ns", return_value=0) as clock:
                session = build()
                clock.return_value = 240_000_000_000
                with self.assertRaisesRegex(ValueError, "EXPIRED"):
                    getattr(session, action)(*args)
                clock.return_value = 0
                with self.assertRaises(ValueError):
                    getattr(session, action)(*args)

    def test_duplicate_delivery_can_issue_only_one_command(self):
        session = self.running()

        def deliver(_):
            try:
                return session.decide(100, 19, "LOW")
            except ValueError:
                return "blocked"

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertCountEqual(workers.map(deliver, range(2)), ["SHOW 1 LOW", "blocked"])
        with self.assertRaises(ValueError):
            session.confirm("ACK 1 LOW")

    def test_session_credit_cannot_be_copied(self):
        for build in (policy.Session, self.running, self.awaiting):
            for duplicate in (copy, deepcopy):
                with self.assertRaisesRegex(ValueError, "TRANSIENT_SESSION"):
                    duplicate(build())

    def test_proof_accepts_no_cli_authority_or_samples(self):
        command = [sys.executable, "-B", "-m", "distribution.forge.policy"]
        root = Path(__file__).resolve().parents[2]
        proof = subprocess.run(command, cwd=root, capture_output=True, timeout=10, check=True)
        self.assertEqual(json.loads(proof.stdout), {
            "simulation_only": True, "route": [item._asdict() for item in policy.ROUTE],
            "command": "SHOW 1 NORMAL", "receipt": {"task": 1, "status": "NORMAL", "ack": "ACK 1 NORMAL"},
        })
        invalid = subprocess.run([*command, "--allow"], cwd=root, capture_output=True, timeout=10)
        self.assertEqual((invalid.returncode, invalid.stdout, invalid.stderr), (2, b"", b""))
