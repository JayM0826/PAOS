"""Host fixtures only / 仅宿主样例，无启动或实机测试。"""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

if __package__:
    from . import target
else:
    import target


class TargetTests(unittest.TestCase):
    def test_default_preview(self):
        result = subprocess.run([sys.executable, "-B", target.__file__], check=True,
                                capture_output=True, timeout=10)
        data = json.loads(result.stdout)
        self.assertEqual(data["mode"], "synthetic-preview")
        self.assertFalse(data["activation_allowed"])
        self.assertEqual(data["physical_evidence"], "not_run")
        self.assertIn("board_revision", data["missing_physical"])
        self.assertIn("secure_boot", data["missing_physical"])
        profile = data["profile"]
        self.assertFalse(profile["network"])
        image = profile["image"]
        self.assertEqual(image["partition_table"], "GPT")
        esp, = image["partitions"]
        self.assertEqual((esp["type"], esp["filesystem"], esp["entry"]),
                         ("ESP", "FAT32", "/EFI/BOOT/BOOTX64.EFI"))
        self.assertEqual([row["example"] for row in data["examples"]],
                         ["complete", "missing-display", "shared-controller"])
        for row in data["examples"]:
            self.assertIs(row["activation_allowed"], False)
            self.assertEqual(row["physical"], "blocked")

    def test_fresh_session(self):
        first = target.new_session()
        first.update(page="device", sample_id=4, used_bytes=1024, total_kib=512)
        fresh = target.new_session()
        self.assertEqual(fresh["storage"], "tmpfs")
        self.assertEqual(fresh["limit_mib"], 64)
        self.assertEqual(fresh["page"], "home")
        self.assertTrue(fresh["reset_on_boot"])
        for field in ("disk_fallback", "swap", "internal_mount"):
            self.assertIs(fresh[field], False)
        for field in ("sample_id", "used_bytes", "total_kib", "available_kib", "uptime_ms"):
            self.assertEqual(fresh[field], 0)

    def test_lab_profile_rejected(self):
        for arch in ("x86_64", "aarch64"):
            lab = Path(target.PROFILE).with_name(f"qemu-{arch}.json")
            self.assertEqual(target.evaluate(json.loads(lab.read_bytes()))["packet"], "rejected")
            with patch.object(target, "PROFILE", lab), self.assertRaises(ValueError):
                target.preview()

    def test_each_required_field(self):
        self.assertEqual(target.evaluate(target.example())["packet"], "matched")
        for group, value in target.example().items():
            nested = isinstance(value, dict)
            for key in value if nested else [group]:
                for replacement in (None, "qemu-lab", True, []):
                    with self.subTest(group=group, key=key, replacement=replacement):
                        record = target.example()
                        fields = record[group] if nested else record
                        if replacement is None:
                            del fields[key]
                        else:
                            fields[key] = replacement
                        result = target.evaluate(record)
                        self.assertEqual(result["packet"], "rejected")
                        self.assertIn(f"{group}.{key}" if nested else key, result["gaps"])
                        self.assertIs(result["activation_allowed"], False)

    def test_cross_role_overlap(self):
        for key in ("medium", "controller", "loader", "state", "sha256"):
            for other in (key, "medium"):
                record = target.example()
                record["rescue"][key] = record["primary"][other]
                result = target.evaluate(record)
                self.assertIn("shared_boot_dependency", result["gaps"])
                self.assertFalse(result["recovery_matches"])

    def test_no_authority_or_echo(self):
        record = dict(target.example(), activation_allowed=True, untrusted="private-value")
        for candidate in (record, None, [], {"drivers": 1}):
            result = target.evaluate(candidate)
            self.assertEqual(result["packet"], "rejected")
            self.assertIs(result["activation_allowed"], False)
            self.assertNotIn("private-value", json.dumps(result))
