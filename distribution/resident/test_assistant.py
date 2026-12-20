"""Linux subprocess, loopback and policy checks. / Linux 子进程、回环与策略检查。"""
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

from ..inference import hardware, provider, ratings, runtime
from ..inference.budget import Ledger
from ..inference.fixture import Fixture
from . import assistant


QUERY = "compare device memory"


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Resident(unittest.TestCase):
    def test_one_hundred_then_kill_and_restart(self):
        with assistant.Worker() as worker:
            first = worker.pid
            self.assertTrue(first)
            self.assertEqual(worker.route, "online-fixture")
            self.assertEqual(worker.remaining, 9700)
            for i in range(100):
                self.assertEqual(worker.decide(QUERY), "compare")
                self.assertEqual(worker.pid, first)
                self.assertEqual(worker.remaining, 9700 - (i + 1) * 50)
            os.kill(first, signal.SIGKILL)
            worker.restart()
            self.assertNotEqual(worker.pid, first)
            self.assertEqual(worker.remaining, 4400)
            self.assertEqual(worker.decide(QUERY), "compare")
            self.assertEqual(worker.remaining, 4350)
            root = Path(worker._folder.name)
        self.assertFalse(root.exists())
        self.assertIsNone(worker.pid)
        with self.assertRaises(RuntimeError):
            worker.decide(QUERY)

    def test_reject_nonpublic_input_and_no_implicit_restart(self):
        with assistant.Worker() as worker:
            for query in (QUERY + "\n", QUERY.upper(), "show memory usage", "compare",
                          "private text", b"", None, 1, True, []):
                with self.assertRaisesRegex(ValueError, "^resident inference denied$"):
                    worker.decide(query)
            self.assertEqual(worker.remaining, 9700)
            os.kill(worker.pid, signal.SIGKILL)
            worker._proc.wait(timeout=5)
            with self.assertRaises(RuntimeError):
                worker.decide(QUERY)
            self.assertIsNone(worker.pid)
            self.assertEqual(worker.remaining, 9700)

    def test_worker_restart_does_not_cancel_prior_holds(self):
        with assistant.Worker() as worker:
            book = worker._book
            book.reserve("pending", "a" * 64, 320)
            book.start("pending", "a" * 64)
            worker.restart()
            self.assertEqual(book.state("pending"), "STARTED")
            self.assertEqual(worker.remaining, 9080)
            self.assertEqual(worker.decide(QUERY), "compare")
            self.assertEqual(worker.remaining, 9030)

    def test_exhaustion_and_deleted_book_cannot_refill(self):
        with assistant.Worker() as worker:
            worker._book.reserve("hold", "b" * 64, 9400)
            with self.assertRaises(RuntimeError):
                worker.decide(QUERY)
            self.assertEqual(worker.remaining, 300)
            with self.assertRaises(RuntimeError):
                worker.restart()
            self.assertEqual(worker.remaining, 300)
            path = Path(worker._book.path)
            path.unlink()
            with self.assertRaises(ValueError):
                worker.restart()
            self.assertFalse(path.exists())


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Policy(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory(dir=Path("/dev/shm").resolve()))
        self.book = Ledger(str(Path(root) / "budget.db"), 10_000)
        self.lab = self.enterContext(Fixture())
        for module, name in ((socket, "getaddrinfo"), (hardware, "probe"),
                             (hardware, "classify_local")):
            guard = self.enterContext(patch.object(module, name, side_effect=AssertionError(name)))
            self.addCleanup(guard.assert_not_called)

    def test_loopback_only(self):
        self.lab.endpoint = "https://example.invalid:443/v1/chat/completions"
        with patch.object(provider, "classify") as send, self.assertRaises(ValueError):
            assistant._Classifier(self.book, 1, self.lab)
        send.assert_not_called()
        self.assertEqual(self.book.remaining(), 10_000)

    def test_wrong_evaluation_and_expired_rating(self):
        lab = self.lab
        classify = provider.classify

        def wrong(*args, **kwargs):
            classify(*args, **kwargs)
            return provider.Reply("unknown", 48, 1)

        with patch.object(provider, "classify", wrong), self.assertRaises(ValueError):
            assistant._Classifier(self.book, 1, lab)
        self.assertEqual((lab.calls, self.book.remaining()), (6, 9700))
        with Fixture() as fresh:
            engine = assistant._Classifier(self.book, 2, fresh)
            with patch.object(runtime.time, "time", return_value=engine.report.measured_at + ratings.TTL):
                with self.assertRaises(ValueError):
                    engine.compare()
            self.assertEqual((fresh.calls, self.book.remaining()), (6, 9400))

    def test_only_approved_samples_and_no_dispatch_on_failed_classification(self):
        engine = assistant._Classifier(self.book, 1, self.lab)
        classify = provider.classify
        questions = []

        def alter(endpoint, model, key, prompt, **kwargs):
            questions.append(prompt)
            classify(endpoint, model, key, prompt, **kwargs)
            return provider.Reply("task", 48, 1)

        with patch.object(provider, "classify", alter), self.assertRaises(ValueError):
            engine.compare()
        self.assertEqual(questions, [QUERY])
        self.assertEqual((self.lab.calls, self.book.remaining()), (7, 9650))

    def test_online_failure_retains_charge_ceiling_and_no_fallback(self):
        engine = assistant._Classifier(self.book, 1, self.lab)
        with patch.object(provider, "classify", side_effect=TimeoutError), self.assertRaises(ValueError):
            engine.compare()
        self.assertEqual(self.book.state("resident.1.compare.1"), "STARTED")
        self.assertEqual((self.lab.calls, self.book.remaining()), (6, 9380))


if __name__ == "__main__":
    unittest.main()
