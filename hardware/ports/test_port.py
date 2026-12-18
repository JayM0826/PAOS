"""Synthetic WP-062 input tests. No device or boot is involved."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from check_port import check, read_file


HERE = Path(__file__).resolve().parent


class PortTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.candidate = self.root / "candidate.json"
        self.image = self.root / "sample.bin"
        self.image.write_bytes(b"synthetic image bytes")
        self.expected = dict(arch="x86_64", model="Test PC", revision="R1")
        self.data = dict(self.expected, kind="physical-candidate-1", source="test manual p. 2",
                         firmware="fixture 1", boot_path="USB", recovery_path="separate rescue media",
                         image_sha256=hashlib.sha256(self.image.read_bytes()).hexdigest())

    def write(self, data):
        self.candidate.write_text(json.dumps(data), encoding="utf-8")

    def cli(self, *extra):
        return subprocess.run(
            [sys.executable, "-B", str(HERE / "check_port.py"), str(self.candidate), str(self.image),
             "--arch", self.expected["arch"], "--model", self.expected["model"],
             "--revision", self.expected["revision"], *extra],
            capture_output=True, text=True, check=False,
        )

    def test_cli_is_read_only_for_both_architectures(self):
        for arch in ("x86_64", "aarch64"):
            if arch == "aarch64":
                self.expected.update(arch=arch, model="Test board")
                self.data.update(self.expected, bsp="fixture BSP 1", device_tree="fixture.dtb")
            self.write(self.data)
            before = {p: p.read_bytes() for p in self.root.iterdir()}
            with self.subTest(arch=arch):
                run = self.cli()
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(json.loads(run.stdout), {
                    "arch": arch, "scope": "offline-preparation-only", "physical_evidence": "not_run",
                    "activation_allowed": False, "image_sha256": self.data["image_sha256"],
                })
                self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})
        self.assertEqual(self.cli("--activate").returncode, 2)

    def test_rejects_invalid_description_or_mismatch(self):
        for key, value in [
            ("model", "other"), ("revision", "R2"), ("arch", "aarch64"),
            ("kind", "qemu-lab"), ("activation_allowed", True), ("physical_evidence", "passed"),
            ("recovery_path", "usb"), ("source", " "), ("firmware", False), ("revision", 1),
            ("image_sha256", "0" * 64), ("image_sha256", self.data["image_sha256"].upper()),
        ]:
            self.write({**self.data, key: value})
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                check(self.candidate, self.image, **self.expected)
        self.data["arch"] = self.expected["arch"] = "aarch64"
        self.write(self.data)
        with self.assertRaises(ValueError):
            check(self.candidate, self.image, **self.expected)

    def test_rejects_lab_and_design_records(self):
        self.write(self.data)
        for name in ("paos-x86_64.iso", "paos-aarch64.iso"):
            lab_image = self.root / name
            lab_image.write_bytes(self.image.read_bytes())
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "lab images"):
                check(self.candidate, lab_image, **self.expected)
        for record in ("targets/qemu-x86_64.json", "targets/qemu-aarch64.json", "paos-one/design.json"):
            with self.subTest(record=record), self.assertRaises(ValueError):
                check(HERE.parent / record, self.image, **self.expected)
        for model in ("QEMU q35", "paos-one"):
            self.write({**self.data, "model": model})
            with self.assertRaises(ValueError):
                check(self.candidate, self.image, **{**self.expected, "model": model})

    def test_bad_json_and_changed_image(self):
        duplicate = '{"source":"other",' + json.dumps(self.data)[1:]
        for bad in (b"\xff", b"{", duplicate.encode(), b" " * 16385):
            self.candidate.write_bytes(bad)
            with self.assertRaises(ValueError):
                check(self.candidate, self.image, **self.expected)
        self.write(self.data)
        self.image.write_bytes(b"altered")
        run = self.cli()
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")

    def test_rejects_device_paths_and_nonregular_files(self):
        self.image.write_bytes(b"")
        for path in (self.root, self.image, "NUL", r"\\.\PhysicalDrive0", r"\\server\share\disk",
                     "disk:stream", "/dev/null"):
            with self.subTest(path=path), self.assertRaises((ValueError, OSError)):
                read_file(path)
        if os.name == "posix":
            pipe = self.root / "pipe"
            os.mkfifo(pipe)
            link = self.root / "link"
            link.symlink_to(self.image)
            for path in (pipe, link):
                with self.assertRaises(ValueError):
                    read_file(path)
