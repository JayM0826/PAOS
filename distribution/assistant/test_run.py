"""Private runner safeguards without launching a VM. / 不启动虚拟机的驱动边界检查。"""

from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, call, patch

from . import run


@skipUnless(sys.platform == "linux", "Linux anonymous files and AF_UNIX")
class TrialTests(TestCase):
    def setUp(self):
        self.stack = self.enterContext(ExitStack())
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.out = self.root / "captures"
        self.out.mkdir()
        self.launch = self.enterContext(patch.object(run.fabric, "launch"))
        self.trial = run.Trial(self.stack, self.root, self.out, 77, run.DEFAULT, False)
        self.trial.control["desktop"] = Mock()

    def test_each_cold_boot_gets_a_fresh_host_deadline(self):
        with patch.object(run.fabric.time, "monotonic", side_effect=[10, 410]), \
                patch.object(run.fabric, "remaining", side_effect=TimeoutError) as limit:
            for roles in (run.fabric.ROLES, ("resume",)):
                with self.assertRaises(TimeoutError):
                    self.trial.collect({role: Mock() for role in roles})
        self.assertEqual(limit.call_args_list, [call(370), call(770)])
        self.assertEqual(run.fabric.Lab.COLLECT_SECONDS, 240)

    def test_no_implicit_approval_or_unbounded_keyboard_text(self):
        with patch.object(run.enroll, "provision") as enroll:
            for opts in (dict(approve=1), dict(approve=False), dict(approve=True, cut=1),
                         dict(approve=True, query="custom"), dict(approve=True, query=""),
                         dict(approve=True, query="show memory usage\ny")):
                with self.assertRaises(RuntimeError):
                    run.run(None, None, self.out, **opts)
            enroll.assert_not_called()
        self.launch.assert_not_called()

    def test_existing_output_never_reused(self):
        log = self.out / "desktop.log"
        log.write_bytes(b"keep")
        with self.assertRaises(RuntimeError):
            run.run(None, None, self.out, approve=True)
        self.assertEqual(log.read_bytes(), b"keep")

    def test_disposable_ext4_image_and_only_lab_marker(self):
        old = subprocess.run
        with patch.object(subprocess, "run", wraps=old) as execute:
            fd = run.fresh_volume(self.stack, self.root)
        self.assertEqual(os.fstat(fd).st_size, 32 << 20)
        self.assertEqual(os.fstat(fd).st_nlink, 0)
        self.assertEqual(os.pread(fd, 2, 1080), b"\x53\xef")
        self.assertEqual(os.pread(fd, 9, 1144), b"PAOSSTATE")
        execute.assert_called_once()
        args, = execute.call_args.args
        self.assertEqual(args[-1], f"/proc/self/fd/{fd}")
        self.assertEqual(execute.call_args.kwargs["pass_fds"], (fd,))
        marker, = (self.root / "seed").iterdir()
        self.assertEqual((marker.name, marker.read_bytes()), ("PAOS-ASSIST-60", b"PAOS-ASSIST-60\n"))

    def test_no_guest_launch_after_format_failure(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("formatter", 20)), \
                self.assertRaises(subprocess.TimeoutExpired):
            run.fresh_volume(self.stack, self.root)
        self.launch.assert_not_called()

    def test_cut_flag_and_volume_only_on_desktop(self):
        for cut in (True, False):
            trial = run.Trial(self.stack, self.root, self.out, 77, run.DEFAULT, cut)
            for role in run.fabric.ROLES:
                trial.launch_guest(role, ["qemu"], self.root, [15])
                _, args, _, fds = self.launch.call_args.args
                self.assertEqual("name=opt/paos/cut,string=1" in args, cut and role == "desktop")
                self.assertEqual(77 in fds, role == "desktop")
                self.assertEqual("virtio-blk-pci,drive=state,serial=paos-assist-60" in args,
                                 role == "desktop")

    def test_keyboard_waits_for_both_verified_frames(self):
        screen = self.trial.screen = Mock()
        control = self.trial.control["desktop"]
        with patch.object(run.time, "sleep"):
            self.trial.react("edge", "ASSIST QUERY")
            control.execute.assert_not_called()
            self.trial.react("desktop", "ASSIST QUERY")
            codes = [c.kwargs["keys"][0]["data"] for c in control.execute.call_args_list]
            self.assertEqual(codes, ["spc" if c == " " else c for c in run.DEFAULT] + ["ret"])
            with self.assertRaises(RuntimeError):
                self.trial.react("desktop", "ASSIST CONFIRM show")
            self.assertEqual(control.execute.call_count, len(codes))
            self.trial.react("desktop", "ASSIST CONFIRM compare")
            control.execute.assert_called_with("send-key", keys=[{"type": "qcode", "data": "y"}],
                                               **{"hold-time": 50})
            with self.assertRaises(RuntimeError):
                self.trial.react("desktop", "ASSIST CONFIRM compare")
            self.assertEqual(control.execute.call_count, len(codes) + 1)
        self.assertEqual(screen.call_args_list, [call("desktop", "QUERY"),
                                               call("desktop", "CONFIRM", run.DEFAULT)])

    def test_display_retries_do_not_repeat_keyboard(self):
        (self.root / "desktop").mkdir()
        path = self.root / "desktop/query.ppm"
        path.write_bytes(b"pixels")
        with patch.object(run.panel_check, "check_bytes", side_effect=[run.panel_check.PendingFrame(), None]), \
                patch.object(run.time, "sleep"), patch.object(run, "press") as press:
            self.trial.react("desktop", "ASSIST QUERY")
            self.assertEqual(self.trial.control["desktop"].execute.call_count, 2)
            self.assertEqual(press.call_count, len(run.DEFAULT) + 1)
        self.assertEqual((self.out / "query.ppm").read_bytes(), b"pixels")

    def test_wrong_display_never_confirms(self):
        (self.root / "desktop").mkdir()
        (self.root / "desktop/confirm.ppm").write_bytes(b"stale")
        self.trial.phase = "confirm"
        with patch.object(run.panel_check, "check_bytes", side_effect=run.panel_check.PendingFrame), \
                patch.object(run.time, "sleep"), patch.object(run, "press") as press:
            with self.assertRaises(RuntimeError):
                self.trial.react("desktop", "ASSIST CONFIRM compare")
            press.assert_not_called()
        self.assertFalse((self.out / "confirm.ppm").exists())

    def test_hard_cut_requires_commit_and_signal(self):
        trial = run.Trial(self.stack, self.root, self.out, 77, run.DEFAULT, True)
        proc = trial.guests["desktop"] = Mock()
        trial.react("edge", "ASSIST COMMIT server")
        with self.assertRaises(RuntimeError):
            trial.react("desktop", "ASSIST COMMIT server")
        proc.kill.assert_not_called()
        trial.phase = "commit"
        with self.assertRaises(RuntimeError):
            trial.react("desktop", "ASSIST COMMIT invalid")
        trial.react("desktop", "ASSIST COMMIT edge")
        proc.kill.assert_called_once_with()
        with self.assertRaises(RuntimeError):
            trial.react("desktop", "ASSIST RESULT edge")
        for code, done in ((0, False), (-signal.SIGTERM, False), (-signal.SIGKILL, True)):
            with self.assertRaises(RuntimeError):
                trial.check_exit("desktop", code, done)
        trial.check_exit("desktop", -signal.SIGKILL, False)
        with self.assertRaises(RuntimeError):
            trial.check_exit("server", -signal.SIGKILL, False)

    def test_restore_refuses_early_or_different_result(self):
        self.trial.screen = Mock()
        with self.assertRaises(RuntimeError):
            self.trial.restore(3)
        self.launch.assert_not_called()
        self.trial.phase = "commit"
        self.trial.react("desktop", "ASSIST COMMIT server")
        with self.assertRaises(RuntimeError):
            self.trial.react("desktop", "ASSIST RESULT desktop")
        self.trial.react("desktop", "ASSIST RESULT server")
        with self.assertRaises(RuntimeError):
            self.trial.react("resume", "ASSIST RESUME edge")
        self.trial.react("resume", "ASSIST RESUME server")
        self.assertEqual(self.trial.phase, "done")

    def test_second_boot_is_offline_and_uses_same_state(self):
        trial = self.trial
        trial.phase = "resume"
        trial.winner = "desktop"
        trial.screen = Mock()
        (self.root / "desktop").mkdir()
        (self.root / "desktop/ca.crt").write_bytes(b"public")
        (self.root / "OVMF_VARS_4M.fd").write_bytes(b"fresh")

        def receive(guests):
            self.assertEqual(set(guests), {"resume"})
            trial.react("resume", "ASSIST RESUME desktop")

        with patch.object(run.fabric, "Control"), patch.object(run.fabric, "OVMF", self.root), \
                patch.object(trial, "collect", receive):
            trial.restore(31)
        self.launch.assert_called_once()
        _, args, root, fds = self.launch.call_args.args
        self.assertEqual((root / "ca.crt").read_bytes(), b"public")
        self.assertEqual({p.name for p in root.iterdir()}, {"vars.fd", "ca.crt"})
        self.assertEqual(args[args.index("-nic") + 1], "none")
        self.assertNotIn("-netdev", args)
        self.assertEqual(args.count("-fw_cfg"), 2)
        self.assertIn("name=opt/paos/role,string=resume", args)
        self.assertIn("name=opt/paos/ca.crt,file=ca.crt", args)
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/31", args)
        self.assertIn("if=none,id=state,format=raw,file=/proc/self/fd/77", args)
        self.assertEqual(fds[:2], [31, 77])

    def test_replay_must_match_selected_query_and_fresh_enrollment(self):
        def provision(folder, **_):
            (folder / "desktop").mkdir()
            (folder / "desktop/ca.crt").write_bytes(b"public")

        enrollment = hashlib.sha256(b"public").hexdigest()[:16]
        with patch.object(run.enroll, "provision", provision), patch.object(run, "fresh_volume"), \
                patch.object(run.fabric, "checked_usb"), patch.object(run.Trial, "exercise"), \
                patch.object(run, "firmware", return_value=b"fixture"), \
                patch.object(run.evidence, "check") as check:
            for query, lab in (("show", enrollment), ("compare", "0" * 16)):
                check.return_value = {"query": query, "enrollment": lab}
                with self.assertRaises(RuntimeError):
                    run.run(None, None, self.out, approve=True)
            check.return_value = {"query": "compare", "enrollment": enrollment}
            self.assertEqual(run.run(None, None, self.out, approve=True), check.return_value)
