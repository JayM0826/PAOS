"""Synthetic offline replay, both lab targets / 双架构合成回放，无实机或推理。"""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

import lab_target
import route_audit
import test_console


ARCHES = ("x86_64", "aarch64")
PREFIX = "PAOS_REPLY route "


class RouteAuditTest(unittest.TestCase):
    def setUp(self):
        fixture = test_console.ConsoleTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.root = fixture.root
        self.logs = [self.root / f"console-{phase}.log" for phase in ("first", "resume")]

    def prepare(self, arch):
        # Keep the complete console fixture, replacing its placeholder manifest.
        self.fixture.prepare(arch)
        target = lab_target.canonical(lab_target.load_target(arch))
        (self.root / "target.json").write_bytes(target)
        for path in self.logs:
            path.write_bytes(path.read_bytes().replace(
                hashlib.sha256(b"{}").hexdigest().encode(),
                hashlib.sha256(target).hexdigest().encode()))

    def cli(self, arch, *options):
        return subprocess.run(
            [sys.executable, "-B", str(Path(route_audit.__file__)), arch, str(self.root), *options],
            capture_output=True, timeout=15)

    def test_cli(self):
        for arch in ARCHES:
            self.prepare(arch)
            run = self.cli(arch)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout), dict(
                arch=arch, boots=2, selected="compact", compact_score=50, context_score=83,
                dispatches=1, limited="NO_MATCH", limited_dispatches=0, charge=0,
                precise_selected="context", precise_dispatches=[1, 1]))
            self.logs[1].write_bytes(b"private-marker")
            run = self.cli(arch)
            self.assertEqual(run.returncode, 1)
            self.assertEqual(run.stdout, b"")
            self.assertNotIn(b"private-marker", run.stderr)
            self.assertNotIn(b"Traceback", run.stderr)

    def reject(self, arch):
        with self.assertRaises((RuntimeError, ValueError)):
            route_audit.audit(arch, self.root)

    def test_legacy_requires_explicit_complete_old_dialogue(self):
        for arch in ARCHES:
            self.prepare(arch)
            with self.assertRaises(RuntimeError):
                route_audit.audit(arch, self.root, legacy=True)
            for log in self.logs:
                lines = log.read_text().splitlines()
                _, _, short, full = [i for i, line in enumerate(lines) if line.startswith(PREFIX)]
                del lines[short - 1:full + 1]
                log.write_bytes("\n".join(lines).encode())
                self.reject(arch)
            legacy = self.cli(arch, "--legacy")
            self.assertEqual(legacy.returncode, 0, legacy.stderr)
            self.assertEqual(json.loads(legacy.stdout), dict(
                arch=arch, boots=2, selected="compact", compact_score=50, context_score=83,
                dispatches=1, limited="NO_MATCH", limited_dispatches=0, charge=0))

    def test_precise_scores_match_fixed_standard_and_each_other(self):
        for arch in ARCHES:
            self.prepare(arch)
            originals = [p.read_text().splitlines() for p in self.logs]
            for positions in [(2,), (3,), (2, 3)]:
                for original, path in zip(originals, self.logs):
                    lines = original.copy()
                    routes = [i for i, line in enumerate(lines) if line.startswith(PREFIX)]
                    for position in positions:
                        i = routes[position]
                        value = json.loads(lines[i][len(PREFIX):])
                        lines[i] = PREFIX + json.dumps(dict(value, context_score=66))
                    path.write_bytes("\n".join(lines).encode())
                self.reject(arch)

    def test_missing_empty_and_wrong_inputs(self):
        for arch, other in zip(ARCHES, reversed(ARCHES)):
            self.prepare(arch)
            self.reject(other)
            for path in (*self.logs, self.root / "target.json", self.root / "inputs.txt"):
                original = path.read_bytes()
                path.unlink()
                self.reject(arch)
                path.write_bytes(b"")
                self.reject(arch)
                path.write_bytes(original)
            (self.root / "target.json").write_bytes(lab_target.canonical(lab_target.load_target(other)))
            self.reject(arch)
            self.prepare(arch)
            (self.root / "inputs.txt").write_bytes(b"Guest kernel: missing-version")
            self.reject(arch)

    def test_boot_binding_and_completeness(self):
        for arch in ARCHES:
            self.prepare(arch)
            first, resumed = [p.read_text().splitlines() for p in self.logs]
            i = next(i for i, line in enumerate(resumed) if line.startswith(PREFIX))
            for index, replacement in [
                    (0, first[0]), (0, resumed[0] + " extra"), (1, "PAOS_ARCH other"),
                    (2, resumed[2] + "x"), (3, resumed[3] + "0"), (4, "PAOS_FIRMWARE efi"),
                    (i, resumed[i + 2]), (i + 4, "PAOS_REPLY rejected {}"),
                    (-1, first[-1])]:
                changed = resumed.copy()
                changed[index] = replacement
                self.logs[1].write_bytes("\n".join(changed).encode())
                self.reject(arch)
            for changed in (resumed[:-1], resumed[:i] + resumed[i+2:],
                            resumed[:i] + resumed[i-1:i+1] + resumed[i:]):
                self.logs[1].write_bytes("\n".join(changed).encode())
                self.reject(arch)

    def test_decisions_and_replay(self):
        for arch in ARCHES:
            self.prepare(arch)
            originals = [p.read_text().splitlines() for p in self.logs]
            success, limited, *precise = [json.loads(line[len(PREFIX):]) for line in originals[0]
                                          if line.startswith(PREFIX)]
            result = success["result"]
            context = dict(success, compact_score=33, context_score=66, selected="context",
                           result=dict(result, profile="context", estimated_kib=8192))

            def write(index, good, denied):
                rated = json.loads(good)
                rest = [json.dumps(dict(value, compact_score=rated["compact_score"],
                                        context_score=rated["context_score"],
                                        result=dict(value["result"], elapsed_us=index + 3)))
                        for value in precise]
                replies = iter((good, denied, *rest))
                lines = [PREFIX + next(replies) if line.startswith(PREFIX) else line
                         for line in originals[index]]
                self.logs[index].write_bytes("\n".join(lines).encode())

            # Mutate both boots together so equality alone cannot pass the test.
            variants = [dict(success, **change) for change in (
                dict(dispatches=True), dict(dispatches=2), dict(charge=False),
                dict(compact_score=50.0), dict(context_score=90), dict(context_score=True),
                dict(standard="other"), dict(budget_kib=8192.0), dict(selected="context"))]
            variants += [dict(context, compact_score=n) for n in (49, 50)]
            variants += [dict(context, context_score=33)]
            variants += [dict(success, result=dict(result, **change)) for change in (
                dict(elapsed_us=False), dict(elapsed_us=-1), dict(elapsed_us=2000000),
                dict(estimated_kib=8192), dict(profile="context"), dict(label="task"))]
            pairs = [(json.dumps(value), json.dumps(limited)) for value in variants]
            pairs += [(json.dumps(success), json.dumps(dict(limited, **change))) for change in (
                dict(dispatches=1), dict(dispatches=False), dict(charge=0.0),
                dict(result=result), dict(compact_score=50))]
            pairs.append(('{"charge": 0, ' + json.dumps(success)[1:], json.dumps(limited)))
            for case, pair in enumerate(pairs):
                with self.subTest(arch=arch, case=case):
                    for index in range(2):
                        write(index, *pair)
                    self.reject(arch)

            for index in range(2):
                observed = dict(success, compact_score=100, context_score=100)
                write(index, json.dumps(observed), json.dumps(limited))
            self.assertEqual(route_audit.audit(arch, self.root)["selected"], "compact")
            write(0, json.dumps(success), json.dumps(limited))
            for other in (dict(success, compact_score=66), context):
                write(1, json.dumps(other), json.dumps(limited))
                self.reject(arch)
            for index in range(2):
                timed = dict(context, result=dict(context["result"], elapsed_us=index * 1999999))
                write(index, json.dumps(timed), json.dumps(limited))
            self.assertEqual(route_audit.audit(arch, self.root)["selected"], "context")


if __name__ == "__main__":
    unittest.main()
