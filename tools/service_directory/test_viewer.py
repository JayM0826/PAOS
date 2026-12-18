"""Independent fictional history display checks."""

from dataclasses import dataclass, replace
from types import SimpleNamespace
import unittest

from tools.service_directory import Client
from tools.service_directory.viewer import visible


@dataclass(frozen=True)
class Record:
    client: Client
    now: int = 100
    result: str = "SELECTED"
    configuration: str | None = "a-v1-fast"
    max_charge: int | None = 6000
    reason: str | None = "economy"
    cursor: str = "page:fixture"
    provider_identity: str = "hidden"
    extra: str = "internal/fixture"


class Forged:
    def __eq__(self, other):
        return True


class ViewerTests(unittest.TestCase):
    def test_projection(self):
        for client in (Client.BUILTIN, Client.THIRD_PARTY):
            for name, ceiling in (("a-v1-fast", 6000), ("a-v1-high", 9000)):
                record = Record(client, configuration=name, max_charge=ceiling)
                display = visible(record, client)
                self.assertEqual(display, {"result": "SELECTED", "configuration": name,
                                           "max_charge": ceiling, "reason": "economy"})
                display.clear()
                self.assertEqual(visible(record, client)["max_charge"], ceiling)

    def test_identity(self):
        a, b = Client.BUILTIN, Client.THIRD_PARTY
        for owner, viewer in ((a, b), (b, a), (a, None), (a, a.value), (a, Forged()),
                              (Forged(), a), (Client.PUBLISHER, Client.PUBLISHER)):
            self.assertRaises(PermissionError, visible, Record(owner), viewer)
        self.assertRaises(PermissionError, visible, Record(a))
        self.assertRaises(PermissionError, visible, None, a)

    def test_malformed(self):
        client = Client.BUILTIN
        for changes in (dict(result="page:fixture"), dict(configuration="internal/fixture"),
                        dict(reason="hidden"), dict(reason=Forged()), dict(max_charge=True),
                        dict(max_charge=6000.0), dict(max_charge=9000), dict(max_charge=2**80),
                        dict(result="NO_MATCH")):
            with self.subTest(changes=changes):
                self.assertRaisesRegex(PermissionError, "^history unavailable$",
                                       visible, replace(Record(client), **changes), client)

    def test_empty_choice_requires_explicit_nulls(self):
        client = Client.THIRD_PARTY
        record = SimpleNamespace(client=client, result="NO_MATCH", configuration=None,
                                 max_charge=None, reason=None)
        self.assertEqual(visible(record, client), {"result": "NO_MATCH", "configuration": None,
                                                   "max_charge": None, "reason": None})
        del record.reason
        self.assertRaises(PermissionError, visible, record, client)
