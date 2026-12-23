"""Guest package pin and bounded execution. / 来宾应用包摘要与受限执行。"""
from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch

from . import package_app, text_service


class TextService(unittest.TestCase):
    def test_reviewed_source_matches_embedded_bytes(self):
        source = Path(__file__).with_name("text_stats.json").read_bytes()
        self.assertEqual(source, text_service._PACKAGE)
        self.assertEqual(sha256(source).hexdigest(), text_service.PACKAGE_SHA256)
        proposal = package_app.preview(source)
        self.assertEqual(proposal["id"], "text-stats")
        self.assertEqual(proposal["capability"], "read-selected-text-v1")
        self.assertEqual(proposal["metrics"], ["characters", "words", "lines", "digits"])

    def test_mutated_bytes_rejected_before_parsing(self):
        for raw in (text_service._PACKAGE + b" ", text_service._PACKAGE.replace(b"words", b"code")):
            with patch.object(text_service, "_PACKAGE", raw), patch.object(text_service.json, "loads") as parse:
                self.assertRaises(ValueError, text_service.analyze, "sample")
                parse.assert_not_called()

    def test_guest_matches_host_and_returns_only_integers(self):
        metrics = ["characters", "words", "lines", "digits"]
        for text, values in (("", (0, 0, 0, 0)), ("   ", (3, 0, 1, 0)),
                             (" AB  3x 9 ", (10, 3, 1, 2)), ("8" * 90, (90, 1, 1, 90))):
            with self.subTest(length=len(text)):
                counts = text_service.analyze(text)
                self.assertEqual(counts, dict(zip(metrics, values)))
                self.assertEqual(counts, package_app._measure(text.encode("ascii"), metrics))
                self.assertTrue(all(type(n) is int for n in counts.values()))

    def test_only_one_valid_document(self):
        for item in (None, True, 1, b"abc", ["abc"], {"name": "abc"}, "a"*91,
                     "ab\ncd", "１", "é", "a\x00", "a/b", "a.b"):
            self.assertRaises(ValueError, text_service.analyze, item)

    def test_no_file_access_or_shared_results(self):
        with patch("builtins.open", side_effect=AssertionError), patch("io.open", side_effect=AssertionError):
            result = text_service.analyze("private")
            result["characters"] = 0
            self.assertEqual(text_service.analyze("private")["characters"], 7)
            self.assertEqual(text_service.analyze("0")["characters"], 1)
