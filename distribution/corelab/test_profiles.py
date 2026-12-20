"""Profile comparison and rejection paths. / 运行规格行为比对与拒绝路径。"""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

from . import profiles


def observation(cut):
    return dict(enrollment=("b" if cut else "a") * 16, cut=cut, desktop=45000, server=46000,
                edge=1024 if cut else 8192, winner="server", status="LOW" if cut else "NORMAL")


class Comparison(unittest.TestCase):
    def test_both_modes_required(self):
        with (patch.object(profiles.evidence, "check", side_effect=[
                observation(False), profiles.evidence.RecordingError("cut rejected")]) as check,
              patch.object(profiles, "_compile") as compiler):
            with self.assertRaises(profiles.evidence.RecordingError):
                profiles.check("/cli", "normal", "cut")
            self.assertEqual(check.call_args_list, [call("normal", cut=False), call("cut", cut=True)])
            compiler.assert_not_called()

    def test_mixed_runs_require_distinct_enrollments(self):
        same = dict(observation(True), enrollment="a" * 16)
        with (patch.object(profiles.evidence, "check", side_effect=[observation(False), same]),
              patch.object(profiles, "_compile") as compiler):
            with self.assertRaises(RuntimeError):
                profiles.check("/cli", "normal", "cut")
            compiler.assert_not_called()

    def test_micro_rejects_bad_status_ack_and_overwrite(self):
        with patch.object(profiles.subprocess, "run") as execute:
            with self.assertRaises(RuntimeError):
                profiles._micro(Path("/binary"), "LOW\nSTOP")
            execute.assert_not_called()
            expected = b"READY MICRO\nDENIED\nDENIED\nACK 1 LOW\nDENIED\nDENIED\nBYE MICRO\n"
            for out, err in ((expected.replace(b"LOW", b"NORMAL"), b"LOW"),
                             (expected.replace(b"DENIED", b"ACK 1 LOW", 1), b"LOW"),
                             (expected, b"NORMAL"), (expected + b"ACK 1 LOW\n", b"LOW")):
                execute.return_value.stdout = out
                execute.return_value.stderr = err
                with self.assertRaises(RuntimeError):
                    profiles._micro(Path("/binary"), "LOW")


@unittest.skipUnless(sys.platform == "linux" and os.environ.get("PAOS_CORE_CLI"),
                     "use Linux with PAOS_CORE_CLI")
class NativeProfiles(unittest.TestCase):
    def setUp(self):
        self.cli = os.environ["PAOS_CORE_CLI"]
        self.folder = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.binary = profiles._compile(self.folder)

    def test_native_contract_both_statuses(self):
        for i, state in enumerate(("NORMAL", "LOW")):
            row = observation(bool(i))
            result = profiles._replay(self.cli, self.folder / f"{i}.db", row, self.binary)
            self.assertEqual(result, dict(cut=bool(i), winner="server", steps=5, ack="ACK 1 " + state))

    def test_missing_task_is_not_proof_of_revocation(self):
        with patch.object(profiles.Session, "reject", side_effect=["denied", "missing"]) as reject:
            with self.assertRaisesRegex(RuntimeError, "profile behavior mismatch"):
                profiles._replay(self.cli, self.folder / "db", observation(False), self.binary)
            reject.assert_called_with("check", id="comparison", index=4)

    def test_firmware_mismatch_detected_in_read_only_receipt(self):
        with patch.object(profiles, "_micro", return_value="ACK 1 LOW") as micro:
            with self.assertRaisesRegex(RuntimeError, "profile behavior mismatch"):
                profiles._replay(self.cli, self.folder / "db", observation(False), self.binary)
            micro.assert_called_once_with(self.binary, "NORMAL")


if __name__ == "__main__":
    unittest.main()
