"""Persisted package history and bounded recovery. / 应用历史与恢复边界。"""
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase
from unittest.mock import Mock

from sdk.apps.paos_app import build
from . import package_service as service, package_store as store, agent_store, domain_service


class History(TestCase):
    def setUp(self):
        self.host = Mock()
        self.host.domain = domain_service.new_state()
        self.host.state = self.host.domain["base"]
        self.host.state["files"]["note"] = dict(version=1, text="test")
        self.host.core.app_read.side_effect = lambda n, pin, cap, read: read()
        self.apps = service.Packages(self.host)
        raw = build("org.demo.double", 1, "file.inspect", "value 2 *")
        self.pin = sha256(raw).hexdigest()
        self.registry = self.apps.data["registry"]
        store.install(self.registry, raw, self.pin)
        self.req = dict(op="pkg.run", pin=self.pin, id="org.demo.double", name="note")

    def test_receipt_substitution(self):
        self.assertEqual(self.apps.command(self.req)["data"]["result"], 8)
        for removed in (False, True):
            if removed:
                store.remove(self.registry, "org.demo.double", self.pin)
            domain_service.validate(self.host.domain)
            for key, value in (("pin", "0"*64), ("result", 333), ("reading", 7)):
                bad = deepcopy(self.host.domain)
                bad["packages"]["history"][0][key] = value
                with self.assertRaises(ValueError):
                    domain_service.validate(bad)

    def test_window_and_history_limit(self):
        for n in range(1, 129):
            self.assertEqual(self.apps.command(self.req)["data"]["n"], n)
        self.assertFalse(self.apps.command(self.req)["ok"])
        self.assertEqual(self.host.core.app_read.call_count, 128)
        self.assertEqual(len(self.apps.command(dict(op="pkg.history"))["data"]), 16)
        self.assertEqual(self.apps.command(dict(op="pkg.history", n=1))["data"]["result"], 8)
        for n in (0, -1, True, 129):
            self.assertFalse(self.apps.command(dict(op="pkg.history", n=n))["ok"])
        domain_service.validate(self.host.domain)
        self.assertLess(len(agent_store._encode(self.host.domain)), agent_store.MAX_BYTES)

    def test_abandon_mixed_or_oversized_transfer(self):
        for bad in ("zz", "0", "00"*49):
            self.apps.command(dict(op="pkg.begin", pin=self.pin))
            self.assertFalse(self.apps.command(dict(op="pkg.chunk", hex=bad))["ok"])
            self.assertIsNone(self.apps.pending)
        self.apps.command(dict(op="pkg.begin", pin=self.pin))
        for _ in range(26):
            self.assertTrue(self.apps.command(dict(op="pkg.chunk", hex="00"*48))["ok"])
        self.assertFalse(self.apps.command(dict(op="pkg.chunk", hex="00"*48))["ok"])
        self.assertFalse(self.apps.command(dict(op="pkg.commit"))["ok"])
        self.host._save.assert_not_called()
