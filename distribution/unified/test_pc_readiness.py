"""Synthetic inventory and disposable bundles only. / 仅合成配置和一次性制品。"""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from . import pc_preflight as pc, pc_readiness as ready
from .test_pc_preflight import complete_fixture


PIN = "a"*64
IMAGE = "b"*64


class Readiness(TestCase):
    def setUp(self):
        self.report = dict(schema=pc.SCHEMA, result="verified", manifest_sha256=PIN,
                           profiles=["full"], images=[pc._image("full", IMAGE)], **pc.FLAGS)
        self.preflight = self.enterContext(patch.object(pc, "preflight", return_value=self.report))

    def call(self, raw, code=0):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(ready.main(["/private/example", PIN, raw]), code)
        self.assertNotIn("/private", out.getvalue())
        result = json.loads(out.getvalue())
        for key in ("physical_evidence", "boot_test", "emulation_test"):
            self.assertEqual(result[key], "not_run")
        for key in ("activation_allowed", "device_write_allowed", "installation_allowed"):
            self.assertIs(result[key], False)
        self.assertEqual(result["physical_status"], "blocked")
        return result

    def test_unknown_is_distinct_from_mismatch(self):
        data = self.call('{"arch":"arm64","firmware":"bios","xhci":false,"ram_mib":512,"width":null}')
        self.preflight.assert_called_once_with("/private/example", PIN, "full")
        self.assertEqual(data["blockers"], ["arch", "firmware", "xhci"])
        self.assertEqual(data["checks"]["ram_mib"], "below_reference")
        self.assertIn("width", data["unknown"])
        self.assertIn("independent_media", data["unknown"])
        self.assertEqual(self.call("{}")["unknown"], sorted(data["checks"]))

    def test_even_all_matches_are_synthetic(self):
        profile = dict(arch="x86_64", firmware="uefi_x64", ram_mib=1536,
                       width=800, height=600, usb_removable_boot=True, existing_policy_trust=True,
                       xhci=True, usb_storage=True, usb_hid_keyboard=True, framebuffer_layout=True,
                       acpi_poweroff=True, no_virtio_block=True, independent_media=True,
                       independent_controller=True, independent_loader=True, independent_state=True,
                       shared_firmware_risk_reviewed=True, shared_power_risk_reviewed=True)
        data = self.call(json.dumps(profile))
        self.assertEqual((data["source"], data["unknown"], data["blockers"]), ("synthetic", [], []))
        self.assertIn("rescue_rehearsal", data["physical_missing"])
        self.assertEqual(data["image_sha256"], IMAGE)
        for key in ("independent_controller", "existing_policy_trust", "no_virtio_block"):
            self.assertEqual(self.call(json.dumps(dict(profile, **{key: False})))["blockers"], [key])

    def test_framebuffer_bounds(self):
        for width, height in ((799, 599), (1921, 1081), (1920, 1080)):
            result = self.call(json.dumps(dict(width=width, height=height)))
            self.assertEqual(result["blockers"], [] if width == 1920 else ["height", "width"])

    def test_invalid_inputs_never_reach_verifier(self):
        for raw in ("", "[]", "null", '{"name":"private"}', '{"width":true}', '{"height":0}',
                    '{"xhci":1}', '{"arch":"private"}', '{"ram_mib":1.5}', '{"width":NaN}',
                    '{"xhci":false,"xhci":true}', "{}"+" "*2047, '{"activation_allowed":true}'):
            with self.subTest(raw=raw):
                self.assertEqual(self.call(raw, 1)["result"], "denied")
        self.preflight.assert_not_called()

    def test_inconsistent_preflight_is_denied(self):
        image = self.report["images"][0]
        for change in (dict(profiles=["edge"]), dict(images=[]), dict(images=[image, image]),
                       dict(images=[pc._image("edge", IMAGE)]), dict(images=[dict(image, bytes=1)]),
                       dict(manifest_sha256=IMAGE), dict(result="denied"), dict(extra=True),
                       dict(physical_evidence="passed"), dict(activation_allowed=0)):
            self.preflight.return_value = dict(self.report, **change)
            self.assertEqual(self.call("{}", 1)["result"], "denied")
        self.preflight.side_effect = pc.Denied("/private")
        self.assertEqual(self.call("{}", 1)["result"], "denied")


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Bundle(TestCase):
    def test_real_preflight_on_scaled_fixture(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve() / "bundle"
        root.mkdir(mode=0o700)
        with complete_fixture(root) as pin:
            image = root / "full" / pc.build.IMAGE
            before = image.read_bytes()
            result = ready.assess(root, pin, {})
            self.assertEqual(result["image_sha256"], pc.build.sha(before))
            self.assertEqual(image.read_bytes(), before)
            image.write_bytes(before[:-1])
            self.assertRaises(pc.Denied, ready.assess, root, pin, {})
