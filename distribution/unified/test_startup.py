"""Full worker failures across the guest and host. / Full 助理的跨来宾故障诊断。"""
from contextlib import ExitStack, nullcontext, redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

if sys.platform == "linux":
    from ..resident import assistant
    from . import guest, panel, reports, run, services


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Startup(unittest.TestCase):
    """Use the real service stack. No keyboard, network or VM.
    使用实际服务栈，不接入键盘、网络或虚拟机。
    """

    def setUp(self):
        self.book, self.peer = Mock(), Mock()
        self.user = self.enterContext(patch.object(reports, "open_user")).return_value
        self.enterContext(patch.object(guest.network, "Desktop", return_value=nullcontext(self.peer)))
        self.keyboard = self.enterContext(patch.object(panel, "Keyboard"))
        self.screen = self.enterContext(patch.object(panel, "Panel"))

    def rejected(self, expected):
        # Simulate the serial transport with a pipe. Use the actual line collector.
        # 管道模拟串口传输，走真实的逐行采集路径。
        with ExitStack() as stack:
            output = Path(stack.enter_context(TemporaryDirectory(dir="/dev/shm")))
            reader, writer = os.pipe()
            port = stack.enter_context(os.fdopen(reader, "rb", buffering=0))
            errors = StringIO()
            with (os.fdopen(writer, "w", encoding="ascii", newline="\r\n") as serial,
                  redirect_stdout(serial), redirect_stderr(errors), self.assertRaises(SystemExit) as exit_,
                  services.Session() as group):
                group.start("core", lambda: nullcontext(self.book))
                guest.desktop(group, Mock(), self.book)
            self.assertEqual(exit_.exception.code, 1)
            self.assertFalse(group.live)
            self.assertEqual(errors.getvalue(), "")
            self.keyboard.assert_not_called()
            self.screen.assert_not_called()
            self.peer.run.assert_not_called()
            self.book.execute.assert_not_called()
            self.user.publish.assert_not_called()

            trial = run.Trial(stack, None, output, {}, "once",
                              dict(boots=0, completed=0, allowed=False, devices={}))
            trial.stage["desktop"] = "init"
            with self.assertRaises(run.AssistantStartupError) as raised:
                trial.collect({"desktop": Mock(stdout=port)})
            self.assertEqual(raised.exception.code, expected)
            self.assertEqual(raised.exception.args, ())
            self.assertEqual((trial.index, trial.completed), (0, 0))
            self.assertEqual((output / "desktop.log").read_bytes(),
                             f"RESIDENT FAIL {expected}\r\n".encode("ascii"))

    def test_real_child_rejects_bad_generation_over_private_pipes(self):
        # Child rejects seven digits in _open_book before any fixture is created.
        # 子进程在 _open_book 拒绝七位代次，不启动回环服务。
        worker = assistant.Worker()
        worker._generation = 999_999
        with patch.object(assistant, "Worker", return_value=worker) as factory:
            self.rejected("ASSISTANT_EXIT_BOOK")
        factory.assert_called_once_with()
        self.assertEqual(worker._generation, 1_000_000)
        self.assertIsNone(worker._proc)
        self.assertIsNone(worker._folder)

    def test_unknown_type_cannot_send_its_name_or_arguments(self):
        class Foreign(assistant.RatingExit):
            def __str__(self):
                raise AssertionError("must not be formatted")

        with patch.object(assistant, "Worker", side_effect=Foreign("private")) as factory:
            self.rejected("ASSISTANT_UNKNOWN")
        factory.assert_called_once_with()

    def test_startup_faults_before_claim(self):
        for expected, status, reply in (
                ("ASSISTANT_LAUNCH", None, None),
                ("ASSISTANT_READY_TIMEOUT", -9, None),
                ("ASSISTANT_EXIT", -9, b""),
                ("ASSISTANT_EXIT_FIXTURE", 21, b""),
                ("ASSISTANT_EXIT_RATING", 22, b""),
                ("ASSISTANT_UNKNOWN", 23, b""),
                ("ASSISTANT_RECEIPT", 0, b"C"),
                ("ASSISTANT_RECEIPT", 0, b"R"),
                ("ASSISTANT_IO", 0, OSError("private"))):
            with (self.subTest(expected=expected, status=status, reply=reply),
                  patch.object(assistant.subprocess, "Popen") as spawn,
                  patch.object(assistant, "select") as wait):
                proc = spawn.return_value
                if status is None:
                    spawn.side_effect = OSError("private")
                proc.poll.return_value = None
                proc.wait.return_value = status
                wait.select.return_value = ([] if reply is None else [proc.stdout], [], [])
                if isinstance(reply, Exception):
                    proc.stdout.read.side_effect = reply
                else:
                    # No samples charged. Even a correct byte must fail the balance check.
                    # 未扣除评级费用，即使字节正确也须拒绝。
                    proc.stdout.read.return_value = reply
                self.rejected(expected)
                spawn.assert_called_once()
                proc.stdin.write.assert_not_called()
