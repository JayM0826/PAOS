"""Synthetic account boots, including failures that still print PASS."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import uuid

import accounts


def denial(code, message, retryable=False):
    return dict(code=code, message=message, retryable=retryable, correlation_id="corr:client-1")


class AccountBoot(unittest.TestCase):
    def setUp(self):
        self.boot = uuid.uuid4()
        first = dict(run_id="run:boot", invocation_id="inv:boot", replayed=False,
                     result=dict(simulated=True, temperature=25.3, unit="celsius"))
        charged = dict(consumed_calls=1, completed_invocations=1, audit_records=3, revoked_grants=0)
        self.records = dict(
            start=accounts.PROFILE,
            initial=dict(charged, consumed_calls=0, completed_invocations=0, audit_records=1),
            first=first, charged=charged,
            server=denial("PERMISSION_DENIED", accounts.SERVER),
            other=denial("UNAVAILABLE", accounts.OTHER, True),
            unchanged=charged.copy(), probe=dict(boot=str(self.boot), read="EOF"),
            retry=dict(first, replayed=True),
            replayed=dict(charged, audit_records=4),
            revoked=denial("REVOKED", "Local invocation failed."),
            finish=accounts.PROFILE.copy(), final=dict(charged, audit_records=6, revoked_grants=1))

    def test_serial(self):
        for arch, suffix, firmware in (("x86_64", "amd64", "pc"), ("aarch64", "arm64", "none")):
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "target.json").write_bytes(b"{}")
                (root / "inputs.txt").write_text(
                    f"Boot payloads: paos-lab-image-2\nGuest kernel: 6-cloud-{suffix}\n")
                lines = [f"PAOS_BOOT_ID {self.boot}", f"PAOS_ARCH {arch}",
                         f"PAOS_KERNEL 6-cloud-{suffix}",
                         "PAOS_TARGET_SHA256 " + hashlib.sha256(b"{}").hexdigest(),
                         f"PAOS_FIRMWARE {firmware}"]
                lines.extend(f"PAOS_JSON {k} {json.dumps(v)}" for k, v in self.records.items())
                lines.append("PAOS_PASS accounts")
                path = root / "accounts.log"
                path.write_text("\n".join(lines))
                accounts.verify_accounts(arch, root)
                for invalid in (
                    [line for line in lines if not line.startswith("PAOS_JSON probe ")],
                    [f"PAOS_BOOT_ID {uuid.uuid4()}", *lines[1:]],
                ):
                    path.write_text("\n".join(invalid))
                    with self.assertRaises(RuntimeError):
                        accounts.verify_accounts(arch, root)
                lines.insert(6, lines[5])
                path.write_text("\n".join(lines))
                with self.assertRaises(RuntimeError):
                    accounts.verify_accounts(arch, root)

    def test_handshake_error_cannot_replace_current_eof(self):
        without = self.records.copy()
        del without["probe"]
        with self.assertRaises(RuntimeError):
            accounts.check(without, self.boot)
        for change in (dict(read="timeout"), dict(read="data"), dict(read="connect failed"),
                       dict(byte=0), dict(boot=str(uuid.uuid4()))):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                accounts.check(dict(without, probe=dict(self.records["probe"], **change)), self.boot)

    def test_exact_readings(self):
        for reading in (dict(temperature=25.3, simulated=True),
                        dict(temperature=25.3, simulated=True, unit="fahrenheit"),
                        dict(temperature=25.3, simulated=True, unit="celsius", extra=0),
                        dict(temperature=25.3, simulated=1, unit="celsius")):
            for keys in (("first", "retry"), ("retry",)):
                records = self.records.copy()
                for key in keys:
                    records[key] = dict(records[key], result=reading)
                with self.subTest(reading=reading, keys=keys), self.assertRaises(RuntimeError):
                    accounts.check(records, self.boot)

    def test_false_success(self):
        for key, changes in [
            ("finish", dict(client=1101)), ("finish", dict(read="OK")),
            ("server", dict(code="UNAVAILABLE")), ("other", dict(message="timeout")),
            ("unchanged", dict(audit_records=4)), ("retry", dict(replayed=False)),
            ("retry", dict(invocation_id="inv:other")), ("replayed", dict(consumed_calls=2)),
            ("revoked", dict(result={})), ("final", dict(completed_invocations=2)),
            ("initial", dict(consumed_calls=True)),
        ]:
            with self.subTest(key=key, changes=changes), self.assertRaises(RuntimeError):
                accounts.check({**self.records, key: dict(self.records[key], **changes)}, self.boot)
