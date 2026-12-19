"""Offline synthetic records, no emulator."""
import hashlib
import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

import console_driver as driver
from test_cancel_evidence import cancel_pair
from test_due_evidence import due_pair
from test_plan_evidence import plan_pair
from test_snapshot_evidence import snapshot_pair


def status(calls, audit, revoked=0):
    return dict(consumed_calls=calls, completed_invocations=calls,
                audit_records=audit, grants=1, revoked_grants=revoked)


class ConsoleTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "target.json").write_bytes(b"{}")

    def prepare(self, arch):
        firmware, suffix = ("pc", "amd64") if arch == "x86_64" else ("none", "arm64")
        (self.root / "inputs.txt").write_text(
            f"Boot payloads: paos-lab-image-2\nGuest kernel: 6-cloud-{suffix}\n")
        task = dict(run_id="run:boot", invocation_id="inv:boot", run_status="succeeded",
                    invocation_status="succeeded")
        queued = dict(run_id="run:boot", invocation_id=None, run_status="queued")
        saved = dict(run_id="run:boot", invocation_id="inv:boot", replayed=False,
                     result=dict(simulated=True, temperature=25.3))
        replay = dict(saved, replayed=True)
        denied = dict(code="REVOKED", message="Local invocation failed.",
                      retryable=False, correlation_id="corr:client-1800000000000000000")
        staged, dispatched = due_pair()
        canceled, frozen = cancel_pair()
        stopped, completed = plan_pair()
        partial, comparisons = snapshot_pair(stopped, completed)
        system = dict(arch=arch, uid=65534, cpu_count=2, mem_total_kib=493568,
                      mem_available_kib=382976, state_total_kib=61440, state_available_kib=53248)
        service = dict(mode="LOCAL_SIMULATION_ONLY", capabilities=[
            dict(domain_id="domain:demo", capability_id="cap:mock-temperature",
                 provider_id="principal:mock-sensor", version="1.0.0")])
        initial, resumed = status(0, 1), status(1, 3)
        intents = [dict(mode="LOCAL_INTENT", profile="context", label=label,
                        elapsed_us=42, budget_kib=8192, estimated_kib=8192)
                   for label in ("system", "task")]
        routed = dict(mode="LOCAL_ROUTE", operation="standard", standard="status-v1",
                      compact_score=50, context_score=83, budget_kib=8192, selected="compact",
                      reason="ELIGIBLE", dispatches=1, charge=0,
                      result=dict(intents[0], profile="compact", estimated_kib=4096))
        limited = dict(mode="LOCAL_ROUTE", operation="standard", reason="NO_MATCH",
                       dispatches=0, charge=0, budget_kib=1024)
        precise = [dict(routed, operation="precise", selected="context", result=value)
                   for value in intents]
        responses = iter([initial, system, service, initial,
                          initial, status(0, 1), queued, saved, task, *intents, routed, limited,
                          *precise, staged,
                          canceled, stopped, partial, status(1, 3),
                          resumed, system, service, resumed,
                          resumed, task, replay, replay, status(1, 5),
                          dict(grant_id="grant:boot", status="revoked"), denied, denied,
                          *intents, routed, limited, *precise, dispatched, frozen, completed, comparisons,
                          status(1, 8, 1)])
        for phase, steps in driver.SESSIONS:
            lines = [f"PAOS_BOOT_ID {uuid.uuid4()}", f"PAOS_ARCH {arch}",
                     f"PAOS_KERNEL 6-cloud-{suffix}",
                     "PAOS_TARGET_SHA256 " + hashlib.sha256(b"{}").hexdigest(),
                     f"PAOS_FIRMWARE {firmware}"]
            for _, kind in steps:
                if kind in ("missing", "rejected", "quit"):
                    value = None
                else:
                    last = value = next(responses)
                lines.extend([driver.READY, f"PAOS_REPLY {kind} " + json.dumps(value)])
            lines.extend(["PAOS_JSON after " + json.dumps(last), "PAOS_PASS " + phase])
            path = self.root / (phase + ".log")
            path.write_text("\n".join(lines))
        return path

    def test_both_targets(self):
        for arch in ("x86_64", "aarch64"):
            self.prepare(arch)
            driver.verify_console(arch, self.root)

    def test_coordinated_initial_permission_tampering(self):
        for arch in ("x86_64", "aarch64"):
            for phase, count in (("console-first", 4), ("console-resume", 3)):
                for key, value in (("grants", 2), ("revoked_grants", 1)):
                    with self.subTest(arch=arch, phase=phase, key=key):
                        self.prepare(arch)
                        path = self.root / (phase + ".log")
                        lines = path.read_text().splitlines()
                        prefix = "PAOS_REPLY status "
                        changed = 0
                        for i, line in enumerate(lines):
                            if line.startswith("PAOS_REPLY task "):
                                break
                            if line.startswith(prefix):
                                payload = json.loads(line[len(prefix):])
                                payload[key] = value
                                lines[i] = prefix + json.dumps(payload)
                                changed += 1
                        self.assertEqual(changed, count)
                        path.write_text("\n".join(lines))
                        with self.assertRaisesRegex(RuntimeError, "unexpected initial permissions"):
                            driver.verify_console(arch, self.root)

    def test_inspection_exchange_and_tampering(self):
        for arch in ("x86_64", "aarch64"):
            for phase, steps in driver.SESSIONS:
                self.prepare(arch)
                path = self.root / (phase + ".log")
                lines = path.read_text().splitlines()
                sent = []
                driver.exchange(iter(lines), sent.append, phase, steps)
                self.assertEqual(sent[:6], [b"status\n", b"system extra\n", b"system\n",
                                            b"serviceX\n", b"service\n", b"status\n"])
                replies = [i for i, line in enumerate(lines) if line.startswith("PAOS_REPLY ")]
                before, bad_system, system, bad_service, service, after, initial = replies[:7]
                self.assertEqual(lines[bad_system], "PAOS_REPLY rejected null")
                self.assertEqual(lines[bad_service], "PAOS_REPLY rejected null")
                other = "aarch64" if arch == "x86_64" else "x86_64"
                for index, old, new in [
                        (before, '"revoked_grants": 0', '"revoked_grants": 1'),
                        (bad_system, "null", "{}"), (bad_service, "null", "{}"),
                        (system, arch, other), (system, "65534", "0"),
                        (system, '"cpu_count": 2', '"cpu_count": true'),
                        (service, "principal:mock-sensor", "principal:other"),
                        (after, '"grants": 1', '"grants": 2'),
                        (initial, '"grants": 1', '"grants": 2')]:
                    with self.subTest(arch=arch, phase=phase, index=index, field=old):
                        copy = lines.copy()
                        self.assertIn(old, copy[index])
                        copy[index] = copy[index].replace(old, new, 1)
                        path.write_text("\n".join(copy))
                        with self.assertRaises(RuntimeError):
                            driver.verify_console(arch, self.root)

    def test_ask_exchange_and_tampering(self):
        prefix = "PAOS_REPLY intent "
        for phase, steps in driver.SESSIONS:
            self.prepare("x86_64")
            path = self.root / (phase + ".log")
            lines = path.read_text(encoding="ascii").splitlines()
            sent = []
            driver.exchange(iter(lines), sent.append, phase, steps)
            start = sent.index(b"ask show memory usage\n")
            self.assertEqual(sent[start:start + 4], [
                b"ask show memory usage\n", "ask 查看任务进度\n".encode("utf-8"),
                b"ask \x00x\n", b"ask \n"])
            first, second = [i for i, line in enumerate(lines) if line.startswith(prefix)]
            good = json.loads(lines[first][len(prefix):])
            lines[first] = prefix + json.dumps(dict(good, elapsed_us=1_999_999))
            path.write_text("\n".join(lines), encoding="ascii")
            with patch("builtins.print") as output:
                driver.verify_console("x86_64", self.root)
            reports = [call.args[0] for call in output.call_args_list
                       if call.args[0].startswith(f"intent x86_64 {phase} ")]
            self.assertEqual(len(reports), 2)
            self.assertEqual(json.loads(reports[0].split(" ", 3)[3]), dict(good, elapsed_us=1_999_999))
            variants = [(first, prefix + json.dumps(dict(good, **change))) for change in [
                dict(label="task"), dict(profile="compact"), dict(mode="other"),
                dict(text="show memory usage"), dict(elapsed_us=True), dict(elapsed_us=-1),
                dict(elapsed_us=2_000_000), dict(elapsed_us=2_000_001),
                dict(budget_kib=8192.0), dict(estimated_kib=8192.0), dict(budget_kib=4096)]]
            variants.extend([(second, lines[first]), (first, prefix + "{}"),
                             (second + 2, "PAOS_REPLY rejected {}"),
                             (second + 4, "PAOS_REPLY rejected false")])
            for case, (index, reply) in enumerate(variants):
                with self.subTest(phase=phase, case=case):
                    copy = lines.copy()
                    copy[index] = reply
                    path.write_text("\n".join(copy), encoding="ascii")
                    with self.assertRaises(RuntimeError):
                        driver.verify_console("x86_64", self.root)

    def test_route_exchange_and_tampering(self):
        prefix = "PAOS_REPLY route "
        for arch in ("x86_64", "aarch64"):
            for phase, steps in driver.SESSIONS:
                self.prepare(arch)
                path = self.root / (phase + ".log")
                lines = path.read_text(encoding="ascii").splitlines()
                sent = []
                driver.exchange(iter(lines), sent.append, phase, steps)
                start = sent.index(b"route show memory usage\n")
                self.assertEqual(sent[start:start + 3], [
                    b"route show memory usage\n", b"limit show memory usage\n", b"route \n"])
                i, j, _, _ = [k for k, line in enumerate(lines) if line.startswith(prefix)]
                good, limited = [json.loads(lines[k][len(prefix):]) for k in (i, j)]
                result = good["result"]
                context = dict(good, selected="context",
                               result=dict(result, profile="context", estimated_kib=8192))
                lines[i] = prefix + json.dumps(dict(context, compact_score=33, context_score=50))
                driver.exchange(iter(lines), sent.append, phase, steps)
                lines[i] = prefix + json.dumps(good)
                variants = [(i, context), (i, dict(context, compact_score=33, context_score=33)),
                            (i, dict(context, compact_score=49, context_score=50)),
                            (i, dict(context, compact_score=33, context_score=90)),
                            (i, dict(good, compact_score=99)),
                            (i, dict(good, context_score=90)),
                            (i, dict(good, context_score=False)),
                            (j, result), (j + 2, limited)]
                variants.extend((i, dict(good, **change)) for change in [
                    dict(operation="precise"), dict(standard="status-v2"), dict(allowed=True),
                    dict(dispatches=True), dict(charge=False), dict(budget_kib=8192.0),
                    dict(compact_score=49), dict(compact_score=50.0), dict(context_score=True),
                    dict(context_score=101), dict(context_score=-1), dict(selected="context"),
                    dict(reason="NO_MATCH"), dict(result=None)])
                variants.extend((i, dict(good, result=dict(result, **change))) for change in [
                    dict(profile="context"), dict(estimated_kib=8192), dict(budget_kib=4096),
                    dict(label="task"), dict(elapsed_us=False), dict(elapsed_us=2_000_000),
                    dict(text="unexpected")])
                variants.extend((j, dict(limited, **change)) for change in [
                    dict(result=result), dict(dispatches=1), dict(dispatches=False),
                    dict(charge=0.0), dict(budget_kib=8192), dict(reason="ELIGIBLE")])
                for case, (index, payload) in enumerate(variants):
                    with self.subTest(arch=arch, phase=phase, case=case):
                        copy = lines.copy()
                        copy[index] = ("PAOS_REPLY rejected " if index > j else prefix) + json.dumps(payload)
                        with self.assertRaises(RuntimeError):
                            driver.exchange(iter(copy), sent.append, phase, steps)

    def test_precise_exchange_and_tampering(self):
        prefix = "PAOS_REPLY route "
        full = "查看任务进度".encode().ljust(96)
        for arch in ("x86_64", "aarch64"):
            for phase, steps in driver.SESSIONS:
                self.prepare(arch)
                path = self.root / (phase + ".log")
                lines = path.read_text(encoding="ascii").splitlines()
                sent = []
                driver.exchange(iter(lines), sent.append, phase, steps)
                self.assertEqual(sent[-24:-19], [
                    b"precise show memory usage\n", b"precise \n", b"precise \0x\n",
                    b"precise " + full + b"x\n", b"precise " + full + b"\n"])
                standard, limited, short, boundary = [i for i, line in enumerate(lines)
                                                       if line.startswith(prefix)]
                value = json.loads(lines[short][len(prefix):])
                result = value["result"]
                driver.check_route(dict(value, context_score=66), "precise show memory usage")
                variants = [
                    (standard, lines[short]), (short, lines[standard]), (short, lines[limited]),
                    (short, lines[boundary]), (boundary, lines[short]), (short + 2, lines[short]),
                    (short + 4, "PAOS_REPLY rejected false"), (boundary - 2, lines[boundary]),
                    (boundary, "PAOS_REPLY rejected null"),
                ]
                variants.extend((short, prefix + json.dumps(dict(value, **change))) for change in [
                    dict(operation="standard"), dict(selected="compact"), dict(context_score=50),
                    dict(context_score=67), dict(context_score=66.0), dict(compact_score=False),
                    dict(dispatches=True), dict(charge=1), dict(budget_kib=4096),
                    dict(selected="compact", result=dict(result, profile="compact", estimated_kib=4096)),
                    dict(result=dict(result, estimated_kib=4096)), dict(result=dict(result, text="private")),
                ])
                for i, (position, reply) in enumerate(variants):
                    with self.subTest(arch=arch, phase=phase, case=i):
                        changed = lines.copy()
                        changed[position] = reply
                        with self.assertRaises(RuntimeError):
                            driver.exchange(iter(changed), sent.append, phase, steps)

    def test_due_exchange_and_tampering(self):
        prefix = "PAOS_REPLY due "
        for arch in ("x86_64", "aarch64"):
            for phase, steps in driver.SESSIONS:
                self.prepare(arch)
                path = self.root / (phase + ".log")
                lines = path.read_text().splitlines()
                sent = []
                driver.exchange(iter(lines), sent.append, phase, steps)
                self.assertEqual(sent[-19:-15], [
                    b"due extra\n", b"du\0e\n", b"due\n", b"due\n"])
                i, = [n for n, line in enumerate(lines) if line.startswith(prefix)]
                due = json.loads(lines[i][len(prefix):])
                if phase == "console-first":
                    due["totals"]["consumed_calls"] = False
                else:
                    due["retry"]["plans"] = due["run"]["plans"]
                self.check_probe_variants(arch, phase, path, lines, i, prefix + json.dumps(due))

    def test_cancel_exchange_and_tampering(self):
        prefix = "PAOS_REPLY cancel "
        for arch in ("x86_64", "aarch64"):
            for phase, steps in driver.SESSIONS:
                self.prepare(arch)
                path = self.root / (phase + ".log")
                lines = path.read_text().splitlines()
                sent = []
                driver.exchange(iter(lines), sent.append, phase, steps)
                self.assertEqual(sent[-15:-11], [
                    b"cancel extra\n", b"can\0cel\n", b"cancel\n", b"cancel\n"])
                i, = [n for n, line in enumerate(lines) if line.startswith(prefix)]
                frame = json.loads(lines[i][len(prefix):])
                if phase == "console-first":
                    frame["frozen"]["canceled"] = 1
                else:
                    frame["totals"]["consumed_calls"] = 2
                self.check_probe_variants(arch, phase, path, lines, i, prefix + json.dumps(frame))

    def check_probe_variants(self, arch, phase, path, lines, i, tampered):
        variants = [lines[:i] + [tampered] + lines[i + 1:],
                    lines[:i] + [lines[i].ljust(65536)] + lines[i + 1:]]
        for j in (i - 4, i - 2, i, i + 2):
            variants.append(lines[:j - 1] + lines[j + 1:])
            if j != i:
                self.assertEqual(lines[j], "PAOS_REPLY rejected null")
                variants.append(lines[:j] + [lines[i]] + lines[j + 1:])
        for case, records in enumerate(variants):
            with self.subTest(arch=arch, phase=phase, case=case), \
                    self.assertRaises(RuntimeError):
                path.write_text("\n".join(records))
                driver.verify_console(arch, self.root)

    def test_plan_exchange_and_tampering(self):
        for phase, steps in driver.SESSIONS:
            self.prepare("aarch64")
            path = self.root / (phase + ".log")
            lines = path.read_text().splitlines()
            sent = []
            driver.exchange(iter(lines), sent.append, phase, steps)
            self.assertEqual(sent[-11:], [
                b"snap\n", b"plan extra\n", b"pl\0an\n", b"plan\n", b"plan\n",
                b"snap extra\n", b"sn\0ap\n", b"snap\n", b"snap\n", b"status\n", b"quit\n"])
            prefix = "PAOS_REPLY plan "
            i, = [n for n, line in enumerate(lines) if line.startswith(prefix)]
            plan = json.loads(lines[i][len(prefix):])
            plan["totals"]["consumed_calls"] += 1
            for index, replacement in [(i, prefix + json.dumps(plan)),
                                       (i - 4, lines[i]), (i - 2, lines[i]),
                                       (i + 2, "PAOS_REPLY rejected {}")]:
                with self.subTest(phase=phase, index=index), self.assertRaises(RuntimeError):
                    copy = lines.copy()
                    copy[index] = replacement
                    path.write_text("\n".join(copy))
                    driver.verify_console("aarch64", self.root)

    def test_snapshot_exchange_and_tampering(self):
        prefix = "PAOS_REPLY snap "
        for phase, steps in driver.SESSIONS:
            self.prepare("x86_64")
            path = self.root / (phase + ".log")
            lines = path.read_text().splitlines()
            i, = [n for n, line in enumerate(lines) if line.startswith(prefix)]
            snap = json.loads(lines[i][len(prefix):])
            snap["after"]["audit_records"] += 1
            variants = [lines[:i - 1] + lines[i + 1:],
                        lines[:i] + [prefix + json.dumps(snap)] + lines[i + 1:]]
            for n, (verb, kind) in enumerate(steps):
                if verb.startswith("sn") and kind == "rejected":
                    index = 6 + 2 * n
                    self.assertEqual(lines[index], "PAOS_REPLY rejected null")
                    for reply in (lines[i], "PAOS_REPLY rejected {}"):
                        variants.append(lines[:index] + [reply] + lines[index + 1:])
            for case, records in enumerate(variants):
                with self.subTest(phase=phase, case=case), self.assertRaises(RuntimeError):
                    path.write_text("\n".join(records))
                    driver.verify_console("x86_64", self.root)

    def test_reject_corruption(self):
        path = self.prepare("x86_64")
        original = path.read_text()
        boot = (self.root / "console-first.log").read_text().splitlines()[0]
        for old, new in [(original.splitlines()[0], boot), ("25.3", "99"),
                         ("REVOKED", "UNAVAILABLE"), ('"replayed": true', '"replayed": false'),
                         (driver.READY, driver.READY + "\n" + driver.READY),
                         (driver.READY, "PAOS_READY 0"), ("PAOS_PASS", "echo PAOS_PASS")]:
            with self.subTest(new=new), self.assertRaises(RuntimeError):
                path.write_text(original.replace(old, new, 1))
                driver.verify_console("x86_64", self.root)

        # Preserve the original resume counter check after the two inspection statuses.
        lines = original.splitlines()
        i = [n for n, line in enumerate(lines) if line.startswith("PAOS_REPLY status ")][2]
        self.assertIn('"consumed_calls": 1', lines[i])
        lines[i] = lines[i].replace('"consumed_calls": 1', '"consumed_calls": 2')
        path.write_text("\n".join(lines))
        with self.assertRaises(RuntimeError):
            driver.verify_console("x86_64", self.root)

    def test_both_denials_are_closed_objects(self):
        path = self.prepare("x86_64")
        lines = path.read_text().splitlines()
        indices = [i for i, line in enumerate(lines) if line.startswith("PAOS_REPLY denial ")]
        self.assertEqual(len(indices), 2)
        for i in indices:
            prefix = "PAOS_REPLY denial "
            good = json.loads(lines[i][len(prefix):])
            bad = [dict(good, **extra) for extra in (
                {"receipt": {}}, {"result": 25.3}, {"retryable": 0}, {"retryable": True},
                {"message": "receipt"}, {"correlation_id": 123}, {"correlation_id": "unexpected"},
                {"code": ["REVOKED"]})]
            bad.extend({k: v for k, v in good.items() if k != key} for key in good)
            for payload in [json.dumps(item) for item in bad] + [
                    '{"message":"leak",' + json.dumps(good)[1:]]:
                with self.subTest(index=i, payload=payload), self.assertRaises(RuntimeError):
                    copy = lines.copy()
                    copy[i] = prefix + payload
                    path.write_text("\n".join(copy))
                    driver.verify_console("x86_64", self.root)

    def test_frame_boundaries(self):
        root = Path(__file__).parent
        init = (root / "init.sh").read_text()
        self.assertIn("stty raw -echo -icrnl -inlcr -igncr", init)
        self.assertIn("if [[ -t 0 ]]; then framing=cr", (root / "boot.sh").read_text())
        script = (root / "console.sh").read_text()
        self.assertIn('[ "$byte" != "$delimiter" ]', script)
        for mode, end, frames in (("lf", b"\n", [b"call\rextra\n", b"revoke\r\n"]),
                                  ("cr", b"\r", [b"call\nextra\r", b"revoke\n\r"])):
            self.assertIn(f"{mode}) delimiter={end.hex()}", script)
            # Run the actual frame loop with host byte utilities and no daemon.
            bash = "bash"
            if os.name == "nt":
                bash = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe"
            harness = """
busybox() {
    case "$1" in
        id) printf '65534\\n' ;;
        hexdump) /usr/bin/od -An -tx1 | /usr/bin/tr -d ' \\n' ;;
        dd|tr) "$@" ;;
        *) exit 94 ;;
    esac
}
paos() { exit 95; }
paos-locald() { exit 96; }
. ./console.sh
"""
            run = subprocess.run([bash, "-c", harness, "fixture", mode], cwd=root,
                                 input=b"".join(frames) + b"quit" + end,
                                 capture_output=True, timeout=30, check=True)
            replies = [line for line in run.stdout.splitlines() if line.startswith(b"PAOS_REPLY")]
            self.assertEqual(replies, [b"PAOS_REPLY rejected null"] * 2 + [b"PAOS_REPLY quit null"])

    def test_no_send_before_ready(self):
        self.prepare("x86_64")
        lines = (self.root / "console-first.log").read_text().splitlines()
        sent = []
        with self.assertRaises(RuntimeError):
            driver.exchange(iter(lines[:5] + ["call"]), sent.append, "console-first", driver.FIRST)
        self.assertEqual(sent, [])
        driver.exchange(iter(lines), sent.append, "console-first", driver.FIRST)
        self.assertIn(b"ca\0ll\n", sent)
        self.assertIn(b"call\rextra\n", sent)
        self.assertIn(b"revoke\r\n", sent)
        self.assertEqual(sent[-1], b"quit\n")

    def test_serial_framing_and_deadline(self):
        stream = Mock()
        with patch.object(driver.select, "select", return_value=([stream], [], [])), \
                patch.object(driver.os, "read", side_effect=[
                    b"noise\r\nPAOS_RE", b"ADY 65534\r\n", b"echo PAOS_PASS console-first\n"]):
            records = driver.serial(stream)
            self.assertEqual(next(records), driver.READY)
            with self.assertRaises(RuntimeError):
                next(records)
        with patch.object(driver.select, "select", return_value=([], [], [])):
            with self.assertRaises(TimeoutError):
                next(driver.serial(stream))

    def test_guest_allowlist_and_staging(self):
        root = Path(__file__).parent
        script = (root / "console.sh").read_text()
        for verb in ("task", "status", "call", "receipt", "revoke", "due", "cancel",
                     "plan", "snap", "quit"):
            self.assertIn(verb.encode().hex(), script)
        self.assertIn('as_user /bin/sh /console.sh', (root / "init.sh").read_text())
        self.assertIn('"$root/console.sh"', (root / "stage.sh").read_text())
        self.assertNotIn("eval", script.replace('field "$1" evaluated_at_utc ', ""))
