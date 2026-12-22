"""Private file fixtures only. / 仅使用私有普通文件夹具。"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import provision as p


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Provision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name).resolve()
        cls.root = cls.base / "pair"
        cls.pins = p.create(cls.root)

    def test_private_initial_pair(self):
        self.assertEqual(self.root.stat().st_mode, stat.S_IFDIR | 0o700)
        self.assertEqual({item.name for item in self.root.iterdir()}, {"desktop.img", "edge.img"})
        self.assertNotEqual(self.pins["desktop"], self.pins["edge"])
        with p.open_pair(self.root, self.pins, fresh=True) as pair:
            for role, fd in pair.items():
                entry = os.fstat(fd)
                self.assertTrue(os.path.samestat(entry, (self.root / (role + ".img")).stat()))
                self.assertEqual((entry.st_mode, entry.st_size, entry.st_nlink),
                                 (stat.S_IFREG | 0o600, 32 << 20, 1))
                self.assertEqual(os.pread(fd, 2, 1024 + 56), b"\x53\xef")
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        for fd in pair.values():
            self.assertRaises(OSError, os.fstat, fd)

    def test_fresh_seed_cannot_resume(self):
        with self.assertRaises(p.ProvisionError), p.open_pair(self.root, self.pins):
            self.fail("fresh volume reused as a committed guest")

    def test_exact_pins_and_types(self):
        for bad in (None, {}, dict(self.pins, server="b"*64), dict(self.pins, edge=False),
                    dict(self.pins, edge="0"*64), dict(self.pins, desktop=self.pins["edge"])):
            self.assertRaises(p.ProvisionError, p.validate, self.root, bad)
        with self.assertRaises(p.ProvisionError), p.open_pair(self.root, self.pins, fresh=1):
            self.fail("non-boolean")

    def test_refuse_overwrite_and_nested_paths(self):
        self.assertRaises(p.ProvisionError, p.create, self.root)
        self.assertRaises(p.ProvisionError, p.create, self.root / "new")
        self.assertRaises(p.ProvisionError, p.create, Path("relative"))
        alias = self.base / "other"
        alias.symlink_to(self.root)
        self.assertRaises(p.ProvisionError, p.validate, alias, self.pins)
        unsafe = self.base / "unsafe"
        unsafe.mkdir()
        unsafe.chmod(0o755)
        self.assertRaises(p.ProvisionError, p.create, unsafe / "new")
        self.assertFalse((unsafe / "new").exists())

    def test_modes_links_extras_and_wrong_owner(self):
        path = self.root / "desktop.img"
        path.chmod(0o640)
        try:
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        finally:
            path.chmod(0o600)
        alias = self.base / "hardlink"
        alias.hardlink_to(path)
        try:
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        finally:
            alias.unlink()
        extra = self.root / "unexpected"
        extra.touch()
        try:
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        finally:
            extra.unlink()
        with patch.object(p.os, "geteuid", return_value=os.geteuid() + 1):
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)

    def test_no_private_state_inside_release_artifacts(self):
        with TemporaryDirectory(dir=self.base) as work:
            bundle = Path(work)
            full = bundle / "full"
            full.mkdir(mode=0o700)
            for marker in (bundle / "manifest.json", full / "paos-live-x86_64.img"):
                marker.touch(mode=0o600)
                target = full / "volumes"
                self.assertRaises(p.ProvisionError, p.create, target)
                self.assertFalse(target.exists())
                marker.unlink()

    def test_role_mismatch_despite_new_correct_digest(self):
        write = p._write

        def wrong_role(path, data, mode=0o600):
            write(path, b"edge\n" if path.name == "role" else data, mode)

        with TemporaryDirectory(dir=self.base) as base, patch.object(p, "_write", side_effect=wrong_role):
            self.assertRaises(p.ProvisionError, p.create, Path(base) / "wrong-role")

    def test_no_new_issuance_on_failure(self):
        root = self.base / "interrupted"
        with patch.object(p, "_build", side_effect=OSError("private")):
            with self.assertRaises(p.ProvisionError) as failure:
                p.create(root)
            self.assertNotIn("private", str(failure.exception))
        self.assertTrue(root.is_dir())
        self.assertFalse(list(root.iterdir()))
        self.assertRaises(p.ProvisionError, p.create, root)

    def test_no_launch_on_short_certificate_lifetime(self):
        run = subprocess.run
        failed = []

        def reject(args, **kwargs):
            if "-checkend" in args:
                failed.append(args[args.index("-checkend")+1])
                raise subprocess.CalledProcessError(1, args)
            return run(args, **kwargs)

        with patch.object(p.subprocess, "run", side_effect=reject):
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        self.assertEqual(failed, ["28800"])

    def test_read_checked_dates_and_recheck_only_under_locks(self):
        observed = []
        parse = p.lifetime.certificate_dates

        def read_dates(raw):
            observed.append(parse(raw))
            return observed[-1]

        window = p.LaunchWindow("endurance")
        self.assertRaises(p.ProvisionError, window.recheck)
        with (patch.object(p.lifetime, "certificate_dates", side_effect=read_dates),
              p.open_pair(self.root, self.pins, fresh=True, window=window)):
            budget = window.recheck()
            self.assertEqual(len(observed), 4)
            self.assertEqual(observed[0], observed[2])
            self.assertEqual(budget.expires_at, min(end for _, end in observed))
            self.assertEqual(budget.required_seconds, 29880)
            cutoff = budget.expires_at - 29880
            with patch.object(p, "time_ns", return_value=(cutoff - 1) * 10**9):
                self.assertEqual(window.recheck().surplus_seconds, 1)
            with patch.object(p, "time_ns", return_value=cutoff * 10**9):
                self.assertRaises(p.ProvisionError, window.recheck)
            self.assertEqual(len(observed), 4)
        self.assertRaises(p.ProvisionError, window.recheck)

    def test_invalid_inputs_and_clock_rollback(self):
        self.assertRaises(p.ProvisionError, p.LaunchWindow, "manual")
        self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins, window=False)
        for bad in (None, True, 0, -1, 10**40):
            with patch.object(p, "time_ns", return_value=bad):
                self.assertRaises(p.ProvisionError, p.LaunchWindow, "once")
        window = p.LaunchWindow("once")
        with p.open_pair(self.root, self.pins, fresh=True, window=window):
            now = p.time_ns()
            with patch.object(p, "time_ns", side_effect=(now, now - 1)):
                self.assertEqual(window.recheck().required_seconds, 28800)
                self.assertRaises(p.ProvisionError, window.recheck)

    def test_dates_bound_to_both_roles_and_same_ca(self):
        # Real lab credentials can share issuance seconds. Use distinct windows
        # to expose a swapped or omitted role. / 模拟不同期限，检测角色混淆或遗漏。
        now = p.time_ns() // 10**9
        ca, desktop, edge = ((now - 1, now + span) for span in (80000, 70000, 29500))
        with (patch.object(p.lifetime, "certificate_dates", side_effect=(ca, desktop, ca, edge)),
              patch.object(p.lifetime, "preflight", wraps=p.lifetime.preflight) as check,
              self.assertRaises(p.ProvisionError),
              p.open_pair(self.root, self.pins, fresh=True, window=p.LaunchWindow("endurance"))):
            self.fail("short edge window accepted")
        self.assertEqual(check.call_args.args, ("endurance", dict(ca=ca, desktop=desktop, edge=edge)))
        with patch.object(p.lifetime, "certificate_dates", side_effect=(ca, desktop, desktop, edge)):
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)

    def test_previous_write_a_clock_floor_on_reopen(self):
        path = self.root / "edge.img"
        info = path.stat()
        try:
            os.utime(path, ns=(info.st_atime_ns, p.time_ns() + 3600 * 10**9))
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        finally:
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))

    def test_provision_checks_mode_and_does_not_reissue_when_short(self):
        root = self.base / "too-short"
        sample = p.time_ns
        # The issued certificates have one day. Spend all but ~29,400 seconds
        # before the validation pass. / 模拟配发后核验时仅剩约 29,400 秒。
        with (patch.object(p, "time_ns", side_effect=lambda: sample() + 57000 * 10**9),
              patch.object(p.lifetime, "preflight", wraps=p.lifetime.preflight) as check):
            self.assertRaises(p.ProvisionError, p.create, root, window=p.LaunchWindow("endurance"))
        self.assertEqual(check.call_args.args[0], "endurance")
        self.assertGreater(min(end for _, end in check.call_args.args[1].values())
                           - check.call_args.kwargs["now"], 28800)
        self.assertEqual({item.name for item in root.iterdir()}, {"desktop.img", "edge.img"})
        self.assertRaises(p.ProvisionError, p.create, root)

    def test_malformed_openssl_output_stops_admission(self):
        run = subprocess.run

        def malformed(args, **kwargs):
            if "-dates" in args:
                return subprocess.CompletedProcess(args, 0, b"unexpected private text")
            return run(args, **kwargs)

        with (patch.object(p.subprocess, "run", side_effect=malformed),
              self.assertRaises(p.ProvisionError) as failure):
            p.validate(self.root, self.pins)
        self.assertNotIn("private", str(failure.exception))

    def test_window_covers_runner_deadlines(self):
        from . import run

        state = dict(boots=0, completed=0, allowed=False, devices={})
        expected = {"once": 28800, "smoke": 28800, "reconnect": 28800, "endurance": 29880}
        self.assertEqual(set(run.MODES), set(expected))
        for mode in run.MODES:
            with self.subTest(mode=mode), ExitStack() as stack:
                trial = run.Trial(stack, None, None, {}, mode, state)
                budget = p.lifetime.required_seconds(mode)
                self.assertEqual(budget, expected[mode])
                self.assertGreaterEqual(budget, 120 + trial.COLLECT_SECONDS + 60)

    def test_runner_rechecks_before_pending_and_before_boot(self):
        from . import pc_preflight, run

        bundle = self.base / "test-bundle"
        bundle.mkdir(mode=0o700)
        elf = b"fixture"
        artifacts = {path: {"sha256": sha256(elf).hexdigest()} for path in
                     ("full/" + run.IMAGE, "edge/" + run.IMAGE, "micro/indicator.elf")}
        manifest = json.dumps({"artifacts": artifacts}).encode()
        (bundle / "manifest.json").write_bytes(manifest)
        pin = sha256(manifest).hexdigest()
        sample = p.time_ns
        for after_pending in (False, True):
            root = self.base / ("after" if after_pending else "before")
            pending = root / "pending"

            def clock():
                now = sample()
                if firmware.called and (not after_pending or pending.exists()):
                    # Jump to ~29,400 s remaining, or roll back during pending.
                    # 模拟剩余约 29,400 秒，或写入待定标记时回拨。
                    return now + (-60 if after_pending else 57000) * 10**9
                return now

            with (self.subTest(after_pending=after_pending),
                  patch.object(pc_preflight, "verify_complete", return_value=pin),
                  patch.object(run, "check_reader"), patch.object(run.lab, "snapshot"),
                  patch.object(run.lab, "firmware", return_value=elf) as firmware,
                  patch.object(p, "time_ns", side_effect=clock),
                  patch.object(run.Trial, "boot") as boot):
                self.assertRaises(p.ProvisionError, run.run, bundle, pin, bundle / "cli", root,
                                  approve=True, fresh=True, mode="endurance")
                firmware.assert_called_once()
                boot.assert_not_called()
                self.assertEqual(pending.exists(), after_pending)
                self.assertFalse((root / "checkpoint.json").exists())
                if after_pending:
                    self.assertEqual(json.loads(pending.read_bytes()), {"boot": 1})

        # An expired scheduler after pending must neither send a key nor publish.
        # 待定标记落盘后若调度超时，不发送按键、不发布结果。
        root = self.base / "expired"

        def late(trial):
            trial.deadline = run.time.monotonic() - 1
            trial.advance("READY")

        with (patch.object(pc_preflight, "verify_complete", return_value=pin),
              patch.object(run, "check_reader"), patch.object(run.lab, "snapshot"),
              patch.object(run.lab, "firmware", return_value=elf),
              patch.object(run.Trial, "boot"), patch.object(run.Trial, "observe", late),
              patch.object(run.lab, "press") as press, self.assertRaisesRegex(RuntimeError, "deadline")):
            run.run(bundle, pin, bundle / "cli", root, approve=True, fresh=True, mode="endurance")
        press.assert_not_called()
        self.assertEqual(json.loads((root / "pending").read_bytes()), {"boot": 1})
        self.assertFalse((root / "checkpoint.json").exists())
        self.assertFalse((root / "launch-01/evidence.json").exists())

    def test_mutation_after_inspection(self):
        check = p._check_disk
        path = self.root / "desktop.img"
        with path.open("r+b", buffering=0) as file:
            byte = file.read(1)

            def change(fd, role, fresh):
                result = check(fd, role, fresh)
                if role == "edge":
                    os.pwrite(file.fileno(), bytes([byte[0] ^ 1]), 0)
                return result

            try:
                with patch.object(p, "_check_disk", side_effect=change):
                    self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
            finally:
                os.pwrite(file.fileno(), byte, 0)

    def test_distinct_issuer_rejected(self):
        other = Path(self.enterContext(TemporaryDirectory(dir=self.base))) / "other-pair"
        pins = p.create(other)
        slot = self.root / "edge.img"
        saved = self.base / "old"
        slot.rename(saved)
        try:
            (other / "edge.img").rename(slot)
            self.assertRaises(p.ProvisionError, p.validate, self.root, dict(self.pins, edge=pins["edge"]))
        finally:
            if slot.exists():
                slot.rename(other / "edge.img")
            saved.rename(slot)
