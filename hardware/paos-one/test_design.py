"""Offline PAOS ONE design tests. Run with unittest discovery from the repo root."""

import json
import unittest

from check_design import DESIGN, no_duplicates, review


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.design = json.loads(DESIGN.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)

    def test_well_formed_is_still_blocked(self):
        result = review(self.design)
        self.assertIs(result["activation_allowed"], False)
        self.assertEqual(result["physical_evidence"], "not_run")
        self.assertEqual(set(result["unresolved"]), set(self.design["selection"]))
        self.assertEqual(set(result["checks_needed"]), set(self.design["parts"]))
        self.assertEqual(result["recheck"], [])

    def test_replacement_includes_transitive_rechecks(self):
        self.assertEqual(review(self.design, "sensor")["recheck"], ["sensor"])
        self.assertEqual(review(self.design, "display")["recheck"],
                         ["display", "controls", "microphone"])
        affected = review(self.design, "carrier")["recheck"]
        self.assertEqual(set(affected), set(self.design["parts"]))
        self.assertLess(affected.index("compute"), affected.index("storage"))
        with self.assertRaises(ValueError):
            review(self.design, "unknown")

    def test_no_other_targets_or_admission_claims(self):
        for key, value in [("kind", "boot-target"), ("arch", "x86_64"), ("id", "qemu"),
                           ("revision", "board-1"), ("status", "validated"),
                           ("activation_allowed", True), ("passed", True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                review({**self.design, key: value})
        self.design["selection"]["bsp_revision"] = "unverified"
        with self.assertRaises(ValueError):
            review(self.design)

    def test_resource_units_and_strict_types(self):
        target = self.design["target"]
        for key, value in [("ram_gb", 8.0), ("ram_gb", True), ("ram_gb", "8"),
                           ("storage_gb", 0), ("storage_gb", 256.0),
                           ("storage_gib", 256), ("power", "unknown")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                review({**self.design, "target": {**target, key: value}})

    def test_dependency_failures(self):
        carrier = self.design["parts"]["carrier"]
        for links in [["storage"], ["unknown"], ["carrier"], [None], [{}], "compute"]:
            carrier["depends_on"] = links
            with self.subTest(links=links), self.assertRaises(ValueError):
                review(self.design)
        carrier["depends_on"] = []
        self.design["parts"]["controls"]["depends_on"] = ["compute"]
        with self.assertRaises(ValueError):
            review(self.design)

    def test_missing_or_replaced_controls(self):
        for name in ("controls", "display", "microphone"):
            part = self.design["parts"][name]
            initial = part["requires"]
            for change in (initial[:-1], initial + initial, ["software-only"], [False], None):
                part["requires"] = change
                with self.subTest(part=name, requirements=change), self.assertRaises(ValueError):
                    review(self.design)
            part["requires"] = initial

    def test_invalid_shapes_and_duplicate_keys(self):
        for bad in [None, [], {}, {**self.design, "parts": {"compute": []}}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                review(bad)
        with self.assertRaises(ValueError):
            json.loads('{"ram_gb": 4, "ram_gb": 8}', object_pairs_hook=no_duplicates)


if __name__ == "__main__":
    unittest.main()
