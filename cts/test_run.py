"""Regression checks for evidence boundaries. No Linux host or image required."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cts import run


class CatalogTests(unittest.TestCase):
    def setUp(self):
        path = run.ROOT / "spec/tests/acceptance.json"
        self.catalog = json.loads(path.read_text(encoding="utf-8"))

    def test_reviewed_definitions(self):
        self.assertCountEqual([case for ids in run.SUITES.values() for case in ids], list(run.LINKS))
        cases = run.case_links(self.catalog, run.LINKS)
        self.assertEqual({c["id"]: c["case_sha256"] for c in cases}, run.REVIEWED)
        self.assertTrue(all(c["coverage"] == "partial" for c in cases))
        self.assertTrue(all(c["status"] == "not_run" for c in self.catalog["cases"]))

    def test_catalog_drift(self):
        case = next(c for c in self.catalog["cases"] if c["id"] == "CTS-014")
        for delta in ({"cases": []}, {"cases": [case, case]},
                      {"cases": [case | {"action": "New procedure, same requirements"}]},
                      {"cases": [case | {"requirements": ["REQ-014"]}]}, {"version": "0.6"}):
            with self.assertRaises(RuntimeError):
                run.case_links(self.catalog | delta, ["CTS-014"])

    def test_report_never_promotes_partial_evidence(self):
        for suite, args, expected in [
                ("pilot", ["bin"], ["CTS-014"]),
                ("intelligence", [], run.SUITES["intelligence"]),
                ("boot", ["logs", "x86_64", "paos-x86_64.iso"], ["CTS-038", "CTS-049"])]:
            with self.subTest(suite=suite), patch.object(run.sys, "argv", ["run", suite, *args]), \
                    patch.object(run, "checkout", return_value=("a" * 40, True)), \
                    patch.object(run, suite, return_value={}), patch("builtins.print") as output:
                run.main()
                output.assert_called_once()
                report = json.loads(output.call_args.args[0])
                self.assertIs(report["system_cts_pass"], False)
                self.assertIs(report["checkout_clean"], True)
                self.assertEqual(report["review"], "pending")
                self.assertEqual([case["id"] for case in report["cases"]], expected)

    def test_ci_rejects_uncommitted_or_changed_sources(self):
        for before, after in [(("a", False), ("a", True)), (("a", True), ("a", False)),
                              (("a", True), ("b", True))]:
            with patch.object(run.sys, "argv", ["run", "--require-clean", "intelligence"]), \
                    patch.object(run, "checkout", side_effect=[before, after]), \
                    patch.object(run, "intelligence", return_value={}), patch("builtins.print") as output:
                with self.assertRaises(RuntimeError):
                    run.main()
                output.assert_not_called()

    def test_only_a_clean_pinned_legacy_checkout_is_excluded(self):
        with tempfile.TemporaryDirectory() as root, patch.object(run, "ROOT", Path(root)):
            historical = run.ROOT / "legacy-pilot"
            historical.mkdir()
            with patch.object(run.subprocess, "check_output", side_effect=["main", "?? legacy-pilot/"]) as git:
                self.assertEqual(run.checkout("boot"), ("main", False))
                self.assertNotIn(":(exclude)legacy-pilot", git.call_args.args[0])
            (historical / ".git").mkdir()
            for answers, clean in [(["other"], False), ([run.LEGACY_REVISION, " M lib.rs"], False),
                                   ([run.LEGACY_REVISION, "", ""], True)]:
                with patch.object(run.subprocess, "check_output", side_effect=["main", *answers]) as git:
                    self.assertEqual(run.checkout("boot"), ("main", clean))
                    if clean:
                        self.assertIn(":(exclude)legacy-pilot", git.call_args.args[0])


class BindingTests(unittest.TestCase):
    def test_boot_rechecks_live_files_before_archived_records(self):
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory)
            iso = evidence / "paos-x86_64.iso"
            summary = evidence / "build-image.json"
            summary.write_bytes(b"first build")
            with patch.object(run.subprocess, "run", return_value=Mock(stdout=b"other build")) as verify:
                with self.assertRaisesRegex(RuntimeError, "standalone build evidence"):
                    run.boot(evidence, "x86_64", iso, "a" * 40)
                verify.assert_called_once()
                self.assertEqual(verify.call_args.args[0][-3:], ["--build-only", "--iso", str(iso)])
                self.assertTrue(verify.call_args.kwargs["check"])

    def test_target_and_binary_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            iso = Path(directory) / "paos-x86_64.iso"
            iso.write_bytes(b"lab")
            fields = {"kernel", "kernel_release", "initramfs", "efi", "bios",
                      "firmware_sha256", "firmware_vars_sha256"}
            # Synthetic field names only. The lab tests use byte ranges and digests.
            record = {"format": "paos-lab-image-2", "scope": "qemu-only",
                      "boot_payloads": dict.fromkeys(fields, "synthetic"),
                      "source_commit": "a" * 40, "arch": "x86_64", "iso": iso.name,
                      "iso_bytes": 3, "iso_sha256": run.digest(iso)}
            run.verify_binding(record, "x86_64", "a" * 40, iso)
            for field in fields:
                with self.subTest(missing=field), self.assertRaisesRegex(RuntimeError, "boot payload"):
                    run.verify_binding(record | {"boot_payloads": dict.fromkeys(fields - {field})},
                                       "x86_64", "a" * 40, iso)
            for field, value in (("scope", "physical"), ("source_commit", "b" * 40),
                                 ("arch", "aarch64"), ("iso", "other.iso"), ("iso_bytes", 3.0),
                                 ("format", "paos-lab-image-1"), ("iso_bytes", 4)):
                with self.subTest(field=field), self.assertRaises(RuntimeError):
                    run.verify_binding(record | {field: value}, "x86_64", "a" * 40, iso)
            iso.write_bytes(b"bad")
            with self.assertRaises(RuntimeError):
                run.verify_binding(record, "x86_64", "a" * 40, iso)

    def test_boot_rejects_swapped_summary_between_build_and_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory)
            record = {"format": "paos-lab-build-2", "guest_boot": "not_run", "image": {"arch": "aarch64"}}
            data = json.dumps(record).encode()
            (evidence / "build-image.json").write_bytes(data)
            (evidence / "target-image.json").write_bytes(b'{"arch":"x86_64"}')
            with patch.object(run.subprocess, "run", return_value=Mock(stdout=data)), \
                    self.assertRaisesRegex(RuntimeError, "booted image differs"):
                run.boot(evidence, "aarch64", evidence / "paos-aarch64.iso", "a" * 40)

    def test_partial_frames_and_bad_lengths(self):
        stream = Mock()
        stream.recv.side_effect = [bytes(2), bytes([0, 2]), b"{", b"}"]
        self.assertEqual(run.receive(stream), {})
        for chunks in ([bytes(4)], [(16385).to_bytes(4, "big")], [b""],
                       [(2).to_bytes(4, "big"), b"{", b""]):
            stream.recv.side_effect = chunks
            with self.assertRaises(RuntimeError):
                run.receive(stream)
