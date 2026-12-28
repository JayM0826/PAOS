"""Discovery is a snapshot only. / 资源发现仅返回快照。"""
import unittest

from . import resource_registry as registry


class Registry(unittest.TestCase):
    def setUp(self):
        self.state = dict(files={"note": dict(text="private", version=1)}, tasks=[], protected=[])

    def test_service_contract_and_inventory_are_detached(self):
        specs = registry.services()
        self.assertEqual([s["cap"] for s in specs], ["file.inspect", "file.protect", "memory.read"])
        self.assertTrue(all(not s["outbound"] and s["version"] == 1 for s in specs))
        rows = registry.discover(self.state)
        self.assertEqual(rows, [dict(cap="memory.read", name="", version=0),
                                dict(cap="file.inspect", name="note", version=1),
                                dict(cap="file.protect", name="note", version=1)])
        specs[0]["cap"] = "file.write"
        rows[1]["name"] = "forged"
        self.assertEqual(registry.services()[0]["cap"], "file.inspect")
        self.assertFalse(registry.available(self.state, **rows[1]))
        self.assertTrue(registry.available(self.state, "file.inspect", "note", 1))

    def test_live_versions_and_type_confusion(self):
        self.assertFalse(registry.available(self.state, "memory.read", "", False))
        for version in (True, 1.0, "1", None, 0, 2):
            self.assertFalse(registry.available(self.state, "file.inspect", "note", version))
        self.state["files"]["note"]["version"] = 2
        self.assertFalse(registry.available(self.state, "file.inspect", "note", 1))
        self.assertTrue(registry.available(self.state, "file.inspect", "note", 2))
        self.assertFalse(registry.available(self.state, "file.write", "note", 2))
        self.assertFalse(registry.available(self.state, "memory.read", "note", 0))

    def test_pending_and_protected_names(self):
        self.state["files"]["apple"] = dict(text="other", version=2)
        self.assertEqual([r["name"] for r in registry.discover(self.state)],
                         ["", "apple", "apple", "note", "note"])
        task = dict(cap="file.protect", name="note")
        self.state["tasks"].append(task)
        for status in ("draft", "approved"):
            task["status"] = status
            self.assertFalse(registry.available(self.state, "file.protect", "note", 1))
            self.assertTrue(registry.available(self.state, "file.protect", "apple", 2))
        task["status"] = "revoked"
        self.assertTrue(registry.available(self.state, "file.protect", "note", 1))
        task["status"] = "done"
        self.state["protected"].append("note")
        self.assertFalse(registry.available(self.state, "file.protect", "note", 1))
        self.assertTrue(registry.available(self.state, "file.inspect", "note", 1))
