"""Bounded workers and offline receipts. / 离线回执及工作进程限制。"""
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from . import app_runtime as runtime


_RAW = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}'
_PIN = sha256(_RAW).hexdigest()
_RESULT = dict(id="org.demo.meter", view="available_mib", value=0, task="app.1")


def _wire(**changes):
    return (json.dumps({**_RESULT, **changes}, sort_keys=True) + "\n").encode("ascii")


class Receipt(unittest.TestCase):
    def test_only_canonical_bounded_receipt(self):
        manifest = json.loads(_RAW)
        self.assertEqual(runtime._receipt(_wire(), manifest), _RESULT)
        for raw in (b"", b"x" * 257, b"null", b"{}", b"\xff", _wire()[:-1], _wire() * 2,
                    b'{"value": 0, ' + _wire()[1:], _wire(value=True), _wire(value=1.0),
                    _wire(value=-1), _wire(value=10**10), _wire(id="org.demo.other"),
                    _wire(view="total_mib"), _wire(task="app.2"), _wire(extra="private")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                runtime._receipt(raw, manifest)
        manifest["view"] = "total_mib"
        with self.assertRaises(ValueError):
            runtime._receipt(_wire(view="total_mib"), manifest)
        self.assertEqual(runtime._receipt(_wire(view="total_mib", value=1), manifest)["value"], 1)


@unittest.skipUnless(sys.platform == "linux", "Linux worker")
class Runtime(unittest.TestCase):
    def test_limits_applied_before_bounded_input_and_core(self):
        import resource
        from ..assistant import core

        # Mock process-wide limits. Never lower the test runner's hard limits.
        # 模拟进程级限制，不修改测试进程的硬限制。
        limits = [(resource.RLIMIT_CORE, 0), (resource.RLIMIT_CPU, 15),
                  (resource.RLIMIT_NOFILE, 48), (resource.RLIMIT_FSIZE, 8 << 20),
                  (resource.RLIMIT_AS, 256 << 20)]
        for ceiling in (resource.RLIM_INFINITY, 10):
            expected = [call(kind, (cap, cap)) for kind, limit in limits
                        for cap in [limit if ceiling == resource.RLIM_INFINITY else min(limit, ceiling)]]
            stream = Mock()

            def read(size):
                self.assertEqual(set_limit.call_args_list, expected)
                self.assertEqual(size, 1025)
                return _RAW.ljust(size)

            stream.buffer.read.side_effect = read
            with patch.object(resource, "getrlimit", return_value=(ceiling, resource.RLIM_INFINITY)), \
                    patch.object(resource, "setrlimit") as set_limit, patch.object(sys, "stdin", stream), \
                    patch.object(core, "Client") as client, self.assertRaises(ValueError):
                runtime._worker("/bin/paos", _PIN)
            stream.buffer.read.assert_called_once()
            client.assert_not_called()

    def test_limit_failure_never_reads_input(self):
        import resource
        with patch.object(resource, "setrlimit", side_effect=OSError), patch.object(sys, "stdin") as stream:
            with self.assertRaises(OSError):
                runtime._worker("/bin/paos", _PIN)
            stream.buffer.read.assert_not_called()

    def test_preflight_refusal(self):
        with patch.object(subprocess, "Popen") as spawn:
            for uid, pin, cli in ((0, _PIN, "/bin/paos"), (1101, _PIN, "paos"),
                                  (1101, "0" * 64, "/bin/paos")):
                with patch.object(os, "geteuid", return_value=uid), self.assertRaises(ValueError):
                    runtime.run(_RAW, pin, cli=cli)
            spawn.assert_not_called()

    def setUp(self):
        self.spawn = self.enterContext(patch.object(subprocess, "Popen"))
        self.proc = self.spawn.return_value.__enter__.return_value
        self.proc.stdin.write.return_value = len(_RAW)
        self.proc.stdout.read.side_effect = [_wire(), b""]
        self.proc.returncode = self.proc.wait.return_value = 0
        self.proc.pid = 12345
        self.kill = self.enterContext(patch.object(os, "killpg"))
        self.peek = self.enterContext(patch.object(os, "waitid"))
        self.exited = Mock(si_code=os.CLD_EXITED, si_status=0)
        self.peek.return_value = self.exited
        self.enterContext(patch.object(os, "set_blocking"))
        self.enterContext(patch.object(os, "geteuid", return_value=1101))

    def test_minimal_launch_and_bounded_output(self):
        self.assertEqual(runtime.run(_RAW, _PIN), _RESULT)
        tmp = self.spawn.call_args.kwargs["env"]["TMPDIR"]
        self.assertEqual(Path(tmp).parent, Path("/tmp"))
        self.assertFalse(Path(tmp).exists())
        self.kill.assert_not_called()
        self.spawn.assert_called_once_with(
            [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.app_runtime", "/bin/paos", _PIN],
            cwd=runtime._ROOT, env={"TMPDIR": tmp}, close_fds=True, start_new_session=True,
            pass_fds=(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self.proc.stdin.write.assert_called_once_with(_RAW)
        self.proc.stdin.close.assert_called_once()
        self.peek.assert_called_once_with(os.P_PID, self.proc.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)
        self.proc.wait.assert_called_once_with()
        self.assertEqual(self.proc.stdout.read.call_args_list, [call(257), call(1)])

    def test_nonzero_exit_and_timeout_kill_group_and_reap(self):
        self.kill.side_effect = lambda *_: self.proc.wait.assert_not_called()
        for status in (Mock(si_code=os.CLD_EXITED, si_status=7),
                       Mock(si_code=os.CLD_KILLED, si_status=9), None):
            self.peek.return_value = status
            with patch.object(runtime.time, "monotonic", side_effect=[0, 46]), self.assertRaises(ValueError):
                runtime.run(_RAW, _PIN)
            self.kill.assert_called_once_with(self.proc.pid, signal.SIGKILL)
            self.proc.wait.assert_called_once_with()
            self.assertFalse(Path(self.spawn.call_args.kwargs["env"]["TMPDIR"]).exists())
            self.proc.stdout.read.assert_not_called()
            self.spawn.assert_called_once()
            self.spawn.reset_mock()
            self.kill.reset_mock()

    def test_already_reaped_pid_never_signalled(self):
        self.peek.side_effect = ChildProcessError
        with self.assertRaises(ChildProcessError):
            runtime.run(_RAW, _PIN)
        self.kill.assert_not_called()

    def test_autoreap_and_standard_fds_denied_before_launch(self):
        with patch.object(signal, "getsignal", return_value=signal.SIG_IGN), self.assertRaises(ValueError):
            runtime.run(_RAW, _PIN)
        for fd in (-1, False, 0, 1, 2):
            with self.assertRaises(ValueError):
                runtime.run(_RAW, _PIN, lease_fd=fd)
        self.spawn.assert_not_called()

    def test_short_input_and_exited_group(self):
        self.proc.stdin.write.return_value = 1
        self.proc.returncode = None
        self.kill.side_effect = ProcessLookupError
        with self.assertRaises(ValueError):
            runtime.run(_RAW, _PIN)
        self.proc.wait.assert_called_once_with()
        self.proc.stdout.read.assert_not_called()

    def test_missing_excess_or_open_reply(self):
        for parts in ([None], [b""], [_wire(), None], [_wire(), b"x"], [b"x" * 257, b""]):
            self.proc.stdout.read.side_effect = parts
            with self.assertRaises(ValueError):
                runtime.run(_RAW, _PIN)
            self.kill.assert_called_once_with(self.proc.pid, signal.SIGKILL)
            self.kill.reset_mock()


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux worker")
class Child(unittest.TestCase):
    def test_worker_holds_lock_after_launcher_closes_its_copy(self):
        import fcntl
        root = self.enterContext(TemporaryDirectory())
        fd = os.open(root, os.O_DIRECTORY)
        fcntl.flock(fd, fcntl.LOCK_EX)
        original = subprocess.Popen
        # Wait for stdin EOF so the parent copy is closed before testing.
        # 等待输入关闭，确保检查目录锁时父进程已关闭其描述符。
        script = f"""
import fcntl, os, sys
sys.stdin.buffer.read()
other = os.open({root!r}, os.O_DIRECTORY)
try:
    fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.stdout.buffer.write({_wire()!r})
"""
        def launch(command, **kwargs):
            self.assertEqual(kwargs["pass_fds"], (fd,))
            proc = original([sys.executable, "-EsBu", "-S", "-c", script], **kwargs)
            os.close(fd)
            return proc

        with patch.object(subprocess, "Popen", launch):
            self.assertEqual(runtime.run(_RAW, _PIN, lease_fd=fd), _RESULT)
        other = os.open(root, os.O_DIRECTORY)
        self.addCleanup(os.close, other)
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_real_worker_missing_cli_has_no_output(self):
        tmp = self.enterContext(TemporaryDirectory())
        proc = subprocess.run([sys.executable, "-EsBu", "-S", "-m", "distribution.unified.app_runtime",
                               "/dev/null/missing", _PIN], cwd=runtime._ROOT, env={"TMPDIR": tmp},
                              input=_RAW, capture_output=True, timeout=15)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (1, b"", b""))

    @unittest.skipUnless(os.getenv("PAOS_CORE_CLI"), "reviewed local Core required")
    def test_real_private_core(self):
        result = runtime.run(_RAW, _PIN, cli=os.environ["PAOS_CORE_CLI"])
        self.assertIs(type(result["value"]), int)
        self.assertGreaterEqual(result["value"], 0)
        self.assertEqual(result, {**_RESULT, "value": result["value"]})
