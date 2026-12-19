"""Synthetic serial events and a manual clock. / 合成串口事件与手动时钟。"""
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
import unittest

from distribution.forge import catalog, policy
from distribution.mesh.discovery import Registry, SLOTS


FRAMES = {"edge": "READY EDGE", "server-a": "READY SERVER", "server-b": "READY SERVER",
          "micro": "READY MICRO"}


class Alias(str):
    pass


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.registry = Registry(clock=lambda: self.now)

    def test_slots_are_immutable_and_agree_with_forge(self):
        self.assertEqual(set(SLOTS), set(FRAMES))
        services = {service.endpoint: service for service in policy.ROUTE}
        for peer, slot in SLOTS.items():
            service = services["server" if peer.startswith("server-") else peer]
            plan = catalog.resolve(slot.profile, service.target, service.role, "none")
            self.assertEqual((slot.role, slot.capability, slot.greeting),
                             (plan["role"], service.capability, FRAMES[peer]))
        with self.assertRaises(TypeError):
            SLOTS["server-a"] = SLOTS["micro"]
        with self.assertRaises(AttributeError):
            SLOTS["micro"].role = "server"

    def test_all_arrival_orders_and_missing_slots(self):
        for order in permutations(FRAMES):
            with self.subTest(order=order):
                registry = Registry()
                self.assertEqual(registry.ready(), ())
                for index, peer in enumerate(order):
                    with self.assertRaises(ValueError):
                        registry.require(peer)
                    self.assertIsNone(registry.observe(peer, FRAMES[peer]))
                    self.assertIsNone(registry.require(peer))
                    self.assertEqual(registry.ready(), tuple(sorted(order[:index + 1])))

    def test_only_the_channel_selects_the_server(self):
        self.registry.observe("server-b", "READY SERVER")
        self.assertEqual(self.registry.ready(), ("server-b",))
        with self.assertRaises(ValueError):
            self.registry.require("server-a")
        for peer, expected in FRAMES.items():
            for frame in set(FRAMES.values()) - {expected}:
                with self.subTest(peer=peer, frame=frame), self.assertRaises(ValueError):
                    Registry().observe(peer, frame)

    def test_slot_inputs_are_exact_and_bounded(self):
        self.registry.observe("edge", "READY EDGE")
        for bad in (None, [], {}, True, 0, b"edge", Alias("edge"), "EDGE", "", "edge\n",
                    "edge ", "server", "server-c", "desktop", "micro\0", "e" * 65536):
            with self.assertRaisesRegex(ValueError, "^UNKNOWN_SLOT$"):
                self.registry.observe(bad, "READY SERVER")
            with self.assertRaisesRegex(ValueError, "^UNKNOWN_SLOT$"):
                self.registry.require(bad)
            with self.assertRaisesRegex(ValueError, "^UNKNOWN_SLOT$"):
                self.registry.revoke(bad)
        self.assertEqual(self.registry.ready(), ("edge",))

    def test_reject_unframed_bytes_control_characters_and_guest_claims(self):
        for bad in (None, False, [], 1, b"READY SERVER", Alias("READY SERVER"), "",
                    "ready server", " READY SERVER", "READY SERVER ", "READY\tSERVER",
                    "READY SERVER\r", "READY SERVER\n", "READY SERVER\0",
                    "READY SERVER\nREADY EDGE", "READY S\u0415RVER", "READY SERVER-A",
                    "READY SERVER full", "READY SERVER SAMPLE/route-standard@1", "x" * 65536):
            with self.assertRaisesRegex(ValueError, "^INVALID_GREETING$"):
                self.registry.observe("server-a", bad)
            self.assertEqual(self.registry.ready(), ())

    def test_per_slot_expiry_including_exact_deadline_and_no_replay(self):
        self.registry.observe("edge", "READY EDGE")
        self.now = 5.25
        self.registry.observe("micro", "READY MICRO")
        self.now = 239.99
        self.assertIsNone(self.registry.require("edge"))
        with self.assertRaises(ValueError):
            self.registry.observe("edge", "READY EDGE")
        self.now = 240
        with self.assertRaises(ValueError):
            self.registry.require("edge")
        self.assertEqual(self.registry.ready(), ("micro",))
        with self.assertRaises(ValueError):
            self.registry.observe("edge", "READY EDGE")
        self.now = 245.25
        self.assertEqual(self.registry.ready(), ())
        with self.assertRaises(ValueError):
            self.registry.require("micro")

    def test_revoking_before_or_after_observation_is_terminal_and_local(self):
        for observed in (True, False):
            registry = Registry()
            registry.observe("server-b", "READY SERVER")
            if observed:
                registry.observe("server-a", "READY SERVER")
            for _ in range(2):
                self.assertIsNone(registry.revoke("server-a"))
                with self.assertRaises(ValueError):
                    registry.observe("server-a", "READY SERVER")
                with self.assertRaises(ValueError):
                    registry.require("server-a")
                self.assertEqual(registry.ready(), ("server-b",))

    def test_bad_clock_or_rollback_cannot_revive_stale_slots(self):
        with self.assertRaises(ValueError):
            Registry(clock=None)
        self.registry.observe("edge", "READY EDGE")
        self.now = 240
        self.assertEqual(self.registry.ready(), ())
        for reading in (10, -1, True, None, "240", 2**53, float("inf"), float("nan")):
            self.now = reading
            with self.assertRaisesRegex(ValueError, "^INVALID_CLOCK$"):
                self.registry.require("edge")
            with self.assertRaisesRegex(ValueError, "^INVALID_CLOCK$"):
                self.registry.observe("micro", "READY MICRO")
        self.now = 241
        self.assertEqual(self.registry.ready(), ())

    def test_concurrent_duplicate_is_accepted_once(self):
        def observe(_):
            try:
                return self.registry.observe("edge", "READY EDGE")
            except ValueError as error:
                return str(error)

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(observe, range(2)), [None, "SLOT_ALREADY_USED"])

    def test_demo_is_synthetic_and_rejects_cli_labels(self):
        command = [sys.executable, "-B", "-m", "distribution.mesh.discovery"]
        root = Path(__file__).resolve().parents[2]
        demo = subprocess.run(command, cwd=root, capture_output=True, timeout=10, check=True)
        report = json.loads(demo.stdout)
        self.assertIs(report["simulation_only"], True)
        self.assertEqual(report["observed"], ["edge", "micro", "server-a", "server-b"])
        self.assertEqual(report["after_revocation"], ["edge", "micro", "server-b"])
        self.assertEqual(report["slots"]["server-a"]["profile"], "full")
        denied = subprocess.run([*command, "server-a"], cwd=root, capture_output=True, timeout=10)
        self.assertEqual((denied.returncode, denied.stdout, denied.stderr), (2, b"", b""))
