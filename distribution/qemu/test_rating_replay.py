"""Host fixtures only, no measured ratings / 仅主机样例，非实测评分。"""

from pathlib import Path
import re
import unittest

if __package__:
    from .rating_replay import STATUS_V1, replay, verify
else:
    from rating_replay import STATUS_V1, replay, verify


BOTH = {"compact": True, "context": True}


def evidence(compact, context):
    return [
        dict(profile=profile, text=text, label=expected if i < hits else "unknown")
        for profile, hits in (("compact", compact), ("context", context))
        for i, (text, expected) in enumerate(STATUS_V1)
    ]


class RatingReplay(unittest.TestCase):
    def test_frozen_vectors_match_rust(self):
        source = Path(__file__).resolve().parents[2] / "crates/paos-cli/src/rating.rs"
        block = source.read_text(encoding="utf-8").split("const STATUS_V1:", 1)[1]
        pairs = re.findall(r'\("([^"]+)",\s*"([^"]+)"\)', block.split("];", 1)[0])
        self.assertEqual(tuple(pairs), STATUS_V1)
        self.assertEqual(len(pairs), 6)

    def test_all_scores_and_priority(self):
        percentages = (0, 16, 33, 50, 66, 83, 100)
        for a, compact in enumerate(percentages):
            for b, context in enumerate(percentages):
                rows = evidence(a, b)
                result = replay(rows, "standard", 8192, BOTH)
                self.assertEqual(result["compact_score"], compact)
                self.assertEqual(result["context_score"], context)
                self.assertEqual(result["compact_eligible"], a >= 3)
                self.assertEqual(result["context_eligible"], b >= 3)
                expected = "compact" if a >= 3 else "context" if b >= 3 else None
                self.assertEqual(result["selected"], expected)
                self.assertEqual(result["reason"], "ELIGIBLE" if expected else "NO_MATCH")
                self.assertEqual((result["dispatches"], result["charge"]), (0, 0))
                verify(result, rows[::-1], "standard", 8192, BOTH)

    def test_reselect_then_refuse(self):
        rows = evidence(3, 3)
        args = rows, "standard", 8192, BOTH
        first = replay(*args)
        self.assertEqual(first["selected"], "compact")
        rows[0]["label"] = "task"
        with self.assertRaises(ValueError):
            verify(first, *args)
        second = replay(*args)
        self.assertEqual(second["selected"], "context")
        rows[6]["label"] = "unknown"
        with self.assertRaises(ValueError):
            verify(second, *args)
        refusal = replay(*args)
        self.assertIsNone(refusal["selected"])
        self.assertEqual(refusal["reason"], "NO_MATCH")
        self.assertEqual(refusal["dispatches"], 0)

    def test_memory_features_and_disappearance(self):
        for op, budget, compact, context, hits, expected in (
            ("standard", 4095, True, True, 6, None),
            ("standard", 4096, True, True, 6, "compact"),
            ("standard", 8192, False, True, 6, "context"),
            ("standard", 8192, False, False, 6, None),
            ("standard", 8191, False, True, 6, None),
            ("precise", 8191, True, True, 6, None),
            ("precise", 8192, True, False, 6, None),
            ("precise", 8192, True, True, 3, None),
            ("precise", 8192, True, True, 4, "context"),
        ):
            available = dict(compact=compact, context=context)
            result = replay(evidence(6, hits), op, budget, available)
            self.assertEqual(result["selected"], expected)

    def test_incomplete_duplicate_or_invalid_evidence(self):
        rows = evidence(6, 6)
        for bad in (None, tuple(rows), rows[:-1], rows + rows[:1], rows[:-1] + rows[:1]):
            with self.assertRaises(ValueError):
                replay(bad, "standard", 8192, BOTH)
        for change in (dict(label=True), dict(label="other"), dict(correct=True),
                       dict(profile="remote"), dict(text="other"), dict(profile=None)):
            with self.assertRaises(ValueError):
                replay([dict(rows[0], **change)] + rows[1:], "standard", 8192, BOTH)

    def test_strict_inputs(self):
        rows = evidence(6, 6)
        for bad in (True, -1, 8192.0, "8192", 2**64):
            with self.assertRaises(ValueError):
                replay(rows, "standard", bad, BOTH)
        for bad in ({}, None, dict(BOTH, compact=1), dict(BOTH, remote=True)):
            with self.assertRaises(ValueError):
                replay(rows, "standard", 8192, bad)
        with self.assertRaises(ValueError):
            replay(rows, "other", 8192, BOTH)

    def test_forged_or_stale_even_with_same_winner(self):
        rows = evidence(5, 6)
        args = rows, "standard", 8192, BOTH
        decision = replay(*args)
        for change in (dict(compact_score=100), dict(context_score=100.0),
                       dict(compact_eligible=1), dict(selected="context"),
                       dict(dispatches=False), dict(charge=1), dict(extra=None),
                       dict(standard="other"), dict(reason="NO_MATCH")):
            with self.assertRaises(ValueError):
                verify(dict(decision, **change), *args)
        with self.assertRaises(ValueError):
            verify(decision, rows, "standard", 8191, BOTH)
        with self.assertRaises(ValueError):
            verify(decision, rows, "standard", 8192, dict(BOTH, context=False))
        rows[5]["label"] = "system"
        with self.assertRaises(ValueError):
            verify(decision, *args)


if __name__ == "__main__":
    unittest.main()
