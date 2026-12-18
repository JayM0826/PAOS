"""Synthetic review packets only. Never touches a device or an actual boot image."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from review_pc import DEPENDENCIES, DRIVERS, review


HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def record():
    data = {
        "kind": "physical-uefi-review-1", "arch": "x86_64", "model": "Fixture PC",
        "board": "board-a", "revision": "r1", "source": "fictional manual p. 4",
        "firmware": {"version": "f1", "policy": "preserve-existing", "evidence": "fixture p. 9"},
        "kernel": {"version": "k1", "evidence": "fixture build manifest 2"},
    }
    for name in DRIVERS:
        data[name] = {"device": name.replace("_", "-"), "driver": "demo driver 2",
                      "evidence": "fixture driver matrix row " + name}
    for key, role, device in (("image", "pc-uefi", "storage"),
                              ("recovery", "standalone-os", "recovery-storage")):
        data[key] = {"role": role, "medium": key + "-disk", "controller": device,
                     "loader": key + "-efi", "state": key + "-state",
                     "procedure": "fixture independent boot procedure " + key,
                     "sha256": digest(key.encode())}
    return data


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.candidate = self.root / "review.json"
        self.data = record()
        self.args = dict(model="Fixture PC", board="board-a", revision="r1")
        for key in ("image", "recovery"):
            path = self.root / (key + ".bin")
            path.write_bytes(key.encode())
            self.args[key] = path
        self.write(self.data)

    def write(self, data):
        raw = json.dumps(data).encode()
        self.candidate.write_bytes(raw)
        self.args["record_sha256"] = digest(raw)

    def cli(self, candidate, **options):
        args = [sys.executable, "-B", str(HERE / "review_pc.py"), str(candidate)]
        for name, value in options.items():
            args.extend(["--" + name.replace("_", "-"), str(value)])
        proc = subprocess.run(args, text=True, capture_output=True, check=False)
        result = json.loads(proc.stdout)
        self.assertEqual(result["status"], "blocked")
        self.assertIs(result["activation_allowed"], False)
        self.assertEqual(result["physical_evidence"], "not_run")
        self.assertNotIn(str(self.root), proc.stdout)
        return proc.returncode, result

    def test_documented_candidate_is_incomplete(self):
        code, result = self.cli(HERE / "nuc11-review.json")
        self.assertEqual((code, result["packet"]), (1, "incomplete"))
        self.assertTrue({"revision", "firmware.policy", "image.file", "recovery.file",
                         "input.driver", "display.driver", "storage.device"} <= set(result["gaps"]))

    def test_matching_bytes_still_block_activation(self):
        before = {p: p.read_bytes() for p in self.root.iterdir()}
        code, result = self.cli(self.candidate, **self.args)
        self.assertEqual((code, result["packet"], result["gaps"]), (1, "matched", []))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})
        for field in self.args:
            partial = {k: v for k, v in self.args.items() if k != field}
            self.assertEqual(review(self.candidate, **partial)["packet"], "incomplete")

    def test_external_record_pin_and_target(self):
        for key in ("model", "board", "revision", "record_sha256"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                review(self.candidate, **(self.args | {key: "other"}))
        self.data["kernel"]["version"] = "other"
        self.candidate.write_bytes(json.dumps(self.data).encode())
        with self.assertRaises(ValueError):
            review(self.candidate, **self.args)

    def test_missing_evidence_and_injected_claims(self):
        for group in (*DRIVERS, "firmware", "kernel"):
            data = deepcopy(self.data)
            del data[group]["evidence"]
            self.write(data)
            self.assertIn(group + ".evidence", review(self.candidate, **self.args)["gaps"])
        for group, key, value in (
            (None, "activation_allowed", True), (None, "physical_evidence", "passed"),
            (None, "arch", "aarch64"), (None, "model", "QEMU q35"),
            ("display", "passed", True), ("input", "evidence", "verified"),
            ("storage", "device", "other-board"), ("kernel", "version", False),
            ("firmware", "policy", "disable-secure-boot"), ("firmware", "version", "OVMF"),
            ("storage", "driver", "virtio_blk"), ("recovery", "role", "firmware-capsule"),
            ("image", "role", "qemu-lab"),
        ):
            data = deepcopy(self.data)
            (data[group] if group else data)[key] = value
            self.write(data)
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                review(self.candidate, **self.args)

    def test_recovery_must_not_share_a_failure_path(self):
        for key in (*DEPENDENCIES, "procedure"):
            data = deepcopy(self.data)
            data["recovery"][key] = data["image"][key]
            if key == "controller":
                data["recovery_storage"]["device"] = data["image"][key]
            self.write(data)
            with self.subTest(key=key), self.assertRaises(ValueError):
                review(self.candidate, **self.args)
        self.data["recovery"]["sha256"] = self.data["image"]["sha256"]
        self.args["recovery"].write_bytes(b"image")
        self.write(self.data)
        with self.assertRaises(ValueError):
            review(self.candidate, **self.args)

    def test_replacement_or_swapped_media(self):
        for key in ("image", "recovery"):
            self.args[key].write_bytes(b"changed")
            with self.assertRaises(ValueError):
                review(self.candidate, **self.args)
            self.args[key].write_bytes(key.encode())
        image, recovery = self.args["image"], self.args["recovery"]
        with self.assertRaises(ValueError):
            review(self.candidate, **(self.args | {"image": recovery, "recovery": image}))

    def test_lab_marker_under_an_innocent_name_even_with_matching_pins(self):
        for key, offset in (("image", 32768 + 40), ("recovery", 1024 * 1024 - 4)):
            raw = b"\0" * offset + b"PAOS_LAB" + b" " * 24
            data = deepcopy(self.data)
            data[key]["sha256"] = digest(raw)
            self.args[key].write_bytes(raw)
            self.write(data)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "lab_image"):
                review(self.candidate, **self.args)
            self.args[key].write_bytes(key.encode())

    def test_ambiguous_packet_and_bad_paths_fail_closed(self):
        raw = self.candidate.read_bytes().replace(b'"board":', b'"board": "different", "board":')
        self.candidate.write_bytes(raw)
        self.args["record_sha256"] = digest(raw)
        code, result = self.cli(self.candidate, **self.args)
        self.assertEqual((code, result["packet"]), (2, "invalid"))
        self.write(self.data)
        for key in ("image", "recovery"):
            with self.assertRaises(ValueError):
                review(self.candidate, **(self.args | {key: "NUL"}))
