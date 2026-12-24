"""Real subprocess tests using isolated classifiers. / 使用隔离替身测试真实子进程。"""
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from . import query_process as qp

_SCRIPT = """from distribution.unified import query_process as q, credential
import os, sys
credential.query = lambda: q.provider.Reply("system", 4096, 32)
q._worker()
"""


class Queries(unittest.TestCase):
    def launch(self, script, timeout=8):
        original = subprocess.Popen

        def spawn(command, **kwargs):
            self.assertEqual(command, [sys.executable, "-EsBu", "-S", "-m",
                                       "distribution.unified.query_process"])
            self.assertEqual(set(kwargs["env"]), {"SystemRoot"} if os.name == "nt" else set())
            self.assertTrue(kwargs["close_fds"])
            self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
            return original([sys.executable, "-EsBu", "-S", "-c", script], **kwargs)

        process = qp.Process()
        self.addCleanup(process.cancel)
        with patch.object(qp, "_TIMEOUT", timeout), patch.object(qp.subprocess, "Popen", spawn):
            process.start()
        return process

    def finish(self, process):
        process._watcher.join(10)
        self.assertFalse(process._watcher.is_alive())
        child = process._child
        self.assertIsNotNone(child.returncode)
        self.assertTrue(child.stdin.closed and child.stdout.closed)

    def test_private_reply_once(self):
        process = self.launch(_SCRIPT)
        self.finish(process)
        self.assertEqual(process.poll(), qp.provider.Reply("system", 4096, 32))
        self.assertRaises(ValueError, process.poll)
        self.assertRaises(ValueError, process.start)

    def test_timeout_reaped_even_without_poll(self):
        process = self.launch("import time; time.sleep(60)", timeout=.5)
        self.assertIsNone(process.poll())
        self.finish(process)
        self.assertNotEqual(process._child.returncode, 0)
        self.assertRaises(ValueError, process.poll)

    def test_cancel_discards_pending_and_completed_frames(self):
        for script in ("import time; time.sleep(60)", _SCRIPT):
            process = self.launch(script)
            if script == _SCRIPT:
                self.finish(process)
            child = process._child
            process.cancel()
            process.cancel()
            self.assertIsNotNone(child.returncode)
            self.assertTrue(child.stdout.closed)
            self.assertRaises(ValueError, process.poll)
            self.assertRaises(ValueError, process.start)

    def test_malformed_frames_crash_and_wrong_label(self):
        valid = b"SYS1\x00\x01\x01"
        for frame in (valid[:-1], valid+b"x", b"BAD1"+valid[4:], b"SYS1\x00\x00\x01",
                      b"SYS1\x10\x01\x01", valid[:-1]+b"!", valid[:-1]+b"\x00"):
            proc = self.launch(f"import sys; sys.stdout.buffer.write({frame!r})")
            self.finish(proc)
            self.assertRaises(ValueError, proc.poll)
        for script in (_SCRIPT+"sys.exit(7)", _SCRIPT.replace('"system"', '"task"'),
                       _SCRIPT.replace('4096', '4097')):
            proc = self.launch(script)
            self.finish(proc)
            self.assertNotEqual(proc._child.returncode, 0)
            self.assertRaises(ValueError, proc.poll)

    def test_start_failure_does_not_leak_or_retry(self):
        proc = qp.Process()
        with patch.object(qp.subprocess, "Popen", side_effect=OSError("private")) as start:
            with self.assertRaises(ValueError) as err:
                proc.start()
            self.assertNotIn("private", str(err.exception))
            self.assertIsNone(err.exception.__context__)
            self.assertRaises(ValueError, proc.start)
            start.assert_called_once()

    @unittest.skipUnless(sys.platform == "linux", "Linux descriptor inheritance")
    def test_no_inherited_file_or_environment(self):
        fd = os.memfd_create("private-guest-disk", 0)
        self.addCleanup(os.close, fd)
        os.set_inheritable(fd, True)
        script = ("import os\nassert 'PRIVATE_FIXTURE' not in os.environ\n"
                  f"assert not os.path.exists('/proc/self/fd/{fd}')\n" + _SCRIPT)
        with patch.dict(os.environ, {"PRIVATE_FIXTURE": "private"}):
            proc = self.launch(script)
        self.finish(proc)
        self.assertEqual(proc.poll().label, "system")

    def test_no_activation_on_empty_stdin(self):
        proc = subprocess.run([sys.executable, "-EsBu", "-S", "-m",
                               "distribution.unified.query_process"],
                              cwd=qp.app_process._ROOT, input=b"", capture_output=True, timeout=8)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual((proc.stdout, proc.stderr), (b"", b""))
