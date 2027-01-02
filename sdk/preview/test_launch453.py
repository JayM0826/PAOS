"""Offline selection / 离线选择发行版。"""
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from launch453 import choose
finally:
    sys.path.pop(0)


class Launch(TestCase):
    def test_only_prepared_candidate(self):
        self.assertEqual(choose(["docker-desktop", "-bad", "PAOS-Lab"], None), "PAOS-Lab")

    def test_unknown_or_ambiguous(self):
        with patch("sys.stdin.isatty", return_value=False):
            for requested in ("Missing", None, "--help"):
                with self.assertRaises(ValueError):
                    choose(["Ubuntu", "PAOS-Lab"], requested)

    def test_operator_choice(self):
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="2"):
            self.assertEqual(choose(["Ubuntu", "PAOS-Lab"], None), "PAOS-Lab")
