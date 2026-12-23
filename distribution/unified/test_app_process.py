"""Guest statistics process boundary tests. / 来宾统计进程边界测试。"""
import os
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

from . import app_process as app


class ProcessTests(unittest.TestCase):
    def test_real_child_and_minimal_launch(self):
        original = subprocess.Popen
        with patch.dict(os.environ, PAOS_TEST_PRIVATE="synthetic"), \
                patch.object(app.subprocess, "Popen", wraps=original) as spawn:
            result = app.analyze("hello 42")
        self.assertEqual(result, dict(characters=8, words=2, lines=1, digits=2))
        self.assertTrue(all(type(n) is int for n in result.values()))
        spawn.assert_called_once()
        args, kwargs = spawn.call_args
        self.assertEqual(args[0], [sys.executable, "-EsBu", "-S", "-m",
                                   "distribution.unified.app_process"])
        self.assertEqual(kwargs["cwd"], app._ROOT)
        self.assertEqual(set(kwargs["env"]), {"SystemRoot"} if os.name == "nt" else set())
        self.assertIs(kwargs["close_fds"], True)
        self.assertEqual(kwargs["stderr"], subprocess.STDOUT)
        self.assertNotIn("hello 42", repr(spawn.call_args))

    def test_bounds(self):
        self.assertEqual(app.analyze(""), dict(characters=0, words=0, lines=0, digits=0))
        self.assertEqual(app.analyze(" " * 90), dict(characters=90, words=0, lines=1, digits=0))
        self.assertEqual(app.analyze("9" * 90), dict(characters=90, words=1, lines=1, digits=90))
        with patch.object(app.subprocess, "Popen") as spawn:
            for text in (None, 1, b"data", "a"*91, "secret\n", "é", "x\0", "a.py", "a/b"):
                self.assertRaises(ValueError, app.analyze, text)
            spawn.assert_not_called()

    def test_worker_rejects_invalid_frames_without_output(self):
        cmd = [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.app_process"]
        for raw in (b"", b"\x03ab", b"\x00x", b"\x01\xff", b"\x01.", b"\x5b"+b"x"*91):
            result = subprocess.run(cmd, cwd=app._ROOT, input=raw, capture_output=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((result.stdout, result.stderr), (b"", b""))

    def test_invalid_response_and_launch_failure(self):
        for reply in (b"", b"ERR\x03\x01\x01\x01", b"TS1\x03\x01\x01",
                      b"TS1\x04\x01\x01\x01", b"TS1\x03\x03\x01\x01",
                      b"TS1\x03\x00\x01\x01", b"TS1\x03\x01\x00\x01",
                      b"TS1\x03\x01\x01\xff", b"TS1\x03\x01\x01\x01x"):
            with patch.object(app, "_exchange", return_value=reply):
                self.assertRaises(ValueError, app.analyze, "ab1")
        with patch.object(app.subprocess, "Popen", side_effect=OSError("private")) as spawn:
            with self.assertRaises(ValueError) as error:
                app.analyze("private")
            self.assertNotIn("private", str(error.exception))
            spawn.assert_called_once()

    def child(self, script, timeout=3):
        original = subprocess.Popen
        processes = []

        def launch(command, **kwargs):
            proc = original([sys.executable, "-EsBu", "-S", "-c", script], **kwargs)
            processes.append(proc)
            return proc

        with patch.object(app, "_TIMEOUT", timeout), patch.object(app.subprocess, "Popen", launch):
            with self.assertRaises(ValueError):
                app.analyze("abc")
        self.assertEqual(len(processes), 1)
        proc, = processes
        self.assertIsNotNone(proc.returncode)
        self.assertTrue(proc.stdin.closed and proc.stdout.closed)
        return proc.returncode

    def test_abnormal_exit_and_excess_output(self):
        script = "import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(b'TS1\\x03\\x01\\x01\\x00')"
        self.assertEqual(self.child(script + "; sys.exit(7)"), 7)
        self.assertEqual(self.child(script + "; sys.stdout.buffer.write(b'x')"), 0)
        self.assertEqual(self.child(script + "; sys.stderr.buffer.write(b'x')"), 0)

    def test_late_writer_never_counts_as_eof(self):
        # Retain the writer as a descendant would. A watchdog closes it even
        # on regression so a blocking reader cannot stall the suite.
        for data in (b"", b"TS1" + bytes((3, 1, 1, 0))):
            read, write = os.pipe()
            with os.fdopen(read, "rb", buffering=0) as reader, os.fdopen(write, "wb") as writer:
                writer.write(data)
                writer.flush()
                watchdog = threading.Timer(2, writer.close)
                watchdog.start()
                try:
                    with self.assertRaises(ValueError):
                        app._read_reply(reader)
                    self.assertFalse(writer.closed)
                finally:
                    watchdog.cancel()
                    watchdog.join()

    def test_timeout_kills_and_reaps(self):
        self.assertNotEqual(self.child("import time; time.sleep(60)", timeout=0.2), 0)

    @unittest.skipUnless(sys.platform == "linux", "Linux fd inheritance")
    def test_inheritable_fd_and_private_environment_absent(self):
        fd = os.memfd_create("guest-private", 0)
        self.addCleanup(os.close, fd)
        os.set_inheritable(fd, True)
        script = ("import os,sys; sys.stdin.buffer.read(); "
                  f"sys.exit(17 if not os.path.exists('/proc/self/fd/{fd}') "
                  "and 'PAOS_TEST_PRIVATE' not in os.environ else 3)")
        with patch.dict(os.environ, PAOS_TEST_PRIVATE="private"):
            self.assertEqual(self.child(script), 17)
