"""Real host process cuts, no guest or physical media.
真实宿主进程中断测试，不启动来宾或操作物理介质。
"""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

if sys.platform == "linux":
    from ..constellation.machines import Failure
    from . import audit, provision, run


_BUILD = "a" * 64
_CUT = 74
_BUSY = 75


def _initial():
    return dict(build=_BUILD, completed=2, boots=1, allowed=True,
                devices={"desktop": "1"*16, "edge": "2"*16},
                pins={"desktop": "3"*64, "edge": "4"*64})


def _child(root, phase):
    # Terminate without running __exit__, finally or Python atexit handlers.
    # 直接退出，跳过上下文释放、finally 和 Python 退出回调。
    os.umask(0o077)
    try:
        with run.locked(root, False) as directory:
            if phase == "contend":
                os._exit(1)
            state = run.prior(root, _BUILD)
            run.write(root / "pending", {"boot": state["boots"] + 1})
            os.fsync(directory)
            if phase == "pending":
                os._exit(_CUT)
            if phase == "partial":
                with (root / "next").open("xb") as out:
                    out.write(b'{"allowed":')
                    out.flush()
                    os.fsync(out.fileno())
                    os.fsync(directory)
                    os._exit(_CUT)
            if phase == "published":
                run.write(root / "next", dict(state, boots=2, completed=3))
                os.replace(root / "next", root / "checkpoint.json")
                os.fsync(directory)
                os._exit(_CUT)
    except BlockingIOError:
        os._exit(_BUSY)
    os._exit(2)


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Faults(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "run"
        self.lock = self.root / "lock"
        self.file = self.root / "checkpoint.json"
        self.disks = self.root / "volumes"

    def seed(self):
        with run.locked(self.root, True) as directory:
            run.write(self.file, _initial())
            os.fsync(directory)

    def writer(self, phase, expected):
        proc = subprocess.run(
            [sys.executable, "-B", "-c",
             "from distribution.unified.test_faults import _child, Path, sys; "
             "_child(Path(sys.argv[1]), sys.argv[2])", str(self.root), phase],
            env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)), timeout=30,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.assertEqual(proc.returncode, expected)

    def refuse_lock(self):
        with self.assertRaises((Failure, OSError)), run.locked(self.root, False):
            self.fail("ambiguous state accepted")

    def test_second_process_cannot_enter(self):
        self.seed()
        before = self.file.read_bytes()
        with run.locked(self.root, False):
            self.writer("contend", _BUSY)
        with run.locked(self.root, False):
            self.assertEqual(run.prior(self.root, _BUILD), _initial())
            self.assertEqual(before, self.file.read_bytes())

    def interrupted(self, phase):
        self.seed()
        self.writer(phase, _CUT)
        snapshot = {p.name: p.read_bytes() for p in self.root.iterdir()}
        self.assertEqual(json.loads(snapshot["pending"]), {"boot": 2})
        self.assertEqual(json.loads(snapshot["checkpoint.json"])["boots"],
                         2 if phase == "published" else 1)
        if phase == "partial":
            self.assertEqual(snapshot["next"], b'{"allowed":')
        else:
            self.assertNotIn("next", snapshot)
        self.refuse_lock()
        with self.assertRaises(FileExistsError), run.locked(self.root, True):
            self.fail("launch directory reused")
        self.assertEqual(snapshot, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_exit_after_durable_pending(self):
        self.interrupted("pending")

    def test_exit_mid_checkpoint(self):
        self.interrupted("partial")

    def test_exit_after_checkpoint_before_clear(self):
        self.interrupted("published")

    def test_orphan_and_dangling_markers(self):
        self.seed()
        for name in ("pending", "next"):
            target = self.root / name
            target.symlink_to(self.base / "absent")
            self.refuse_lock()
            target.unlink()
        (self.root / "next").write_bytes(b"{")
        self.refuse_lock()

    def test_lost_lock_and_permissions(self):
        self.seed()
        for target, private, unsafe in ((self.root, 0o700, 0o750), (self.lock, 0o600, 0o640)):
            target.chmod(unsafe)
            self.refuse_lock()
            target.chmod(private)
        alias = self.base / "alias"
        alias.hardlink_to(self.lock)
        self.refuse_lock()
        self.lock.unlink()
        self.refuse_lock()
        self.assertFalse(self.lock.exists())
        self.lock.symlink_to(alias)
        self.refuse_lock()

    def test_lost_or_exposed_checkpoint(self):
        self.seed()
        with run.locked(self.root, False):
            self.assertEqual(self.file.stat().st_mode, stat.S_IFREG | 0o600)
            self.file.chmod(0o644)
            self.assertRaises(Failure, run.prior, self.root, _BUILD)
            self.file.chmod(0o600)
            self.assertRaises(Failure, run.prior, self.root, "d"*64)
            other = self.base / "copy"
            other.hardlink_to(self.file)
            self.assertRaises(Failure, run.prior, self.root, _BUILD)
            self.file.unlink()
            self.assertRaises(FileNotFoundError, run.prior, self.root, _BUILD)
            self.file.symlink_to(other)
            self.assertRaises(Failure, run.prior, self.root, _BUILD)

    def test_malformed_and_ambiguous_checkpoint(self):
        self.seed()
        with run.locked(self.root, False):
            raw = self.file.read_bytes()
            for bad in (raw[:12], raw.rstrip(), b'{"allowed":true,' + raw[1:], b" "*2049):
                self.file.write_bytes(bad)
                self.assertRaises((Failure, ValueError), run.prior, self.root, _BUILD)
            record = _initial()
            for changes in (dict(added=0), dict(completed=0), dict(boots=3), dict(boots=True),
                            dict(completed=513), dict(boots=32, completed=32), dict(allowed=1),
                            dict(pins=None), dict(pins={"edge": "d"*64}),
                            dict(pins=dict(record["pins"], edge="3"*64)),
                            dict(devices=dict(record["devices"], edge="1"*16)),
                            dict(devices=dict(record["devices"], edge="G"*16))):
                with self.subTest(keys=tuple(changes)):
                    self.file.unlink()
                    run.write(self.file, dict(record, **changes))
                    self.assertRaises(Failure, run.prior, self.root, _BUILD)

    def test_seed_state_loss_never_reissues(self):
        with run.locked(self.root, True):
            pins = provision.create(self.disks)
            with provision.open_pair(self.disks, pins, fresh=True) as pair:
                self.assertEqual({k: run.digest(fd) for k, fd in pair.items()}, pins)
            path = self.disks / "edge.img"
            path.rename(self.base / "lost")
            self.assertRaises(provision.ProvisionError, provision.validate, self.disks, pins)
            self.assertRaises(provision.ProvisionError, provision.create, self.disks)
            self.assertFalse(path.exists())
            with (self.disks / "desktop.img").open("rb") as image:
                self.assertEqual(run.digest(image.fileno()), pins["desktop"])

    @skipUnless(os.getenv("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
    def test_real_core_pair_reopens_then_tamper_blocks_both_paths(self):
        # Use a stopped, synthetic pair with actual Core receipts, report and keys.
        # 用合成的停机卷对，内含真实核心回执、报告和凭据。
        from ..resident import identity
        from . import test_audit

        fixture = test_audit.Audit()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        with run.locked(self.root, True) as directory:
            fixture.pair()
            fixture.root.rename(self.disks)
            pins, devices = {}, {}
            for role in provision.ROLES:
                with (self.disks / (role + ".img")).open("rb") as image:
                    pins[role] = run.digest(image.fileno())
                tree = fixture.base / role
                with patch.multiple(identity, ROOT=tree / "session", STATE=tree / "enroll"):
                    devices[role] = identity.read(role).device
            run.write(self.file, dict(_initial(), devices=devices, pins=pins))
            os.fsync(directory)
        with run.locked(self.root, False):
            state = run.prior(self.root, _BUILD)
            with provision.open_pair(self.disks, state["pins"]) as pair:
                self.assertEqual({k: run.digest(fd) for k, fd in pair.items()}, pins)
            self.assertEqual(audit.inspect_pair(self.disks, fixture.cli, pins=state["pins"]),
                             dict(completed=2, reports=2, boots=1, allowed=True))
            with (self.disks / "desktop.img").open("r+b") as image:
                byte = image.read(1)[0]
                image.seek(0)
                image.write(bytes([byte ^ 1]))
                image.flush()
                os.fsync(image.fileno())
            with self.assertRaises(provision.ProvisionError), provision.open_pair(self.disks, pins):
                self.fail("damaged image opened")
            self.assertRaises(audit.AuditError, audit.inspect_pair, self.disks, fixture.cli, pins=pins)
            self.assertEqual(run.prior(self.root, _BUILD), state)
