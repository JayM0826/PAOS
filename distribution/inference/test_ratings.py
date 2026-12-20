"""Offline rating evidence checks. / 离线核对评测证据。"""

from dataclasses import FrozenInstanceError, replace
from itertools import product
from pathlib import Path
import re
import unittest

from . import ratings


class Str(str):
    pass


class Int(int):
    pass


ID = "catalog.A-9_v2"
REV = "revision-1"
WHEN = 123456
KEY = ("system", "service", "task") * 2
MISSES = ("unknown",) * 6


class RatingTests(unittest.TestCase):
    def setUp(self):
        self.valid = ratings.measure(ID, REV, KEY, WHEN)

    def test_vectors_match_both_evaluators(self):
        from distribution.qemu.rating_replay import STATUS_V1

        root = Path(__file__).resolve().parents[2]
        source = (root / "crates/paos-cli/src/rating.rs").read_text(encoding="utf-8")
        block = source.split("const STATUS_V1:", 1)[1].split("];", 1)[0]
        rust = tuple(re.findall(r'\("([^"]+)",\s*"([^"]+)"\)', block))
        self.assertEqual(ratings.CASES, STATUS_V1)
        self.assertEqual(ratings.CASES, rust)
        self.assertEqual(tuple(answer for _, answer in rust), KEY)
        self.assertEqual(tuple(prompt.isascii() for prompt, _ in rust), (True,)*3 + (False,)*3)

    def test_all_4096_observations(self):
        # Use tables rather than the evaluator's rounding expression.
        # 独立按表核对每种命中数，含弃答。
        language = (0, 33, 66, 100)
        overall = (0, 16, 33, 50, 66, 83, 100)
        for answers in product(("system", "service", "task", "unknown"), repeat=6):
            en = sum(answers[i] == KEY[i] for i in range(3))
            zh = sum(answers[i] == KEY[i] for i in range(3, 6))
            report = ratings.measure(ID, REV, answers, WHEN)
            self.assertEqual(report.answers, answers)
            self.assertEqual(ratings.verify(report, ID, REV, WHEN),
                             {"en": language[en], "zh": language[zh], "overall": overall[en+zh]})

    def test_freshness_half_open_interval(self):
        for age in (0, 1, 3599):
            self.assertEqual(ratings.verify(self.valid, ID, REV, WHEN + age)["overall"], 100)
        for age in (-1, 3600, 3601):
            with self.assertRaises(ValueError):
                ratings.verify(self.valid, ID, REV, WHEN + age)
        for at in (0, 2**63 - 1):
            report = ratings.measure(ID, REV, KEY, at)
            self.assertEqual(ratings.verify(report, ID, REV, at)["overall"], 100)

    def test_invalid_clock_values(self):
        for value in (None, True, False, float(WHEN), Int(WHEN), -1, 2**63, "123456"):
            with self.assertRaises(ValueError):
                ratings.measure(ID, REV, KEY, value)
            with self.assertRaises(ValueError):
                ratings.verify(self.valid, ID, REV, value)
            with self.assertRaises(ValueError):
                ratings.verify(replace(self.valid, measured_at=value), ID, REV, WHEN)

    def test_wrong_identity_or_revision(self):
        for bad in ("", "x"*65, "x\n", "with/slash", "服务", b"x", 2, None, Str("id")):
            for config, revision in ((bad, REV), (ID, bad)):
                with self.assertRaises(ValueError):
                    ratings.measure(config, revision, KEY, WHEN)
                with self.assertRaises(ValueError):
                    ratings.verify(self.valid, config, revision, WHEN)
        for config, revision in ((ID.lower(), REV), (ID, REV+"2")):
            with self.assertRaises(ValueError):
                ratings.verify(self.valid, config, revision, WHEN)
            with self.assertRaises(ValueError):
                ratings.verify(replace(self.valid, config=config, revision=revision),
                               config, revision, WHEN)
        ratings.measure("x"*64, "1", KEY, 0)

    def test_no_coercion_and_no_partial_observations(self):
        for answers in (None, list(KEY), KEY[:-1], KEY + ("unknown",), "system",
                        *(KEY[:5] + (x,) for x in (None, True, " TASK", "?", Str("task"),
                                                   "task\n", b"task", {"label": "task"}))):
            with self.assertRaises(ValueError):
                ratings.measure(ID, REV, answers, WHEN)
            with self.assertRaises(ValueError):
                ratings.verify(replace(self.valid, answers=answers), ID, REV, WHEN)

    def test_mixed_or_missing_evidence(self):
        miss = ratings.measure(ID, REV, MISSES, WHEN)
        same_score = ratings.measure(ID, REV, ("task",) + MISSES[1:], WHEN)
        self.assertEqual(miss.overall, same_score.overall)
        for report in (None, {}, object.__new__(ratings.Report),
                       replace(miss, answers=same_score.answers),
                       replace(miss, measured_at=WHEN-1), replace(miss, digest="0"*64),
                       replace(miss, config=Str(ID)), replace(miss, revision=Str(REV)),
                       replace(miss, standard="status-v2"), replace(miss, digest=Str(miss.digest))):
            with self.assertRaises(ValueError):
                ratings.verify(report, ID, REV, WHEN)
        for dimension, value in product(("en", "zh", "overall"), (False, 0.0, Int(0), 100, -1)):
            with self.assertRaises(ValueError):
                ratings.verify(replace(miss, **{dimension: value}), ID, REV, WHEN)

    def test_frozen_report_and_independent_output(self):
        with self.assertRaises(FrozenInstanceError):
            self.valid.config = "changed"
        scores = ratings.verify(self.valid, ID, REV, WHEN)
        scores.clear()
        self.assertEqual(ratings.verify(self.valid, ID, REV, WHEN),
                         {"en": 100, "zh": 100, "overall": 100})
        for value in (ID, REV, self.valid.digest, *KEY):
            self.assertNotIn(value, repr(self.valid))
        private = "private-invalid-observation"
        with self.assertRaises(ValueError) as error:
            ratings.measure(ID, REV, KEY[:5] + (private,), WHEN)
        self.assertNotIn(private, str(error.exception))
