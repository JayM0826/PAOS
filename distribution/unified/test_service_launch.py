"""Bootstrap checks with inert privileges. / 用无特权替身核验启动边界。"""
import os
import socket
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from . import service_launch as launch


@unittest.skipUnless(sys.platform == "linux", "Linux guest / Linux 来宾")
class Launcher(unittest.TestCase):
    def test_only_bootstrap_profile(self):
        with patch.object(launch, "_launch") as start, patch.dict(os.environ, {"PAOS_AI": "280"}):
            self.assertEqual(launch.main(), 1)
            start.assert_not_called()

    def test_namespace_is_mandatory(self):
        with patch.object(launch.ctypes, "CDLL") as lib, patch.object(socket, "if_nameindex") as links:
            unshare = lib.return_value.unshare
            unshare.return_value = -1
            self.assertRaises(ValueError, launch._disconnect)
            unshare.assert_called_once_with(0x40000000)
            links.assert_not_called()
            unshare.return_value = 0
            links.return_value = [(1, "lo"), (2, "eth0")]
            self.assertRaises(ValueError, launch._disconnect)
            links.return_value = [(1, "lo")]
            launch._disconnect()

    def test_network_failure_never_launches_desktop(self):
        child = Mock()
        child.wait.side_effect = [subprocess.TimeoutExpired("worker", 2), -9]
        with patch.object(launch.subprocess, "Popen", return_value=child) as spawn, \
                patch.object(launch, "_disconnect", side_effect=ValueError):
            self.assertRaises(ValueError, launch._launch)
            spawn.assert_called_once()
            child.kill.assert_called_once_with()
            self.assertEqual(child.wait.call_count, 2)

    def test_worker_crash_does_not_retry_or_kill_desktop(self):
        worker, desktop = Mock(), Mock()
        worker.poll.side_effect = [None, 1]
        desktop.wait.side_effect = [subprocess.TimeoutExpired("desktop", 1), 0, 0]
        with patch.object(launch.subprocess, "Popen", side_effect=[worker, desktop]) as spawn, \
                patch.object(launch, "_disconnect"):
            self.assertEqual(launch._launch(), 0)
            self.assertEqual(spawn.call_count, 2)
            desktop.kill.assert_not_called()
            worker.wait.assert_called_once_with(timeout=2)

    def test_real_channel_and_environment(self):
        # Replace privileged commands, keeping the real descriptor setup and cleanup.
        # 仅替换提权相关命令，实际创建和回收描述符与子进程。
        original = subprocess.Popen
        phases = []

        def spawn(command, **options):
            self.assertTrue(options["close_fds"])
            self.assertEqual(options["cwd"], "/")
            self.assertEqual(command[0], "/usr/bin/setpriv")
            self.assertEqual(command[3:6], ("--clear-groups", "--bounding-set=-all", "--no-new-privs"))
            if not phases:
                self.assertEqual(command[1:3], ("--reuid=1102", "--regid=1102"))
                self.assertEqual(command[-1], "distribution.unified.event_process")
                self.assertEqual(options["env"], {})
                self.assertNotIn("pass_fds", options)
                self.assertIs(options["stdin"], options["stdout"])
                self.assertEqual(options["stdin"].type, socket.SOCK_SEQPACKET)
                self.assertEqual(options["stderr"], subprocess.DEVNULL)
                code = ("import os;assert os.read(0,3)==b'Q1';"
                        "os.write(1,b'SYS1')")
                phases.append("service")
            else:
                self.assertEqual(phases, ["service", "isolated"])
                self.assertEqual(command[1:3], ("--reuid=1101", "--regid=1101"))
                self.assertEqual(command[-1], "distribution.standalone.guest")
                self.assertEqual(set(options["env"]), {"PATH", "HOME", "TMPDIR", "PAOS_AI",
                                                       "PAOS_KEYBOARD", "PAOS_EVENT_FD",
                                                       "PAOS_EVENT_SUPERVISED"})
                fd = int(options["env"]["PAOS_EVENT_FD"])
                self.assertEqual(options["pass_fds"], (fd,))
                code = ("import os,socket;s=socket.socket(fileno=int(os.environ['PAOS_EVENT_FD']));"
                        "s.settimeout(4);s.send(b'Q1');assert s.recv(8)==b'SYS1'")
                phases.append("desktop")
            return original([sys.executable, "-I", "-B", "-c", code], **options)

        with patch.object(launch.subprocess, "Popen", spawn), \
                patch.object(launch, "_disconnect", side_effect=lambda: phases.append("isolated")):
            self.assertEqual(launch._launch(), 0)
            self.assertEqual(phases, ["service", "isolated", "desktop"])
