"""Host-only tests. No emulator runs here. / 宿主单测，不启动模拟器。"""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, call, patch

if __package__:
    from . import link
else:
    import link


HEADER = b"\x7fELF\x01\x01\x01" + bytes(9) + b"\x02\0\x28\0\x01\0\0\0" + bytes(28)


class Inputs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.root / "indicator.elf"
        self.path.write_bytes(HEADER)

    def test_header_length_type_and_architecture(self):
        self.assertEqual(link.firmware(str(self.path)), HEADER)
        for pos in (0, 4, 5, 6, 16, 18, 20):
            with self.subTest(pos=pos), self.assertRaises(link.Failure):
                self.path.write_bytes(HEADER[:pos] + b"X" + HEADER[pos + 1:])
                link.firmware(self.path)
        for size in (0, 51, link.MAX_ELF + 1):
            with self.subTest(size=size), self.assertRaises(link.Failure):
                self.path.write_bytes(HEADER[:size].ljust(size, b"\0"))
                link.firmware(self.path)

    def test_noncanonical_path_directory_and_hardlink(self):
        for path in (self.path.name, self.root, self.root / ".." / self.root.name / self.path.name):
            with self.subTest(path=path), self.assertRaises(link.Failure):
                link.firmware(path)
        (self.root / "alias").hardlink_to(self.path)
        with self.assertRaises(link.Failure):
            link.firmware(self.path)

    @unittest.skipUnless(os.name == "posix", "POSIX filesystem")
    def test_symlink_and_fifo(self):
        alias = self.root / "alias"
        alias.symlink_to(self.path)
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        for path in (alias, fifo):
            with self.subTest(path=path), self.assertRaises(link.Failure):
                link.firmware(path)

    def test_fixed_machine_separate_pipes_and_checked_image_bytes(self):
        with tempfile.TemporaryFile() as image, \
                patch.object(link.os, "memfd_create", return_value=os.dup(image.fileno()), create=True), \
                patch.object(link.subprocess, "Popen") as launch:
            link._boot(HEADER)
            self.assertEqual(image.read(), HEADER)
        opts = launch.call_args.kwargs
        fd, = opts["pass_fds"]
        self.assertEqual(launch.call_args.args, ([
            "qemu-system-arm", "-no-user-config", "-nodefaults", "-no-reboot",
            "-machine", "mps2-an385", "-cpu", "cortex-m3", "-accel", "tcg", "-smp", "1",
            "-nic", "none", "-display", "none", "-monitor", "none", "-serial", "stdio",
            "-semihosting-config", "enable=off", "-kernel", f"/proc/self/fd/{fd}"],))
        self.assertEqual(opts["env"], {"PATH": os.defpath, "LC_ALL": "C"})
        self.assertFalse(opts.get("shell"))
        self.assertEqual((opts["stdin"], opts["stdout"], opts["stderr"], opts["bufsize"]),
                         (subprocess.PIPE, subprocess.PIPE, subprocess.DEVNULL, 0))

    def test_no_root_or_non_linux_launch(self):
        for platform, uid in (("linux", 0), ("win32", 1000)):
            with patch.object(link.sys, "platform", platform), \
                    patch.object(link.os, "geteuid", return_value=uid, create=True), \
                    patch.object(link, "_boot") as launch:
                with self.assertRaises(link.Failure), link.Indicator(self.path):
                    self.fail("unexpected launch")
                launch.assert_not_called()


class Transport(unittest.TestCase):
    def setUp(self):
        self.proc = Mock()
        self.proc.stdin = self.enterContext(open(os.devnull, "wb"))
        self.proc.stdout = self.enterContext(open(os.devnull, "rb"))
        self.proc.poll.return_value = None
        self.proc.wait.return_value = 0
        self.proc.terminate.side_effect = lambda: setattr(self.proc.poll, "return_value", 0)
        self.node = link.Indicator("unused")
        self.enterContext(patch.object(link.sys, "platform", "linux"))
        self.enterContext(patch.object(link.os, "geteuid", return_value=1000, create=True))
        self.enterContext(patch.object(link, "firmware", return_value=HEADER))
        self.enterContext(patch.object(link, "_boot", return_value=self.proc))
        self.read = self.enterContext(patch.object(link.os, "read"))
        self.write = self.enterContext(patch.object(link.os, "write", side_effect=lambda fd, data: len(data)))
        self.ready = self.enterContext(patch.object(link.select, "select", side_effect=self.select))

    def select(self, reads, writes, errors, timeout):
        return (reads if timeout and not writes else [], writes, [])

    def test_explicit_ready_split_frames_oversize_request_and_shutdown(self):
        self.read.side_effect = [b"REA", b"DY MICRO\n", b"DENIED\n", b"ACK 1 LOW\n", b"BYE MICRO\n"]
        with self.node as node:
            self.read.assert_not_called()
            self.assertEqual(node.receive(), "READY MICRO")
            node.send("X" * 127)
            self.assertEqual(node.receive(), "DENIED")
            node.send("SHOW 1 LOW")
            self.assertEqual(node.receive(), "ACK 1 LOW")
            node.send("STOP")
            self.assertEqual(node.receive(), "BYE MICRO")
        self.assertEqual([c.args[1] for c in self.write.call_args_list],
                         [b"X" * 127 + b"\n", b"SHOW 1 LOW\n", b"STOP\n"])
        self.proc.terminate.assert_called_once_with()
        self.proc.kill.assert_not_called()
        self.assertTrue(self.proc.stdin.closed and self.proc.stdout.closed)
        with self.assertRaises(link.Failure), node:
            self.fail("restart")

    def test_host_rejects_control_injection_bad_order_and_unbounded_requests(self):
        with self.assertRaisesRegex(link.Failure, "incomplete STOP"), self.node as node:
            with self.assertRaises(link.Failure):
                node.send("STOP")
            self.read.return_value = b"READY MICRO\n"
            node.receive()
            with self.assertRaises(link.Failure):
                node.receive()
            for line in (b"STOP", "STOP\n", "\r", "SHOW\0", "\x1b", "状态", "X" * 128):
                with self.subTest(line=line), self.assertRaises(link.Failure):
                    node.send(line)
            self.write.assert_not_called()
            self.read.return_value = b"DENIED\n"
            for _ in range(link.MAX_REQUESTS):
                node.send("BAD")
                self.assertEqual(node.receive(), "DENIED")
            with self.assertRaises(link.Failure):
                node.send("BAD")
        self.proc.kill.assert_called_once()

    def test_invalid_line_eof_oversize_and_duplicate_output(self):
        with self.assertRaisesRegex(link.Failure, "incomplete STOP"), self.node as node:
            for raw in (b"", b"\n", b"READY MICRO\r\n", b"ACK 1 LOW\n", b"\x80\n", b"x" * 18,
                        b"READY MICRO\nx", b"READY MICRO\nREADY MICRO\n"):
                self.read.return_value = raw
                with self.subTest(raw=raw), self.assertRaises(link.Failure):
                    node.receive()
            self.read.return_value = b"READY MICRO\n"
            node.receive()
            node.send("SHOW 1 NORMAL")
            with self.assertRaises(link.Failure):
                node.receive()

    def test_no_write_on_unsolicited_output_or_dead_emulator(self):
        self.read.return_value = b"READY MICRO\n"
        with self.assertRaisesRegex(link.Failure, "incomplete STOP"), self.node as node:
            node.receive()
            self.ready.side_effect = None
            self.ready.return_value = ([self.proc.stdout], [], [])
            with self.assertRaises(link.Failure):
                node.send("SHOW 1 NORMAL")
            self.proc.poll.return_value = 1
            self.ready.return_value = ([], [], [])
            with self.assertRaises(link.Failure):
                node.send("STOP")
        self.write.assert_not_called()

    def test_short_write_is_fatal(self):
        self.read.return_value = b"READY MICRO\n"
        self.write.side_effect = lambda fd, data: len(data) - 1
        with self.assertRaisesRegex(link.Failure, "UART write"), self.node as node:
            node.receive()
            node.send("STOP")
        self.proc.kill.assert_called_once()

    def test_authorization_runs_after_readiness_before_each_write(self):
        events = []

        def ready(reads, writes, errors, timeout):
            if writes:
                events.append("writable")
            return self.select(reads, writes, errors, timeout)

        def check():
            events.append("check")
            with self.assertRaises(link.Failure):
                self.node.send("STOP")

        def write(fd, data):
            events.append(data)
            return len(data)

        self.read.side_effect = [b"READY MICRO\n", b"ACK 1 LOW\n", b"BYE MICRO\n"]
        self.ready.side_effect = ready
        self.write.side_effect = write
        with self.node as node:
            node.receive()
            for request in ("SHOW 1 LOW", "STOP"):
                node.send(request, before_write=check)
                node.receive()
        self.assertEqual(events, ["writable", "check", b"SHOW 1 LOW\n", "writable", "check", b"STOP\n"])

    def test_revocation_during_select_sends_no_bytes(self):
        revoked = False

        def ready(reads, writes, errors, timeout):
            nonlocal revoked
            if writes:
                revoked = True
            return self.select(reads, writes, errors, timeout)

        def check():
            if revoked:
                raise PermissionError("revoked")

        self.ready.side_effect = ready
        self.read.return_value = b"READY MICRO\n"
        with self.assertRaises(PermissionError), self.node as node:
            node.receive()
            node.send("SHOW 1 LOW", before_write=check)
        self.write.assert_not_called()
        self.proc.kill.assert_called_once()

    def test_invalid_or_late_authorization_cannot_write(self):
        self.read.return_value = b"READY MICRO\n"
        with self.assertRaisesRegex(link.Failure, "timeout"), self.node as node:
            node.receive()
            for check in (False, lambda: False, lambda: True):
                with self.assertRaisesRegex(link.Failure, "denied"):
                    node.send("SHOW 1 LOW", before_write=check)
            with patch.object(link.time, "monotonic", side_effect=[0, 0, 1, 11]):
                node.send("SHOW 1 LOW", before_write=lambda: None)
        self.write.assert_not_called()

    def test_silent_guest_timeout_reaps_and_closes_both_pipes(self):
        self.ready.side_effect = None
        self.ready.return_value = ([], [], [])
        with self.assertRaisesRegex(link.Failure, "timeout phase=boot sent=0 received=0"), self.node as node:
            node.receive()
        self.proc.kill.assert_called_once()
        self.proc.wait.assert_called_once_with(timeout=5)
        self.assertTrue(self.proc.stdin.closed and self.proc.stdout.closed)

    def test_drip_feed_cannot_refresh_deadline(self):
        with self.assertRaisesRegex(link.Failure, "timeout"), self.node as node, \
                patch.object(link.time, "monotonic", side_effect=[0, 1, 16]):
            self.read.return_value = b"R"
            node.receive()
        self.read.assert_called_once()

    def test_wrong_bye_cannot_finish(self):
        self.read.side_effect = [b"READY MICRO\n", b"DENIED\n"]
        with self.assertRaisesRegex(link.Failure, "BYE MICRO"), self.node as node:
            node.receive()
            node.send("STOP")
            node.receive()
        self.proc.kill.assert_called_once()

    def test_hung_termination_forces_kill_and_fails(self):
        self.read.side_effect = [b"READY MICRO\n", b"BYE MICRO\n"]
        self.proc.terminate.side_effect = None
        self.proc.wait.side_effect = [subprocess.TimeoutExpired("qemu", 5), -9]
        with self.assertRaises(subprocess.TimeoutExpired), self.node as node:
            node.receive()
            node.send("STOP")
            node.receive()
        self.proc.kill.assert_called_once()
        self.assertTrue(self.proc.stdin.closed and self.proc.stdout.closed)

    def test_trailing_output_after_bye_fails(self):
        self.read.side_effect = [b"READY MICRO\n", b"BYE MICRO\n"]
        self.proc.stdout = self.enterContext(io.BytesIO(b"x"))
        self.proc.stdout.fileno = lambda: 100
        with self.assertRaisesRegex(link.Failure, "trailing UART"), self.node as node:
            node.receive()
            node.send("STOP")
            node.receive()

    def test_abnormal_exit_after_bye_fails(self):
        self.read.side_effect = [b"READY MICRO\n", b"BYE MICRO\n"]
        self.proc.wait.return_value = 1
        with self.assertRaisesRegex(link.Failure, "abnormal emulator"), self.node as node:
            node.receive()
            node.send("STOP")
            node.receive()


def fixture(level, version="INFO PAOS-MICRO 1", digest="a" * 64):
    node = Mock(sha256=digest)
    node.receive.side_effect = ["READY MICRO", version, "DENIED", "DENIED",
                                "ACK 1 " + level, "DENIED", "DENIED", "BYE MICRO"]
    return node


class Command(unittest.TestCase):
    def invoke(self, args, *nodes):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(link, "Indicator", side_effect=[nullcontext(node) for node in nodes]), \
                redirect_stdout(out), redirect_stderr(err):
            code = link.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_two_cold_boot_transcript_and_trimmed_variant(self):
        for extra, version in (([], "INFO PAOS-MICRO 1"), (["--omit-diagnostics"], "DENIED")):
            normal, low = fixture("NORMAL", version), fixture("LOW", version)
            code, out, err = self.invoke(["input", *extra], normal, low)
            self.assertEqual((code, err), (0, ""))
            self.assertIn("PASS indicator", out)
            self.assertEqual(out.count("VERSION>" + version), 2)
            self.assertEqual(out.count("BYE MICRO"), 2)
            for level, node in (("NORMAL", normal), ("LOW", low)):
                self.assertIn("ACK 1 " + level, out)
                calls = node.send.call_args_list
                self.assertEqual(calls[:2], [call("VERSION"), call("SHOW 2 LOW")])
                self.assertGreater(len(calls[2].args[0]), 13)
                self.assertEqual(calls[3:5], [call("SHOW 1 " + level)] * 2)
                self.assertEqual(calls[-1], call("STOP"))

    def test_no_pass_for_wrong_reply_wrong_trim_or_changing_elf(self):
        for extra, node, second in (([], fixture("LOW"), None),
                                    (["--omit-diagnostics"], fixture("NORMAL"), None),
                                    ([], fixture("NORMAL", "DENIED"), None),
                                    ([], fixture("NORMAL"), fixture("LOW", digest="b" * 64))):
            code, out, err = self.invoke(["input", *extra], node, second)
            self.assertEqual((code, out), (1, ""))
            self.assertIn("FAIL indicator", err)

    def test_failure_redacts_host_paths_and_guest_output(self):
        node = fixture("NORMAL", "private output")
        for args in ([], ["secret", "--anything"], ["secret"]):
            code, out, err = self.invoke(args, node)
            self.assertNotEqual(code, 0)
            self.assertEqual(out, "")
            self.assertNotIn("secret", err)
            self.assertNotIn("private output", err)

    def test_repeated_or_oversize_show_accepted_is_failure(self):
        for position in (2, 3, 5, 6):
            node = fixture("NORMAL")
            replies = list(node.receive.side_effect)
            replies[position] = "ACK 1 NORMAL"
            node.receive.side_effect = replies
            code, out, err = self.invoke(["input"], node)
            self.assertEqual((code, out), (1, ""))
            self.assertIn("FAIL indicator", err)


if __name__ == "__main__":
    unittest.main()
