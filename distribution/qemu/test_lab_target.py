"""Offline tests with synthetic bytes and logs. No QEMU boot or physical qualification.

离线测试使用合成数据与日志，不启动 QEMU，也不构成实机验收证据。
"""

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from lab_target import load_target, prepare, verify_image
import verify


SOURCE = "0123456789abcdef" * 2 + "01234567"
KERNEL = b"synthetic kernel"
INITRD = b"synthetic initramfs"
INITRD_HASH = hashlib.sha256(INITRD).hexdigest()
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
        machine, console, modes = RECIPES[arch]
        evidence = self.root / arch
        target_hash = prepare(arch, evidence)
        (evidence / "target-runtime.txt").write_text(
            f"machine={machine}\nconsole={console}\nmemory_mib=512\n", encoding="utf-8"
        )
        iso = self.root / f"paos-{arch}.iso"
        catalog = [
            "El Torito catalog  : 33  1",
            "El Torito cat path : /boot/boot.catalog",
            "El Torito images   : N  Pltf  B  Emul  Ld_seg  Hdpt  Ldsiz  LBA",
        ]
        if "bios" in modes:
            catalog.append("El Torito boot img : 1 BIOS y none 0x0000 0x00 4 2082")
        catalog.append(f"El Torito boot img : {len(modes)} UEFI y none 0x0000 0x00 8192 34")
        if "bios" in modes:
            catalog.extend([
                "El Torito img path : 1 /boot/grub/eltorito.img",
                "El Torito img opts : 1 boot-info-table grub2-boot-info",
            ])
        catalog.append(f"El Torito img path : {len(modes)} /boot/grub/efi.img")
        (evidence / "iso-boot-catalog.txt").write_text("\n".join(catalog) + "\n", encoding="utf-8")
        # Model the reported byte ranges only. No bootable disc is created.
        efi = arch.encode().ljust(4 * 1024 * 1024, b"\0")
        efi_hash = hashlib.sha256(efi).hexdigest()
        data = (bytes(34 * 2048) + efi + bytes(2 * 2048)
                + KERNEL.ljust(2048, b"\0") + INITRD.ljust(2048, b"\0"))
        locations = (f"File data lba:  0 , 2084 , 1 , {len(KERNEL)} , '/boot/vmlinuz'\n"
                     f"File data lba:  0 , 2085 , 1 , {len(INITRD)} , '/boot/initramfs.cpio.gz'\n")
        if "bios" in modes:
            locations += "File data lba:  0 , 2082 , 2 , 3100 , '/boot/grub/eltorito.img'\n"
            release, firmware, variables = "6.12-cloud-amd64", "OVMF/OVMF_CODE_4M.fd", "OVMF/OVMF_VARS_4M.fd"
        else:
            release, firmware, variables = "6.12-cloud-arm64", "AAVMF/AAVMF_CODE.fd", "AAVMF/AAVMF_VARS.fd"
        (evidence / "iso-payloads.txt").write_text(locations, encoding="ascii")
        iso.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        original = f"{digest}  /images/{iso.name}\n"
        initrd = f"{INITRD_HASH}  /tmp/lab/first/initramfs.cpio.gz\n"
        cli = f"{'a' * 64}  /staged/bin/paos\n"
        daemon = f"{'b' * 64}  /staged/bin/paos-locald\n"
        staged = cli + daemon
        (evidence / "inputs.txt").write_text(
            f"Boot payloads: paos-lab-image-2\nGuest kernel: {release}\n"
            f"{hashlib.sha256(KERNEL).hexdigest()}  /boot/vmlinuz-{release}\n"
            + initrd + original + f"{'1' * 64}  /usr/share/{firmware}\n"
            f"{'2' * 64}  /usr/share/{variables}\nBoot ISO bytes: {len(data)}\n", encoding="utf-8"
        )
        (evidence / "reproducibility.txt").write_text(
            staged + staged.replace("/staged/", "/rebuilt/") + initrd + initrd.replace("/first/", "/rebuild/")
            + original + f"{digest}  /tmp/lab/rebuilt.iso\n"
            f"{efi_hash}  /tmp/lab/first/media/boot/grub/efi.img\n"
            f"{efi_hash}  /tmp/lab/rebuild/media/boot/grub/efi.img\n", encoding="utf-8"
        )
        (evidence / "migration-builds.txt").write_text(
            f"{'d' * 64}  /legacy/bin/paos\n" + cli
            + f"{'e' * 64}  /tmp/lab/legacy/initramfs.cpio.gz\n" + initrd, encoding="utf-8"
        )
        return evidence, iso, target_hash

    def test_migration_uses_the_current_build_and_named_legacy_files(self):
        for arch in RECIPES:
            evidence, _, _ = self.make_evidence(arch)
            path = evidence / "migration-builds.txt"
            original = path.read_text(encoding="utf-8")
            verify_image(evidence, arch, SOURCE, database_upgrade=True)
            for invalid in (
                "", original * 2, original.replace("a" * 64, "0" * 64),
                original.replace(INITRD_HASH, "0" * 64), original.replace("d" * 64, "a" * 64),
                original.replace("e" * 64, INITRD_HASH), original.replace("d" * 64, "not-a-hash"),
                original.replace("/legacy/bin", "/other/bin"), original.replace("/lab/legacy", "/x/legacy"),
                "\n".join(reversed(original.splitlines())),
            ):
                with self.subTest(arch=arch, invalid=invalid):
                    path.write_text(invalid, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        verify_image(evidence, arch, SOURCE, database_upgrade=True)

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
                payloads = record["boot_payloads"]
                self.assertEqual(payloads["kernel"]["sha256"], hashlib.sha256(KERNEL).hexdigest())
                self.assertEqual(payloads["initramfs"]["sha256"], INITRD_HASH)
                self.assertEqual(payloads["firmware_sha256"], "1" * 64)
                self.assertEqual(payloads["firmware_vars_sha256"], "2" * 64)
                self.assertEqual(record, {
                    "format": "paos-lab-image-2",
                    "boot_payloads": payloads,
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
                           else "g" * 64 + line[64:])
                replacements = ["", line * 2, corrupt]
                if not line.startswith(("Boot ISO bytes:", "Guest kernel:", "Boot payloads:")):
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

    def write_host(self, evidence, arch, source):
        (evidence / "build.txt").write_text(f"Source={source}\n", encoding="utf-8")
        host = dict.fromkeys("host_os kernel bash rustc cargo cc libc git docker_client "
                             "docker_server python3 jq setpriv".split(), "fixture")
        host.update(source_commit=source, target_arch=arch, machine_arch=arch,
                    runner_os="Linux", runner_arch=arch, github_actions="false",
                    runner_image_os="not-reported", runner_image_version="not-reported")
        (evidence / "host-provenance.txt").write_text(
            "".join(f"{key}={value}\n" for key, value in host.items()), encoding="utf-8"
        )
        (evidence / "container-build-lock.txt").write_text(
            "base_image=debian:trixie-20261123-slim@sha256:"
            "8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0\n"
            "apt_snapshot=20261123T000000Z\napt_suites=trixie,trixie-updates,trixie-security\n",
            encoding="utf-8",
        )

    def test_uppercase_source_is_not_canonical_even_if_build_agrees(self):
        evidence, _, _ = self.make_evidence()
        source = SOURCE.upper()
        self.write_host(evidence, "x86_64", source)
        with self.assertRaisesRegex(RuntimeError, "invalid source commit"):
            verify.verify_build_provenance(evidence, "x86_64")
        with self.assertRaisesRegex(ValueError, "source revision"):
            verify_image(evidence, "x86_64", source)

    def test_build_only_cli_checks_live_files_without_issuing_boot_evidence(self):
        for arch in RECIPES:
            evidence, iso, _ = self.make_evidence(arch)
            self.write_host(evidence, arch, SOURCE)
            (evidence / "migration-builds.txt").unlink()
            initrd = iso.with_name("initramfs.cpio.gz")
            initrd.write_bytes(INITRD)
            run = subprocess.run(
                [sys.executable, "-B", verify.__file__, str(evidence), arch, "--build-only", "--iso", str(iso)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout), {
                "format": "paos-lab-build-2", "guest_boot": "not_run",
                "image": verify_image(evidence, arch, SOURCE, iso),
            })
            self.assertFalse((evidence / "target-image.json").exists())
            summary = evidence / "build-image.json"
            summary.write_bytes(run.stdout.encode("utf-8"))
            self.assertEqual(verify.verify_build_only(evidence, arch, iso), summary.read_bytes())
            summary.write_bytes(summary.read_bytes().replace(b"not_run", b"passed"))
            with self.assertRaisesRegex(RuntimeError, "standalone build differs"):
                verify.verify_build_only(evidence, arch, iso)
            summary.unlink()
            initrd.write_bytes(b"foreign initramfs")
            with self.assertRaisesRegex(ValueError, "exported initramfs"):
                verify.verify_build_only(evidence, arch, iso)
            initrd.unlink()
            with self.assertRaisesRegex(ValueError, "exported initramfs"):
                verify.verify_build_only(evidence, arch, iso)

    def test_build_only_rejects_missing_iso_or_boot_options(self):
        for extra in ([], ["--iso", "paos-x86_64.iso", "--invocation-cut"],
                      ["--iso", "paos-x86_64.iso", "--database-upgrade"]):
            run = subprocess.run(
                [sys.executable, "-B", verify.__file__, str(self.root), "x86_64", "--build-only", *extra],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, "")
            self.assertIn("--build-only requires", run.stderr)

    def test_full_lab_rejects_a_different_standalone_build(self):
        evidence, iso, _ = self.make_evidence()
        self.write_host(evidence, "x86_64", SOURCE)
        image = verify_image(evidence, "x86_64", SOURCE, iso)
        image["source_commit"] = "0" * 40
        (evidence / "build-image.json").write_bytes(verify.build_summary(evidence, image))
        with self.assertRaisesRegex(RuntimeError, "standalone build differs"):
            verify.verify(evidence, "x86_64", iso=iso)
        self.assertFalse((evidence / "target-image.json").exists())

    def test_v2_requires_the_build_summary_and_binds_firmware_inputs(self):
        evidence, iso, _ = self.make_evidence()
        self.write_host(evidence, "x86_64", SOURCE)
        image = verify_image(evidence, "x86_64", SOURCE, iso)
        with self.assertRaisesRegex(RuntimeError, "missing standalone v2"):
            verify.verify(evidence, "x86_64")
        (evidence / "build-image.json").write_bytes(verify.build_summary(evidence, image))
        path = evidence / "inputs.txt"
        original = path.read_text(encoding="utf-8")
        for digit in ("1", "2"):
            path.write_text(original.replace(digit * 64, "0" * 64), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "standalone build differs"):
                verify.verify(evidence, "x86_64")

    def test_rejects_wrong_live_image_name_size_or_content(self):
        evidence, iso, _ = self.make_evidence("aarch64")
        data = iso.read_bytes()
        for path, payload in [(self.root / "paos-x86_64.iso", data),
                              (iso, data[:-1]), (iso, b"X" + data[1:])]:
            with self.subTest(name=path.name, payload=payload):
                path.write_bytes(payload)
                with self.assertRaisesRegex(ValueError, "live ISO"):
                    verify_image(evidence, "aarch64", SOURCE, path)

    def test_rejects_foreign_or_malformed_catalog_without_iso(self):
        evidence, iso, _ = self.make_evidence()
        arm, _, _ = self.make_evidence("aarch64")
        iso.unlink()
        path = evidence / "iso-boot-catalog.txt"
        original = path.read_text(encoding="utf-8")
        arm_catalog = (arm / path.name).read_text(encoding="utf-8")
        for bad in (
            "", arm_catalog, original * 2, original.replace("BIOS y", "BIOS n"),
            original.replace("8192 34", "8192 33"), original.replace("4 2082", "4 2081"),
            original.replace("4 2082", "4 2086"), original.replace("efi.img", "other.img"),
            original.replace("8192", "4096"), original.replace("2 UEFI", "1 UEFI"),
        ):
            with self.subTest(catalog=bad):
                path.write_text(bad, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "El Torito"):
                    verify_image(evidence, "x86_64", SOURCE)

    def test_matching_iso_hashes_do_not_excuse_foreign_embedded_bytes(self):
        for arch in RECIPES:
            evidence, iso, _ = self.make_evidence(arch)
            initrd = iso.with_name("initramfs.cpio.gz")
            initrd.write_bytes(INITRD)
            original = iso.read_bytes()
            old = hashlib.sha256(original).hexdigest()
            records = {p: p.read_text(encoding="utf-8") for p in
                       (evidence / "inputs.txt", evidence / "reproducibility.txt")}
            for label, lba in (("EFI", 34), ("kernel", 2084), ("initramfs", 2085)):
                with self.subTest(arch=arch, label=label):
                    data = bytearray(original)
                    data[lba * 2048] ^= 1
                    iso.write_bytes(data)
                    new = hashlib.sha256(data).hexdigest()
                    for path, text in records.items():
                        path.write_text(text.replace(old, new), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, f"embedded {label}"):
                        verify_image(evidence, arch, SOURCE, iso, initramfs=initrd)

    def test_rejects_ambiguous_or_overlapping_iso_files(self):
        evidence, _, _ = self.make_evidence()
        path = evidence / "iso-payloads.txt"
        report = path.read_text(encoding="ascii")
        for bad in (
            "", report * 2, report.replace("0 ,", "1 ,", 1), report.replace("2084", "-1"),
            report.replace("2084", "33"), report.replace("2084", "34"),  # catalog and EFI
            report.replace("2084", "2083"),  # beyond the BIOS load, still inside its file
            report.replace("2084", "2085"), report.replace("2084", "2086"),
            report.replace("2084 , 1", "2084 , 2"), report.replace("/boot/vmlinuz", "/other"),
            report.replace("2082", "2081"), report.replace("3100", "0"), report.rstrip() + " junk",
        ):
            path.write_text(bad, encoding="ascii")
            with self.subTest(report=bad), self.assertRaises(ValueError):
                verify_image(evidence, "x86_64", SOURCE)

    def test_kernel_and_firmware_inputs_are_architecture_specific(self):
        evidence, iso, _ = self.make_evidence("aarch64")
        path = evidence / "inputs.txt"
        original = path.read_text(encoding="utf-8")
        kernel = "/boot/vmlinuz-6.12-cloud-arm64"
        for wrong in ("OVMF/OVMF_CODE_4M.fd", "AAVMF/AAVMF_VARS.fd"):
            path.write_text(original.replace("AAVMF/AAVMF_CODE.fd", wrong), encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_image(evidence, "aarch64", SOURCE)
        path.write_text(original.replace("cloud-arm64", "cloud-amd64"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "kernel release"):
            verify_image(evidence, "aarch64", SOURCE)
        path.write_text(original.replace(kernel, "/tmp/lab/Image"), encoding="utf-8")
        verify_image(evidence, "aarch64", SOURCE, iso)

    def test_legacy_payloads_are_replay_only_and_partial_downgrades_fail(self):
        evidence, iso, _ = self.make_evidence()
        report = evidence / "iso-payloads.txt"
        original = report.read_bytes()
        report.unlink()
        with self.assertRaisesRegex(ValueError, "missing ISO payload"):
            verify_image(evidence, "x86_64", SOURCE)
        report.write_bytes(original)
        path = evidence / "inputs.txt"
        path.write_text(path.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "legacy evidence"):
            verify_image(evidence, "x86_64", SOURCE)
        report.unlink()
        with self.assertRaisesRegex(ValueError, "legacy evidence"):
            verify_image(evidence, "x86_64", SOURCE, iso)
        legacy = verify_image(evidence, "x86_64", SOURCE)
        self.assertEqual(legacy["format"], "paos-lab-image-1")
        self.assertNotIn("boot_payloads", legacy)

    def test_live_recheck_rejects_matching_but_incorrect_efi_records(self):
        evidence, iso, _ = self.make_evidence("aarch64")
        image = verify_image(evidence, "aarch64", SOURCE, iso)
        path = evidence / "reproducibility.txt"
        text = path.read_text(encoding="utf-8")
        efi = next(line[:64] for line in text.splitlines() if line.endswith("/efi.img"))
        self.assertEqual(text.count(efi), 2)
        path.write_text(text.replace(efi, "0" * 64), encoding="utf-8")
        # The recorded EFI hashes agree with each other but change the v2 summary.
        self.assertNotEqual(verify_image(evidence, "aarch64", SOURCE), image)
        with self.assertRaisesRegex(ValueError, "embedded EFI"):
            verify_image(evidence, "aarch64", SOURCE, iso)

    def test_archived_summary_cannot_claim_physical_scope(self):
        evidence, iso, _ = self.make_evidence("aarch64")
        summary = evidence / "target-image.json"
        image = verify_image(evidence, "aarch64", SOURCE, iso)
        (evidence / "build-image.json").write_bytes(verify.build_summary(evidence, image))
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

    def test_grub_selection_must_be_unique_exact_and_before_linux(self):
        evidence, _, target_hash = self.make_evidence("x86_64")
        for phase, tag, expected, wrong in (
            ("uefi-first", "PAOS_GRUB_BOOT", "efi", "pc"),
            ("first", "PAOS_GRUB_BOOT", "pc", "efi"),
            ("slot-confirm", "PAOS_SLOT", "B", "A"),
        ):
            log = evidence / f"{phase}.log"
            firmware = "efi" if phase == "uefi-first" else "pc"
            guest = ("PAOS_BOOT_ID 12345678-1234-1234-1234-123456789abc\n"
                     f"PAOS_ARCH x86_64\nPAOS_TARGET_SHA256 {target_hash}\n"
                     f"PAOS_KERNEL 6.12-cloud-amd64\nPAOS_FIRMWARE {firmware}\n"
                     f"PAOS_PASS {phase.removeprefix('uefi-')}\n")
            marker = f"{tag} {expected}\n"
            log.write_text(marker + guest, encoding="utf-8")
            verify.read_boot(log, phase, set(), arch="x86_64")
            for altered in (guest, guest + marker, "prefix " + marker + guest,
                            f"{tag} {expected}wrong\n" + guest, marker * 2 + guest,
                            f"{tag} {wrong}\n" + marker + guest, marker + guest + marker):
                with self.subTest(phase=phase, altered=altered):
                    log.write_text(altered, encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, "GRUB"):
                        verify.read_boot(log, phase, set(), arch="x86_64")

    def test_guest_log_requires_one_matching_target_digest(self):
        for arch in RECIPES:
            evidence, _, target_hash = self.make_evidence(arch)
            log = evidence / "uefi-first.log"
            prefix = ("PAOS_GRUB_BOOT efi\nPAOS_BOOT_ID 12345678-1234-1234-1234-123456789abc\n"
                      f"PAOS_ARCH {arch}\n")
            marker = f"PAOS_TARGET_SHA256 {target_hash}\n"
            release = "6.12-cloud-amd64" if arch == "x86_64" else "6.12-cloud-arm64"
            suffix = f"PAOS_KERNEL {release}\nPAOS_FIRMWARE efi\nPAOS_PASS first\n"
            log.write_text(prefix + marker + suffix, encoding="utf-8")
            verify.read_boot(log, "uefi-first", set(), arch=arch)
            for invalid in ("", "PAOS_KERNEL foreign\n", f"PAOS_KERNEL {release}\n" * 2):
                altered = suffix.replace(f"PAOS_KERNEL {release}\n", invalid)
                log.write_text(prefix + marker + altered, encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "guest kernel release"):
                    verify.read_boot(log, "uefi-first", set(), arch=arch)
            for invalid in ("", marker * 2, marker.replace(target_hash, "0" * 64)):
                with self.subTest(arch=arch, marker=invalid):
                    log.write_text(prefix + invalid + suffix, encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, "guest target digest"):
                        verify.read_boot(log, "uefi-first", set(), arch=arch)
