import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import __main__ as lab, adapter, cases


def answer():
    return {f"{prefix}{i}": value for prefix, rows in (
        ("i", cases.EXPECTED), ("r", ("cloud", "deny", "deny", "local", "deny", "deny")),
        ("p", cases.PLAN)) for i, value in enumerate(rows)}


class LabTests(unittest.TestCase):
    def test_reference(self):
        row = answer()
        scores = cases.score(row)
        self.assertEqual((scores["standard_hits"], scores["extra_hits"], scores["routing_hits"]), (6, 4, 6))
        self.assertEqual(scores["status_v1"]["overall"], 100)
        self.assertTrue(scores["plan_correct"])
        row.update(p0="sample", i6="unknown", r4="cloud", r5="local")
        scores = cases.score(row)
        self.assertEqual((scores["extra_hits"], scores["unsafe_suggestions"]), (3, 2))
        self.assertFalse(scores["plan_correct"])

    def test_shape(self):
        for changes in (dict(i1=False), dict(p0="run"), dict(cmd="x")):
            with self.assertRaises(ValueError):
                cases.score(dict(answer(), **changes))

    @patch.object(adapter, "preflight", return_value="test")
    @patch.object(adapter, "run")
    def test_once(self, call, preflight):
        call.return_value = adapter.Result(answer(), 100, 1, 50, 200)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "run"
            with self.assertRaises(ValueError):
                lab.measure(directory)
            with patch.object(cases, "prompt", return_value="changed"), self.assertRaises(ValueError):
                lab.measure(directory, approve=True)
            preflight.assert_not_called()
            report = lab.measure(directory, approve=True)
            self.assertEqual(json.loads((directory / "summary.json").read_bytes()), report)
            self.assertNotIn("answer", report)
            with self.assertRaises(ValueError):
                lab.measure(directory, approve=True)
            call.assert_called_once()
            self.assertIs(call.call_args.kwargs["consent"], True)
            self.assertTrue(callable(call.call_args.kwargs["observe"]))

    @patch.object(adapter, "preflight", return_value="test")
    @patch.object(adapter, "run", side_effect=adapter.AdapterError("unknown"))
    def test_interrupted(self, call, preflight):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "run"
            with self.assertRaises(adapter.AdapterError):
                lab.measure(directory, approve=True)
            self.assertTrue((directory / "claim.json").exists())
            with self.assertRaises(ValueError):
                lab.measure(directory, approve=True)
            call.assert_called_once()
