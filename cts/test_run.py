"""Regression checks for evidence boundaries. No Linux host or image required."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from cts import run


class CatalogTests(unittest.TestCase):
    def setUp(self):
        path = run.ROOT / "spec/tests/acceptance.json"
        self.catalog = json.loads(path.read_text(encoding="utf-8"))

    def test_reviewed_definitions(self):
        cases = run.case_links(self.catalog, run.LINKS)
        self.assertEqual({c["id"]: c["case_sha256"] for c in cases}, {
            "CTS-014": "a102184a4a02f86ffcd70603ca820d7d067a889a9ca8f33e3b738cc8b2e4ffc8",
            "CTS-038": "065f03ba85b026731ac2bc2d42b1dede7774b4f898f6818933908d2da5c14e4d",
            "CTS-049": "15aaac03df5d55591d066a19d7d0966c28d2f47e07da12054712d89c3d656d63",
        })
        self.assertTrue(all(c["coverage"] == "partial" for c in cases))
        self.assertTrue(all(c["status"] == "not_run" for c in self.catalog["cases"]))

    def test_catalog_drift(self):
        case = next(c for c in self.catalog["cases"] if c["id"] == "CTS-014")
        for delta in ({"cases": []}, {"cases": [case, case]},
                      {"cases": [case | {"requirements": ["REQ-014"]}]}, {"version": "0.6"}):
            with self.assertRaises(RuntimeError):
                run.case_links(self.catalog | delta, ["CTS-014"])


class BindingTests(unittest.TestCase):
    def test_target_and_binary_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            iso = Path(directory) / "paos-x86_64.iso"
            iso.write_bytes(b"lab")
            record = {"format": "paos-lab-image-1", "scope": "qemu-only",
                      "source_commit": "a" * 40, "arch": "x86_64", "iso": iso.name,
                      "iso_bytes": 3, "iso_sha256": run.digest(iso)}
            run.verify_binding(record, "x86_64", "a" * 40, iso)
            for field, value in (("scope", "physical"), ("source_commit", "b" * 40),
                                 ("arch", "aarch64"), ("iso", "other.iso"), ("iso_bytes", 3.0),
                                 ("format", "other"), ("iso_bytes", 4)):
                with self.subTest(field=field), self.assertRaises(RuntimeError):
                    run.verify_binding(record | {field: value}, "x86_64", "a" * 40, iso)
            iso.write_bytes(b"bad")
            with self.assertRaises(RuntimeError):
                run.verify_binding(record, "x86_64", "a" * 40, iso)

    def test_partial_frames_and_bad_lengths(self):
        stream = Mock()
        stream.recv.side_effect = [bytes(2), bytes([0, 2]), b"{", b"}"]
        self.assertEqual(run.receive(stream), {})
        for chunks in ([bytes(4)], [(16385).to_bytes(4, "big")], [b""],
                       [(2).to_bytes(4, "big"), b"{", b""]):
            stream.recv.side_effect = chunks
            with self.assertRaises(RuntimeError):
                run.receive(stream)
