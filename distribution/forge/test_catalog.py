"""Host-only plan tests. / 仅验证宿主端计划。"""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest

from distribution.forge.catalog import resolve, selections


ROOT = Path(__file__).resolve().parents[2]
DESKTOP = ("full", "qemu-x86_64", "desktop", "panel")
SERVER = ("full", "qemu-x86_64", "server", "none")
COLLECTOR = ("edge", "qemu-x86_64", "collector", "none")
INDICATOR = ("micro", "mps2-an385", "indicator", "none")
PC = ("full", "x86_64-pc", "desktop", "panel")
SUPPORTED = (DESKTOP, SERVER, COLLECTOR, INDICATOR, PC)
FIELDS = ("profile", "target", "role", "ui")


class CatalogTests(unittest.TestCase):
    def test_exact_matrix(self):
        expected = [dict(zip(FIELDS, row)) for row in SUPPORTED]
        self.assertCountEqual(selections(), expected)
        for key in itertools.product(*(set(column) for column in zip(*SUPPORTED))):
            with self.subTest(key=key):
                if key not in SUPPORTED:
                    with self.assertRaises(ValueError):
                        resolve(*key)
                    continue
                selection = dict(zip(FIELDS, key))
                plan = resolve(**selection)
                self.assertEqual({k: plan[k] for k in FIELDS}, selection)
                self.assertEqual(plan["conformance"], "unverified")
                self.assertEqual(json.loads(json.dumps(plan)), plan)
                for field in ("drivers", "components", "required_behaviors"):
                    self.assertTrue(plan[field])
                    self.assertEqual(len(set(plan[field])), len(plan[field]))

    def test_profile_obligations_independent_of_target_and_ui(self):
        contract = json.loads((ROOT / "spec/contract.json").read_text(encoding="utf-8"))
        for key in SUPPORTED:
            profile = contract["profiles"][key[0]]
            required = set(resolve(*key)["required_behaviors"])
            self.assertLessEqual(set(profile["required_features"]), required)
            self.assertFalse(required.intersection(profile["optional_features"]))
            self.assertLessEqual({"local_authorization", "revocation", "safe_offline"}, required)
        full = resolve(*DESKTOP)["required_behaviors"]
        self.assertEqual(full, resolve(*SERVER)["required_behaviors"])
        self.assertEqual(full, resolve(*PC)["required_behaviors"])
        self.assertIn("trusted_consent", full)
        self.assertNotIn("panel", full)
        edge = resolve(*COLLECTOR)["required_behaviors"]
        self.assertIn("task.recover", edge)
        self.assertNotIn("domain.manage", edge)
        micro = resolve(*INDICATOR)["required_behaviors"]
        self.assertIn("firmware.boundary", micro)
        self.assertNotIn("event.publish", micro)

    def test_runtime_sets(self):
        for key, node in ((SERVER, ["server", "paos", "cli-libraries"]), (COLLECTOR, ["edge"])):
            plan = resolve(*key)
            self.assertEqual(plan["kernel"], "linux")
            self.assertEqual(plan["components"], ["init", "busybox", *node])
            self.assertEqual(plan["drivers"], ["serial8250"])
        desktop = resolve(*DESKTOP)
        self.assertEqual(desktop["components"], ["init", "busybox", "desktop", "panel"])
        self.assertIn("bochs", desktop["drivers"])
        pc = resolve(*PC)
        self.assertEqual(pc["components"],
                         ["grub-efi", "init", "busybox", "guest", "sessiond", "paos", "cli-libraries"])
        self.assertIn("usb_storage", pc["drivers"])
        self.assertNotIn("usb_storage", desktop["drivers"])

    def test_only_micro_diagnostics_can_be_trimmed(self):
        plan = resolve(*INDICATOR)
        self.assertEqual(plan["kernel"], "bare-metal")
        self.assertEqual(plan["drivers"], ["cmsdk-uart"])
        self.assertEqual(plan["components"], ["indicator", "diagnostics"])
        self.assertEqual(resolve(*INDICATOR, omit=["diagnostics"]),
                         plan | {"components": ["indicator"]})
        for key in SUPPORTED:
            original = resolve(*key)
            protected = [original["kernel"], *original["drivers"], *original["required_behaviors"],
                         *(name for name in original["components"] if name != "diagnostics")]
            for name in protected:
                with self.subTest(key=key, name=name), self.assertRaisesRegex(ValueError, "required"):
                    resolve(*key, omit=(name,))
            if key != INDICATOR:
                with self.assertRaises(ValueError):
                    resolve(*key, omit=["diagnostics"])

    def test_invalid_inputs(self):
        for i in range(len(FIELDS)):
            for bad in (None, False, [], {}, "FULL", "", "none ", "../panel", "panel\0"):
                key = list(DESKTOP)
                key[i] = bad
                with self.assertRaises(ValueError):
                    resolve(*key)
        for omit in (None, "diagnostics", {}, set(), [None], [[]], [False], ["unknown"],
                     ["diagnostics", "diagnostics"], ["diagnostics", "revocation"]):
            with self.subTest(omit=omit), self.assertRaises(ValueError):
                resolve(*INDICATOR, omit=omit)

    def test_results_do_not_mutate_catalog(self):
        selections()[0].clear()
        self.assertTrue(selections()[0])
        plan = resolve(*INDICATOR)
        for field in ("drivers", "components", "required_behaviors"):
            plan[field].clear()
            self.assertTrue(resolve(*INDICATOR)[field])

    def test_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, "-B", "-m", "distribution.forge.catalog", *args],
                                  cwd=ROOT, text=True, capture_output=True, timeout=10)

        args = ["plan", "--profile", "micro", "--target", "mps2-an385",
                "--role", "indicator", "--ui", "none"]
        listed = run("list")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(json.loads(listed.stdout), selections())
        trimmed = run(*args, "--omit", "diagnostics")
        self.assertEqual(trimmed.returncode, 0, trimmed.stderr)
        self.assertEqual(json.loads(trimmed.stdout), resolve(*INDICATOR, omit=("diagnostics",)))
        for invalid in (args[:-2], args + ["--role", "indicator"], args + ["--omit", "safe_offline"],
                        args + ["--omit", "diagnostics", "--omit", "indicator"], args[:-1] + ["panel"]):
            result = run(*invalid)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse(result.stdout)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
