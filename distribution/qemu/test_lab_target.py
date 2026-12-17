"""Offline tests with synthetic bytes and logs. No QEMU boot or physical qualification.

离线测试使用合成数据与日志，不启动 QEMU，也不构成实机验收证据。
"""

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lab_target import load_target, prepare, verify_image
import verify


SOURCE = "0123456789abcdef" * 2 + "01234567"
RECIPES = {
    "x86_64": ("q35", "ttyS0", ["bios", "uefi"]),
    "aarch64": ("virt", "ttyAMA0", ["uefi"]),
}


class LabTargetTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def make_evidence(self, arch="x86_64"):
        machine, console, _ = RECIPES[arch]
        evidence = self.root / arch
        target_hash = prepare(arch, evidence)
        (evidence / "target-runtime.txt").write_text(
            f"machine={machine}\nconsole={console}\nmemory_mib=512\n", encoding="utf-8"
        )
        iso = self.root / f"paos-{arch}.iso"
        data = f"fixture-{arch}".encode()
        iso.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        original = f"{digest}  /images/{iso.name}\n"
        (evidence / "inputs.txt").write_text(
            original + f"Boot ISO bytes: {len(data)}\n", encoding="utf-8"
        )
        (evidence / "reproducibility.txt").write_text(
            original + f"{digest}  /tmp/lab/rebuilt.iso\n", encoding="utf-8"
        )
        return evidence, iso, target_hash

    def test_live_and_replayed_records_are_qemu_only(self):
        for arch, (machine, console, boot) in RECIPES.items():
            with self.subTest(arch=arch):
                evidence, iso, target_hash = self.make_evidence(arch)
                payload = (evidence / "target.json").read_bytes()
                target = json.loads(payload)
                self.assertEqual(target["kind"], "qemu-lab")
                self.assertEqual(target["arch"], arch)
                self.assertEqual(target["machine"], machine)
                self.assertEqual(target["console"], console)
                self.assertEqual(target["iso_boot"], boot)
                self.assertIs(target["network"], False)
                self.assertEqual(target_hash, hashlib.sha256(payload).hexdigest())
                record = verify_image(evidence, arch, SOURCE, iso)
                self.assertEqual(record, {
                    "format": "paos-lab-image-1",
                    "scope": "qemu-only",
                    "source_commit": SOURCE,
                    "arch": arch,
                    "target_id": f"qemu-{machine}",
                    "target_revision": "lab-1",
                    "target_sha256": target_hash,
                    "iso": iso.name,
                    "iso_bytes": iso.stat().st_size,
                    "iso_sha256": hashlib.sha256(iso.read_bytes()).hexdigest(),
                })
                iso.unlink()
                self.assertEqual(verify_image(evidence, arch, SOURCE), record)

    def test_preparation_rejects_unknown_arch_and_preserves_existing_target(self):
        evidence = self.root / "evidence"
        with self.assertRaises(ValueError):
            prepare("riscv64", evidence)
        self.assertFalse(evidence.exists())
        prepare("x86_64", evidence)
        original = (evidence / "target.json").read_bytes()
        with self.assertRaises(FileExistsError):
            prepare("aarch64", evidence)
        self.assertEqual((evidence / "target.json").read_bytes(), original)

    def test_rejects_unreviewed_fields_types_and_duplicate_keys(self):
        path = self.root / "candidate.json"
        target = load_target("x86_64")
        for key, value in [
            ("kind", "physical"), ("revision", "lab-2"), ("network", True),
            ("network", 0), ("memory_mib", 512.0), ("iso_boot", ["uefi"]),
            ("extra_args", []), ("state_disk", {**target["state_disk"], "size_mib": 128}),
        ]:
            with self.subTest(key=key, value=value):
                path.write_text(json.dumps({**target, key: value}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_target("x86_64", path)
        duplicate = json.dumps(target).replace('"bus":', '"bus": "ide", "bus":')
        path.write_text(duplicate, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate target key"):
            load_target("x86_64", path)

    def test_rejects_cross_architecture_or_changed_target(self):
        evidence, _, _ = self.make_evidence()
        with self.assertRaisesRegex(ValueError, "guest target"):
            verify_image(evidence, "aarch64", SOURCE)
        path = evidence / "target.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "guest target"):
            verify_image(evidence, "x86_64", SOURCE)

    def test_rejects_mismatched_runtime_or_invalid_revision(self):
        evidence, _, _ = self.make_evidence()
        with self.assertRaisesRegex(ValueError, "source revision"):
            verify_image(evidence, "x86_64", SOURCE[:-1])
        path = evidence / "target-runtime.txt"
        original = path.read_text(encoding="utf-8")
        for old, new in [("q35", "virt"), ("ttyS0", "ttyAMA0"), ("512", "1024")]:
            with self.subTest(field=old):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "emulator parameters"):
                    verify_image(evidence, "x86_64", SOURCE)

    def test_rejects_missing_duplicate_or_corrupted_build_records(self):
        evidence, _, _ = self.make_evidence()
        for name in ("inputs.txt", "reproducibility.txt"):
            path = evidence / name
            original = path.read_text(encoding="utf-8")
            for line in original.splitlines(keepends=True):
                corrupt = ("Boot ISO bytes: 0\n" if line.startswith("Boot ISO bytes:")
                           else "0" * 64 + line[64:])
                replacements = ["", line * 2, corrupt]
                if not line.startswith("Boot ISO bytes:"):
                    digest, target = line.rstrip().split("  ")
                    replacements.extend([
                        line + corrupt.rstrip() + "  \n",
                        line + f"  {target}\n",
                        line + f"{digest} extra  {target}\n",
                        line + f"{digest} *{target}\n",
                    ])
                for replacement in replacements:
                    with self.subTest(file=name, line=line, replacement=replacement):
                        path.write_text(original.replace(line, replacement), encoding="utf-8")
                        with self.assertRaises(ValueError):
                            verify_image(evidence, "x86_64", SOURCE)
            path.write_text(original, encoding="utf-8")

    def test_uppercase_source_is_not_canonical_even_if_build_agrees(self):
        evidence, _, _ = self.make_evidence()
        source = SOURCE.upper()
        (evidence / "build.txt").write_text(f"Source={source}\n", encoding="utf-8")
        host = dict.fromkeys("host_os kernel bash rustc cargo cc libc git docker_client "
                             "docker_server python3 jq setpriv".split(), "fixture")
        host.update(source_commit=source, target_arch="x86_64", machine_arch="x86_64",
                    runner_os="Linux", runner_arch="x64", github_actions="false",
                    runner_image_os="not-reported", runner_image_version="not-reported")
        (evidence / "host-provenance.txt").write_text(
            "".join(f"{key}={value}\n" for key, value in host.items()), encoding="utf-8"
        )
        with self.assertRaisesRegex(RuntimeError, "invalid source commit"):
            verify.verify_build_provenance(evidence, "x86_64")
        with self.assertRaisesRegex(ValueError, "source revision"):
            verify_image(evidence, "x86_64", source)

    def test_rejects_wrong_live_image_name_size_or_content(self):
        evidence, iso, _ = self.make_evidence("aarch64")
        data = iso.read_bytes()
        for path, payload in [(self.root / "paos-x86_64.iso", data),
                              (iso, data[:-1]), (iso, b"X" + data[1:])]:
            with self.subTest(name=path.name, payload=payload):
                path.write_bytes(payload)
                with self.assertRaisesRegex(ValueError, "live ISO"):
                    verify_image(evidence, "aarch64", SOURCE, path)

    def test_archived_summary_cannot_claim_physical_scope(self):
        evidence, iso, _ = self.make_evidence("aarch64")
        summary = evidence / "target-image.json"
        # Isolate summary creation and replay. Suppress all simulated PASS output.
        with (
            redirect_stdout(io.StringIO()),
            patch.object(verify, "verify_build_provenance", return_value=SOURCE),
            patch.object(verify, "verify_pair", side_effect=[(1, 2), (3, 4)] * 3),
            patch.object(verify, "verify_full_storage", return_value=(5, 6)),
            patch.object(verify, "verify_reserved_full_storage", return_value=(7, 8)),
        ):
            verify.verify(evidence, "aarch64", iso=iso)
            iso.unlink()
            verify.verify(evidence, "aarch64")
            original = summary.read_bytes()
            self.assertIn(b'"qemu-only"', original)
            summary.write_bytes(original.replace(b'"qemu-only"', b'"physical"'))
            with self.assertRaisesRegex(RuntimeError, "archived lab summary"):
                verify.verify(evidence, "aarch64")

    def test_guest_log_requires_one_matching_target_digest(self):
        for arch in RECIPES:
            evidence, _, target_hash = self.make_evidence(arch)
            log = evidence / "uefi-first.log"
            prefix = ("PAOS_GRUB_BOOT efi\nPAOS_BOOT_ID 12345678-1234-1234-1234-123456789abc\n"
                      f"PAOS_ARCH {arch}\n")
            marker = f"PAOS_TARGET_SHA256 {target_hash}\n"
            suffix = "PAOS_FIRMWARE efi\nPAOS_PASS first\n"
            log.write_text(prefix + marker + suffix, encoding="utf-8")
            verify.read_boot(log, "uefi-first", set(), arch=arch)
            for invalid in ("", marker * 2, marker.replace(target_hash, "0" * 64)):
                with self.subTest(arch=arch, marker=invalid):
                    log.write_text(prefix + invalid + suffix, encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, "guest target digest"):
                        verify.read_boot(log, "uefi-first", set(), arch=arch)
