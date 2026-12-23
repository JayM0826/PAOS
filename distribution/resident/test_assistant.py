"""Linux subprocess, loopback and policy checks. / Linux 子进程、回环与策略检查。"""
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from ..inference import hardware, provider, ratings, runtime
from ..inference.budget import Ledger
from ..inference.fixture import Fixture
from . import assistant


QUERY = "compare device memory"


class Supervision(unittest.TestCase):
    """Synthetic pipe and process faults. / 仅模拟管道和进程故障。"""

    def setUp(self):
        self.worker = assistant.Worker()
        self.worker._book = Mock(path="private")
        self.worker._book.remaining.side_effect = [10000, 9700, 9700, 9650]
        self.spawn = self.enterContext(patch.object(assistant.subprocess, "Popen"))
        self.proc = self.spawn.return_value
        self.proc.poll.return_value = None
        self.proc.wait.return_value = 0
        self.proc.stdin.write.return_value = 1
        self.proc.stdout.read.side_effect = [b"R", b"C"]
        self.ready = ([self.proc.stdout], [], [])
        self.timeout = ([], [], [])
        self.select = self.enterContext(patch.object(assistant.select, "select", return_value=self.ready))

    def fault(self, expected, action, *args):
        with self.assertRaises(assistant.AssistantError) as raised:
            action(*args)
        self.assertEqual(assistant.failure_code(raised.exception), "ASSISTANT_" + expected)
        self.assertEqual(raised.exception.args, ())
        self.assertIsNone(raised.exception.__context__)
        self.assertIsNone(self.worker.pid)
        self.spawn.assert_called_once()

    def test_startup_code_whitelist_uses_exact_types_without_formatting(self):
        class Foreign(assistant.RatingExit):
            def __str__(self):
                raise AssertionError("do not stringify")

        for error in (Foreign("private"), assistant.DecisionTimeout(), assistant.DecisionExit(),
                      RuntimeError("private"), type("RatingExit", (Exception,), {})("private")):
            self.assertEqual(assistant.startup_code(error), "ASSISTANT_UNKNOWN")
        self.assertEqual(assistant.startup_code(assistant.RatingExit("private")),
                         "ASSISTANT_EXIT_RATING")

    def test_session_creation_failures_do_not_escape_or_launch(self):
        with (patch.object(assistant.sys, "platform", "linux"),
              patch.object(os, "geteuid", return_value=1101, create=True),
              patch.object(assistant.Path, "resolve", return_value=Path("private")),
              patch.object(assistant.tempfile, "TemporaryDirectory") as folder,
              patch.object(assistant, "Ledger") as ledger):
            folder.return_value.name = "private"
            folder.side_effect = [OSError("private"), folder.return_value]
            ledger.side_effect = ValueError("private")
            for _ in range(2):
                with self.assertRaises(assistant.WorkerIOFailure) as raised:
                    with assistant.Worker():
                        self.fail("failed setup admitted a session")
                self.assertIsNone(raised.exception.__context__)
                self.assertEqual(raised.exception.args, ())
                self.assertEqual(assistant.startup_code(raised.exception), "ASSISTANT_IO")
            folder.return_value.cleanup.assert_called_once_with()
            ledger.assert_called_once()
            self.spawn.assert_not_called()

    def test_cleanup_error_retains_folder_but_denies_restart(self):
        folder = self.worker._folder = Mock()
        folder.cleanup.side_effect = [OSError("private"), None]
        with self.assertRaises(assistant.WorkerIOFailure) as raised:
            self.worker.close()
        self.assertIsNone(raised.exception.__context__)
        self.assertEqual(raised.exception.args, ())
        self.assertIs(self.worker._folder, folder)
        with self.assertRaises(assistant.BalanceFailure):
            self.worker.restart()
        self.spawn.assert_not_called()
        self.worker.close()
        self.assertIsNone(self.worker._folder)

    def test_balance_read_failure_blocks_restart_before_spawn(self):
        for error in (ValueError("private"), OSError("private")):
            with self.subTest(error=type(error)):
                self.worker._book.remaining.side_effect = error
                with self.assertRaises(ValueError) as raised:
                    self.worker.restart()
                self.assertIsInstance(raised.exception, assistant.WorkerIOFailure)
                self.assertEqual(assistant.failure_code(raised.exception), "ASSISTANT_IO")
                self.assertIsNone(raised.exception.__context__)
                self.assertEqual(raised.exception.args, ())
                self.assertEqual(self.worker._generation, 0)
                self.spawn.assert_not_called()

    def test_invalid_balance_cannot_start_generation(self):
        for invalid in (True, None, "private", -1, 10001):
            with self.subTest(invalid=invalid):
                self.worker._book.remaining.side_effect = [invalid]
                with self.assertRaises(assistant.BalanceFailure):
                    self.worker.restart()
                self.spawn.assert_not_called()

    def test_balance_failure_before_dispatch_sends_nothing(self):
        self.worker.restart()
        self.worker._book.remaining.side_effect = OSError("private")
        self.fault("IO", self.worker.decide, QUERY)
        self.proc.stdin.write.assert_not_called()

    def test_launch_failure_without_exception_data(self):
        self.spawn.side_effect = OSError("private")
        self.fault("LAUNCH", self.worker.restart)
        self.select.assert_not_called()
        self.proc.stdin.write.assert_not_called()

        class Foreign(assistant.LaunchFailure):
            def __str__(self):
                raise AssertionError("do not stringify")

        self.assertEqual(assistant.failure_code(Foreign("private")), "ASSISTANT_UNKNOWN")

    def test_ready_timeout_remains_timeout_after_kill(self):
        self.select.return_value = self.timeout
        self.proc.wait.side_effect = [assistant.subprocess.TimeoutExpired("private", 2), -9]
        self.fault("READY_TIMEOUT", self.worker.restart)
        self.select.assert_called_once_with([self.proc.stdout], [], [], 90)
        self.assertEqual(self.proc.wait.call_args_list, [call(timeout=2), call(timeout=5)])
        self.proc.kill.assert_called_once_with()
        self.proc.stdin.write.assert_not_called()

    def test_eof_collects_child_exit_stage(self):
        self.proc.stdout.read.side_effect = [b""]
        self.proc.wait.return_value = 22
        self.fault("EXIT_RATING", self.worker.restart)
        self.proc.wait.assert_called_once_with(timeout=2)

    def test_exit_observed_at_deadline(self):
        self.select.return_value = self.timeout
        self.proc.poll.return_value = self.proc.wait.return_value = -9
        self.fault("EXIT", self.worker.restart)

    def test_cleanup_failure_suppresses_private_command(self):
        self.worker.restart()
        self.select.return_value = self.timeout
        self.proc.wait.side_effect = [assistant.subprocess.TimeoutExpired("private", 2),
                                      assistant.subprocess.TimeoutExpired("private", 5)]
        with self.assertRaises(assistant.WorkerIOFailure) as raised:
            self.worker.decide(QUERY)
        self.assertIsNone(self.worker.pid)
        self.assertIsNone(raised.exception.__context__)
        self.assertEqual(raised.exception.args, ())
        self.proc.wait.side_effect = None
        self.fault("EXIT", self.worker.decide, QUERY)
        self.proc.stdin.write.assert_called_once_with(b"C")

    def test_receipt_wrong_token(self):
        self.proc.stdout.read.side_effect = [b"C"]
        self.fault("RECEIPT", self.worker.restart)

    def test_receipt_wrong_balance(self):
        self.worker._book.remaining.side_effect = [10000, 9700, 9700, 9700]
        self.worker.restart()
        self.fault("RECEIPT", self.worker.decide, QUERY)
        self.proc.stdin.write.assert_called_once_with(b"C")

    def test_decision_timeout_never_resubmits(self):
        self.select.side_effect = [self.ready, self.timeout]
        self.worker.restart()
        self.fault("DECISION_TIMEOUT", self.worker.decide, QUERY)
        self.select.assert_called_with([self.proc.stdout], [], [], 35)
        self.fault("EXIT", self.worker.decide, QUERY)
        self.proc.stdin.write.assert_called_once_with(b"C")
        self.worker._book.reserve.assert_not_called()

    def test_broken_pipe_does_not_resend(self):
        self.proc.stdin.write.side_effect = BrokenPipeError("private")
        self.worker.restart()
        self.fault("EXIT", self.worker.decide, QUERY)
        self.proc.stdin.write.assert_called_once_with(b"C")

    def test_read_error_is_not_a_timeout(self):
        self.select.side_effect = OSError("private")
        self.fault("IO", self.worker.restart)

    def test_denial_and_fixed_success_contract(self):
        self.worker.restart()
        with self.assertRaisesRegex(ValueError, "^resident inference denied$"):
            self.worker.decide(QUERY + " ")
        self.proc.stdin.write.assert_not_called()
        self.assertEqual(self.worker.decide(QUERY), "compare")
        self.proc.stdin.write.assert_called_once_with(b"C")
        self.assertEqual(self.proc.stdout.read.call_args_list, [call(1), call(1)])
        self.worker.close()

    def test_child_reports_phase_without_text(self):
        for stage in ("BOOK", "FIXTURE", "RATING", "DECISION"):
            with self.subTest(stage=stage), patch.object(assistant, "_open_book") as book, \
                    patch.object(assistant, "Fixture") as lab, patch.object(assistant, "_Classifier") as rate, \
                    patch.object(sys, "argv", ["worker", "private", "1"]), \
                    patch.object(os, "write") as write, patch.object(os, "read", side_effect=[b"C", b""]):
                target = {"BOOK": book, "FIXTURE": lab, "RATING": rate,
                          "DECISION": rate.return_value.compare}[stage]
                target.side_effect = ValueError("private")
                status = assistant._serve()
                exc = assistant._EXITS[status]()
                self.assertEqual(assistant.failure_code(exc), "ASSISTANT_EXIT_" + stage)
                self.assertEqual(write.call_args_list, [call(1, b"R")] if stage == "DECISION" else [])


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
