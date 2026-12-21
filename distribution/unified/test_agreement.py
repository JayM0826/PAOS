"""Only synthesized check results. / 只使用合成检查结果。"""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

from . import agreement as g


class Agreement(unittest.TestCase):
    def setUp(self):
        self.pin = "b" * 64
        root = Path.cwd()
        self.inputs = (root/"image", root/"cold", root/"duration", self.pin)
        self.pc = self.enterContext(patch.object(g.pc_preflight, "preflight"))
        self.pc.return_value = dict(result="verified", manifest_sha256=self.pin,
                                    activation_allowed=False, physical_evidence="not_run",
                                    profiles=["edge", "full", "micro"],
                                    images=[dict(profile=x) for x in ("full", "edge")])
        self.volumes = self.enterContext(patch.object(g.reconcile, "diagnose"))
        self.volumes.return_value = dict(state="checkpoint_match", automatic_retry=False)
        self.records = self.enterContext(patch.object(g.continuity, "verify"))
        self.records.return_value = dict(declared_build=self.pin, consistency="matched",
                                         authenticity="unverified", system_cases_run=0)

    def test_no_authority(self):
        result = g.inspect(*self.inputs)
        self.assertEqual(self.volumes.call_count, 2)
        self.records.assert_called_once_with(*self.inputs[1:])
        for field in ("permission_to_start", "activation_allowed", "automatic_retry"):
            self.assertIs(result[field], False)

    def test_nested_inputs(self):
        with self.assertRaises(g.Mismatch):
            g.inspect(self.inputs[0]/"x", *self.inputs[:2], self.pin)
        self.pc.assert_not_called()

    def test_one_incomplete_pair(self):
        self.volumes.side_effect = [self.volumes.return_value,
                                    dict(state="pending", automatic_retry=False)]
        with self.assertRaises(g.Mismatch):
            g.inspect(*self.inputs)
        self.records.assert_not_called()

    def test_one_profile(self):
        self.pc.return_value["images"].pop()
        with self.assertRaises(g.Mismatch):
            g.inspect(*self.inputs)

    def test_pc_only_manifest(self):
        self.pc.return_value["profiles"] = ["edge", "full"]
        with self.assertRaises(g.Mismatch):
            g.inspect(*self.inputs)
        self.volumes.assert_not_called()

    def test_substitution(self):
        self.records.return_value["declared_build"] = "a" * 64
        with self.assertRaises(g.Mismatch):
            g.inspect(*self.inputs)

    def test_redaction(self):
        self.pc.side_effect = OSError("private-folder")
        with patch.object(g.sys, "argv", ["test", *map(str, self.inputs)]), redirect_stderr(StringIO()) as err:
            self.assertEqual(g.main(), 1)
            self.assertNotIn("private-folder", err.getvalue())
